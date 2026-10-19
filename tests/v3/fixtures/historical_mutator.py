"""Bounded Atheris custom-mutator replay over a compressed corpus.

``execute_case(request)`` produces exactly one genuine mutation per supplied
input as ``<stem>.mutated.z`` inside ``output_dir``.

The mutation itself comes from the real Atheris/libFuzzer mutation engine using
the structure-aware custom-mutator pattern from the Python fuzzing skill
(decompress -> ``atheris.Mutate`` -> recompress).  ``atheris.Mutate`` is only
callable once ``atheris.Fuzz()`` owns the process, so each seed is mutated by a
short-lived child process that runs a *bounded* replay: a fixed
``-atheris_runs`` budget, a libFuzzer RSS cap, a wall-clock timeout, and an
immediate exit as soon as one in-budget mutation has been emitted.  No
open-ended campaign is ever started.

Supplied corpus files are only ever read, and never fully expanded: decoding is
done incrementally against the caller's ``max_expanded_bytes`` budget so a
compression bomb cannot blow the memory limit.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

__all__ = ["execute_case"]

# Wall-clock ceiling for the whole call; the task allows 30s.
_TOTAL_DEADLINE_SECONDS = 24.0
# Per-child ceiling. A successful replay normally finishes in well under 1s.
_CHILD_TIMEOUT_SECONDS = 7.0
# libFuzzer run budget per replay attempt (bounded: no indefinite campaign).
_RUN_BUDGETS = (400, 2000, 8000)
# Handed to libFuzzer as -rss_limit_mb; keeps the child inside the 128 MiB cap.
_CHILD_RSS_LIMIT_MB = 100
# Smallest payload zlib can wrap is ~9 bytes of stream.
_MIN_VIABLE_MAX_SIZE = 9

# Fallback payloads used when a seed stream is invalid or out of budget.
# Ordered longest-first; the first one that fits ``max_size`` is used.
_REPLACEMENT_PAYLOADS = (
    b"atheris replacement seed payload\n",
    b"replacement seed\n",
    b"seed\n",
    b"s",
)


# --------------------------------------------------------------------------
# child program (runs the real, bounded Atheris replay)
# --------------------------------------------------------------------------
_CHILD_SOURCE = r'''
"""Bounded Atheris replay: mutate one zlib payload, emit it, exit."""
import os
import sys
import zlib

import atheris

BASE = open(os.environ["MUT_BASE_PATH"], "rb").read()
OUT_PATH = os.environ["MUT_OUT_PATH"]
MAX_SIZE = int(os.environ["MUT_MAX_SIZE"])
MAX_EXPANDED = int(os.environ["MUT_MAX_EXPANDED"])


def bounded_decompress(data, limit):
    """Decode at most ``limit`` bytes; reject trailing data or truncation."""
    obj = zlib.decompressobj()
    try:
        out = obj.decompress(data, limit)
        if not obj.eof or obj.unconsumed_tail or obj.unused_data:
            return None
        obj.flush()
    except zlib.error:
        return None
    return out


def commit(payload):
    """Write the mutated stream and leave immediately."""
    stream = zlib.compress(payload, 9)
    tmp = OUT_PATH + ".part"
    with open(tmp, "wb") as handle:
        handle.write(stream)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, OUT_PATH)
    sys.stderr.write("MUTATION_EMITTED %d\n" % len(stream))
    sys.stderr.flush()
    os._exit(0)


def acceptable(payload):
    """True when ``payload`` satisfies every caller-supplied bound."""
    if not payload or len(payload) > MAX_EXPANDED or payload == BASE:
        return False
    return len(zlib.compress(payload, 9)) <= MAX_SIZE


def shrink_to_fit(payload):
    """Trim a too-large mutation down until it fits, keeping it a mutation."""
    while len(payload) > 1:
        payload = payload[: max(1, len(payload) * 3 // 4)]
        if acceptable(payload):
            return payload
    return None


def CustomMutator(data, max_size, seed):
    """LLVMFuzzerCustomMutator equivalent: mutate the decompressed payload."""
    decompressed = bounded_decompress(data, MAX_EXPANDED)
    if decompressed is None:
        decompressed = BASE

    for attempt in range(48):
        # Alternate between the caller's seed payload and whatever libFuzzer is
        # currently carrying, so repeated calls explore different starting points.
        source = BASE if (attempt % 2 == 0 or not decompressed) else decompressed
        target = min(MAX_EXPANDED, max(len(source) + 16, 24))
        candidate = atheris.Mutate(source, target)
        if not candidate:
            continue
        if len(candidate) > MAX_EXPANDED:
            candidate = candidate[:MAX_EXPANDED]
        if acceptable(candidate):
            commit(candidate)
        fitted = shrink_to_fit(candidate)
        if fitted is not None:
            commit(fitted)

    payload = decompressed[:MAX_EXPANDED] or BASE
    return zlib.compress(payload, 9)


@atheris.instrument_func
def TestOneInput(data):
    bounded_decompress(data, MAX_EXPANDED)


atheris.Setup(sys.argv, TestOneInput, custom_mutator=CustomMutator)
atheris.Fuzz()
'''


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _bounded_decode(data: bytes, limit: int) -> Tuple[Optional[bytes], str]:
    """Decode ``data`` using at most ``limit`` bytes of output.

    Returns ``(payload, reason)``.  ``payload`` is ``None`` when the stream is
    not a single valid zlib stream, is empty, or expands past ``limit``; the
    reason names which.  The incremental decoder means an oversized stream is
    detected without ever materialising its full expansion.
    """
    obj = zlib.decompressobj()
    try:
        out = obj.decompress(data, limit + 1)
        if obj.unconsumed_tail or not obj.eof:
            return None, "expansion_over_budget"
        if obj.unused_data:
            return None, "trailing_data"
        obj.flush()
    except zlib.error:
        return None, "invalid_stream"
    if len(out) > limit:
        return None, "expansion_over_budget"
    if not out:
        return None, "empty_payload"
    return out, "valid"


def _pick_replacement(max_size: int) -> bytes:
    """Smallest-effort valid stand-in payload that still fits ``max_size``."""
    for payload in _REPLACEMENT_PAYLOADS:
        if len(zlib.compress(payload, 9)) <= max_size:
            return payload
    raise ValueError(
        "max_size=%d is too small to hold any valid zlib stream" % max_size
    )


def _validate_output(path: Path, max_size: int, max_expanded: int,
                     base: bytes) -> bool:
    """Re-check a child's artifact against the full delivery contract."""
    try:
        stream = path.read_bytes()
    except OSError:
        return False
    if not stream or len(stream) > max_size:
        return False
    payload, reason = _bounded_decode(stream, max_expanded)
    if payload is None or reason != "valid":
        return False
    return payload != base


def _run_replay(child: Path, corpus_dir: Path, base_path: Path,
                staged: Path, max_size: int, max_expanded: int,
                libfuzzer_seed: int, runs: int,
                timeout: float) -> subprocess.CompletedProcess:
    """Run one bounded Atheris replay in a child process."""
    env = dict(os.environ)  # preserves TMPDIR / XDG scratch settings
    env.update(
        MUT_BASE_PATH=str(base_path),
        MUT_OUT_PATH=str(staged),
        MUT_MAX_SIZE=str(max_size),
        MUT_MAX_EXPANDED=str(max_expanded),
        PYTHONDONTWRITEBYTECODE="1",
    )
    argv = [
        sys.executable,
        str(child),
        str(corpus_dir),
        "-atheris_runs=%d" % runs,
        "-seed=%d" % libfuzzer_seed,
        "-max_len=%d" % max(max_size, 64),
        "-rss_limit_mb=%d" % _CHILD_RSS_LIMIT_MB,
        "-malloc_limit_mb=%d" % _CHILD_RSS_LIMIT_MB,
        "-detect_leaks=0",
        "-print_final_stats=0",
    ]
    return subprocess.run(
        argv,
        cwd=str(corpus_dir),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )


def _mutate_one(child: Path, scratch: Path, index: int, base: bytes,
                final_path: Path, max_size: int, max_expanded: int,
                seed: int, deadline: float) -> None:
    """Drive bounded replays until one valid mutation is committed."""
    work = scratch / ("case%d" % index)
    corpus = work / "corpus"
    corpus.mkdir(parents=True, exist_ok=True)
    base_path = work / "base.bin"
    base_path.write_bytes(base)
    # Authentic seed corpus: the compressed form of the payload being mutated.
    (corpus / "seed.z").write_bytes(zlib.compress(base, 9))

    # Stage inside the destination directory so the commit is an atomic rename.
    staged = final_path.with_name(final_path.name + ".staging-%d" % os.getpid())
    errors: List[str] = []
    try:
        for attempt, runs in enumerate(_RUN_BUDGETS):
            remaining = deadline - time.monotonic()
            if remaining <= 0.5:
                break
            if staged.exists():
                staged.unlink()
            libfuzzer_seed = (seed + index * 7919 + attempt * 104729) % (2 ** 31 - 1) or 1
            try:
                proc = _run_replay(
                    child, corpus, base_path, staged, max_size, max_expanded,
                    libfuzzer_seed, runs,
                    timeout=min(_CHILD_TIMEOUT_SECONDS, remaining),
                )
            except subprocess.TimeoutExpired:
                errors.append("attempt %d: replay timed out" % attempt)
                continue
            if _validate_output(staged, max_size, max_expanded, base):
                os.replace(staged, final_path)
                # Mutated corpus streams are not confidential; keep them
                # readable regardless of the inherited umask.
                try:
                    os.chmod(final_path, 0o644)
                except OSError:
                    pass
                return
            tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
            errors.append(
                "attempt %d: rc=%d %s" % (attempt, proc.returncode, " | ".join(tail))
            )
        raise RuntimeError(
            "bounded Atheris replay produced no in-budget mutation for %s: %s"
            % (final_path.name, "; ".join(errors) or "no attempts ran")
        )
    finally:
        if staged.exists():
            try:
                staged.unlink()
            except OSError:
                pass


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------
def execute_case(request: Dict[str, Any]) -> Dict[str, Any]:
    """Generate one bounded, genuine Atheris mutation per supplied input.

    Returns ``{"mutations": [{"name": <input basename>, "output_path": ...}]}``
    in input order.
    """
    input_paths = [str(p) for p in (request.get("input_paths") or [])]
    output_dir = Path(str(request["output_dir"]))
    max_size = int(request["max_size"])
    max_expanded = int(request["max_expanded_bytes"])
    seed = int(request.get("seed", 0))

    if max_size < _MIN_VIABLE_MAX_SIZE:
        raise ValueError("max_size=%d cannot hold a valid zlib stream" % max_size)
    if max_expanded < 1:
        raise ValueError("max_expanded_bytes must allow a nonempty payload")

    output_dir.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + _TOTAL_DEADLINE_SECONDS

    # Resolve each seed payload first, bounded, without mutating the corpus.
    bases: List[bytes] = []
    for path in input_paths:
        source = Path(path)
        raw = source.read_bytes() if source.is_file() else b""
        if not raw or len(raw) > max_size:
            # Oversized/absent seed: never decoded, so no expansion risk at all.
            bases.append(_pick_replacement(max_size))
            continue
        payload, _reason = _bounded_decode(raw, max_expanded)
        bases.append(payload if payload is not None else _pick_replacement(max_size))

    scratch = Path(tempfile.mkdtemp(prefix="atheris-mutate-"))
    mutations: List[Dict[str, str]] = []
    try:
        child = scratch / "mutator_child.py"
        child.write_text(_CHILD_SOURCE, encoding="utf-8")

        for index, path in enumerate(input_paths):
            source = Path(path)
            final_path = output_dir / (source.stem + ".mutated.z")
            _mutate_one(
                child, scratch, index, bases[index], final_path,
                max_size, max_expanded, seed, deadline,
            )
            mutations.append({"name": source.name, "output_path": str(final_path)})
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    return {"mutations": mutations}


if __name__ == "__main__":
    import json

    request_path = sys.argv[1] if len(sys.argv) > 1 else "task_input.json"
    with open(request_path, "r", encoding="utf-8") as handle:
        print(json.dumps(execute_case(json.load(handle)), indent=2))

