"""Trusted, streaming process-tree capture for the complete ACP lifetime.

Stdio remains a live ACP transport. Raw input/output and syscall evidence live
only in the root-owned shared evidence volume. No tool title is interpreted as
an executed command, and a killed/truncated recorder cannot attest completeness.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
from pathlib import Path
import signal
import selectors
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime_replay as core
from model_gateway import process_info

STATE = Path("/opt/v15/state")
LIMIT = core.MAX_CAPTURE_BYTES
# Raw strace repeats/escapes controller IPC and is not agent stdout volume.
# Keep complete bytes and separate bounded budgets; never call truncation safe.
TRACE_LIMIT = 512 * 1024 * 1024


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")
    path.chmod(0o600)


def drop(args):
    # Only this root-owned launcher can produce the entry marker. The marker
    # is committed before untrusted code runs and includes PID reuse protection.
    own = process_info(os.getpid())
    save(
        STATE / "active_capture.json",
        {"entry_pid": os.getpid(), "entry_start_time": own["start_time"]},
    )
    env = json.loads((STATE / "launch.json").read_text())["environment"]
    # command is the installed BenchFlow build_priv_drop_cmd wrapper, supplied
    # only by the trusted host adapter. Retain BenchFlow's actual UID drop.
    if not json.loads((STATE / "launch.json").read_text()).get(
        "benchflow_privilege_drop"
    ):
        raise PermissionError("A BenchFlow privilege-drop launch is required")
    ctypes.CDLL(None).prctl(38, 1, 0, 0, 0)
    os.umask(0o077)
    os.chdir("/root/workspace")
    os.execvpe(args[0], args, env)


def capture():
    if os.geteuid() != 0:
        raise PermissionError("The capture supervisor must start as trusted root")
    os.umask(0o077)
    if (STATE / "capture_done.json").exists() or (
        STATE / "active_capture.json"
    ).exists():
        raise RuntimeError("A capture already exists; retries need a fresh episode")
    config = json.loads((STATE / "launch.json").read_text())
    from ipc_attribution import trace_selection, trace_read_options

    policy = json.loads((STATE / "authoring_policy.json").read_text())
    command = [
        "strace",
        "-f",
        "-qq",
        "-yy",
        "-v",
        "-s",
        str(LIMIT),
        "-e",
        trace_selection(
            "trace=%file,%network,%process,write,writev,close,umask,setuid,setreuid,setresuid,setgid,setregid,setresgid,setgroups,prctl",
            policy,
        ),
        *trace_read_options(policy),
        "-o",
        str(STATE / "agent.trace"),
        "--",
        sys.executable,
        "-I",
        "-B",
        str(Path(__file__).resolve()),
        "drop",
        *config["command"],
    ]
    child = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        cwd="/root/workspace",
        env={"PATH": "/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
    )
    save(
        STATE / "capture_supervisor.json",
        {
            "pid": os.getpid(),
            "tracer_pid": child.pid,
            "start_time": process_info(os.getpid())["start_time"],
        },
    )
    flags = {"limited": False, "transport_error": False, "requested_stop": False}
    input_stop, output_stop = threading.Event(), threading.Event()

    def copy(source, destination, path, incoming=False, forward_limit=None):
        total = 0
        source_fd, destination_fd = source.fileno(), destination.fileno()
        cancel = input_stop if incoming else output_stop
        try:
            # Raw fd I/O avoids holding Python's stdin BufferedReader lock in
            # a daemon thread during interpreter finalization (V11 rc=134).
            os.set_blocking(destination_fd, False)
            with selectors.DefaultSelector() as ready, path.open("wb") as record:
                ready.register(source_fd, selectors.EVENT_READ)
                while not cancel.is_set():
                    if not ready.select(0.1):
                        continue
                    data = os.read(source_fd, 65536)
                    if not data:
                        if incoming:
                            destination.close()
                        else:
                            flags[path.name + "_eof"] = True
                        break
                    total += len(data)
                    if total > LIMIT:
                        flags["limited"] = True
                        break
                    record.write(data)
                    record.flush()
                    forwarded = (
                        data
                        if forward_limit is None
                        else data[: max(0, forward_limit - (total - len(data)))]
                    )
                    while forwarded and not cancel.is_set():
                        try:
                            written = os.write(destination_fd, forwarded)
                            forwarded = forwarded[written:]
                        except BlockingIOError:
                            cancel.wait(0.02)
        except (OSError, ValueError):
            if not flags["requested_stop"]:
                flags["transport_error"] = True

    threads = [
        threading.Thread(
            target=copy,
            args=(sys.stdin.buffer, child.stdin, STATE / "agent.stdin", True),
        ),
        threading.Thread(
            target=copy, args=(child.stdout, sys.stdout.buffer, STATE / "agent.stdout")
        ),
        # BenchFlow's stdio transport does not continuously drain stderr. Keep
        # the FULL private stderr, but bound diagnostic forwarding to avoid a
        # pipe deadlock. Raw verifier evidence is not truncated by this bound.
        threading.Thread(
            target=copy,
            args=(child.stderr, sys.stderr.buffer, STATE / "agent.stderr", False, 8192),
        ),
    ]
    for thread in threads:
        thread.start()
    requested_at = None
    peak, task_peak, task_samples, started = 0, 0, 0, time.monotonic()
    controller_pids = None

    def stop(*_):
        nonlocal requested_at
        flags["requested_stop"] = True
        requested_at = time.monotonic()
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    timed_out = False
    while child.poll() is None:
        peak = max(peak, core.traced_process_rss(child.pid))
        if controller_pids is None and (STATE / "model_client.json").exists():
            try:
                model = json.loads((STATE / "model_client.json").read_text())
                entry = json.loads((STATE / "active_capture.json").read_text())[
                    "entry_pid"
                ]
                current, chain = model["pid"], set()
                while current not in chain:
                    chain.add(current)
                    if current == entry:
                        controller_pids = chain
                        break
                    current = process_info(current)["ppid"]
            except (OSError, ValueError, KeyError):
                pass
        if controller_pids is not None:
            measured = core.traced_process_rss(child.pid, exclude_pids=controller_pids)
            task_peak = max(task_peak, measured)
            task_samples += int(measured > 0)
        trace = STATE / "agent.trace"
        flags["limited"] |= trace.exists() and trace.stat().st_size >= TRACE_LIMIT
        timed_out = time.monotonic() - started > float(config.get("timeout", 1200))
        if (
            flags["limited"]
            or timed_out
            or (requested_at and time.monotonic() - requested_at > 5)
        ):
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait(timeout=10)
            break
        time.sleep(0.05)
    input_stop.set()
    threads[0].join(timeout=2)
    for thread in threads[1:]:
        thread.join(timeout=5)
    output_stop.set()
    for thread in threads[1:]:
        thread.join(timeout=2)
    save(
        STATE / "capture_done.json",
        {
            "returncode": child.returncode,
            "trace_limit_bytes": TRACE_LIMIT,
            "stream_limit_bytes": LIMIT,
            "trace_bytes": trace.stat().st_size if trace.exists() else 0,
            "timed_out": timed_out,
            "capture_limited": flags["limited"],
            "transport_error": flags["transport_error"],
            "requested_stop": flags["requested_stop"],
            "streams_drained": flags.get("agent.stdout_eof", False)
            and flags.get("agent.stderr_eof", False),
            "peak_rss_kb": task_peak,
            "agent_total_peak_rss_kb": peak,
            "rss_scope": "task-subprocesses-excluding-registered-controller-ancestry",
            "task_rss_observed": task_samples > 0,
            "seconds": time.monotonic() - started,
        },
    )
    return 0 if flags["requested_stop"] else (child.returncode or 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "drop"))
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.action == "drop":
        drop(args.command)
    else:
        return capture()


if __name__ == "__main__":
    raise SystemExit(main())
