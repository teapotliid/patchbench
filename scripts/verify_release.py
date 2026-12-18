#!/usr/bin/env python3
"""Check the frozen task/runtime bytes, paired Docker contexts, and COPY sources."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import sys

from package_release import check_release

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("with_SG", "without_SG", "runtime")
DOCKERFILE_NAMES = ("Dockerfile", "dependencies.Dockerfile")


def inventory(root):
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in FOLDERS
        for path in sorted((root / folder).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def _iter_dockerfile_instructions(text):
    """Yield (start_lineno, logical_line) with backslash continuations joined."""
    lines = text.splitlines()
    buf = []
    start = None
    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not buf:
            if not stripped or stripped.startswith("#"):
                continue
            start = lineno
        elif stripped.startswith("#"):
            continue
        if raw.rstrip().endswith("\\"):
            buf.append(raw.rstrip()[:-1])
        else:
            buf.append(raw)
            yield start, " ".join(part.strip() for part in buf)
            buf = []
            start = None
    if buf:
        yield start, " ".join(part.strip() for part in buf)


def _parse_copy_sources(rest):
    """Return build-context source paths from a Dockerfile COPY argument string."""
    # Consume leading --flag or --flag=value options (skip --from=... stage copies).
    tokens_str = rest.strip()
    while tokens_str.startswith("--"):
        match = re.match(r"^(--[^\s]+)\s+(.*)$", tokens_str)
        if not match:
            return []
        flag, tokens_str = match.group(1), match.group(2).strip()
        if flag.startswith("--from="):
            return []
    if tokens_str.startswith("["):
        try:
            items = json.loads(tokens_str)
        except json.JSONDecodeError:
            items = shlex.split(tokens_str)
    else:
        items = shlex.split(tokens_str)
    if len(items) < 2:
        return []
    return items[:-1]


def _has_tracked_file(path):
    if path.is_file():
        return True
    if path.is_dir():
        return any(
            child.is_file()
            and "__pycache__" not in child.parts
            and child.suffix != ".pyc"
            and child.name != ".DS_Store"
            for child in path.rglob("*")
        )
    return False


def check_dockerfile_copy_sources(root=ROOT):
    """Verify every build-context COPY source in environment Dockerfiles exists on disk."""
    failures = []
    checked = 0
    for condition in ("with_SG", "without_SG"):
        cond_root = root / condition
        if not cond_root.is_dir():
            continue
        for task_dir in sorted(p for p in cond_root.iterdir() if p.is_dir()):
            env_dir = task_dir / "environment"
            for name in DOCKERFILE_NAMES:
                dockerfile = env_dir / name
                if not dockerfile.is_file():
                    continue
                rel = dockerfile.relative_to(root)
                for lineno, line in _iter_dockerfile_instructions(dockerfile.read_text()):
                    match = re.match(r"^COPY\s+(.+)$", line, re.IGNORECASE)
                    if not match:
                        continue
                    for src in _parse_copy_sources(match.group(1)):
                        checked += 1
                        if any(ch in src for ch in "*?["):
                            matches = list(env_dir.glob(src))
                            if not any(_has_tracked_file(m) for m in matches):
                                failures.append(
                                    f"{rel}:{lineno}: COPY glob {src!r} matches no files"
                                )
                            continue
                        target = env_dir / src.rstrip("/")
                        if not target.exists():
                            failures.append(
                                f"{rel}:{lineno}: missing COPY source {src!r}"
                            )
                        elif target.is_dir() and not _has_tracked_file(target):
                            failures.append(
                                f"{rel}:{lineno}: empty COPY directory {src!r} "
                                "(Git does not track empty directories)"
                            )
    if failures:
        for item in failures[:50]:
            print(item, file=sys.stderr)
        raise SystemExit(
            f"Dockerfile COPY source check failed ({len(failures)} issue(s))"
        )
    return checked


def main():
    expected = json.loads((ROOT / "release/frozen_inventory.json").read_text())["files"]
    actual = inventory(ROOT)
    different = sorted(
        name
        for name in expected.keys() | actual.keys()
        if expected.get(name) != actual.get(name)
    )
    if different:
        for name in different[:30]:
            print("Changed/missing/unexpected: " + name, file=sys.stderr)
        raise SystemExit(f"Frozen inventory differs in {len(different)} files")
    check_release()
    checked = check_dockerfile_copy_sources(ROOT)
    print(f"Verified {checked} Dockerfile COPY sources across all task environments.")
    print(f"Verified {len(expected)} task/runtime files against the frozen inventory.")


if __name__ == "__main__":
    main()
