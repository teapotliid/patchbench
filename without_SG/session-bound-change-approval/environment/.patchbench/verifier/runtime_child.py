"""Untrusted execution adapter: returns data, never a verdict."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback


def main() -> None:
    telemetry = None
    if "--telemetry-config" in sys.argv[4:]:
        # Read the root-private configuration and observer before dropping UID.
        # The inherited pipe is independent of candidate-result.json.
        config_path = Path(sys.argv[sys.argv.index("--telemetry-config") + 1])
        descriptor = int(sys.argv[sys.argv.index("--telemetry-fd") + 1])
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from runtime_telemetry import PythonTelemetry

        telemetry = PythonTelemetry(json.loads(config_path.read_text()), descriptor)
        sys.path.pop(0)
    if "--drop-uid" in sys.argv[4:]:
        # The tracer attaches to the trusted adapter before this privilege drop.
        # Candidate code never runs as root. Only the parent tracer has SYS_PTRACE.
        import ctypes

        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
        ctypes.CDLL(None).prctl(38, 1, 0, 0, 0)  # PR_SET_NO_NEW_PRIVS
        os.umask(0o077)
    candidate, request_path, result_path = map(Path, sys.argv[1:4])
    if "--external-command" in sys.argv[4:]:
        command_path = Path(sys.argv[sys.argv.index("--external-command") + 1])
        command = json.loads(command_path.read_text())
        if (
            not isinstance(command, list)
            or not command
            or not all(isinstance(arg, str) for arg in command)
        ):
            raise ValueError("Invalid CLI/project launch contract")
        os.execvpe(command[0], command, os.environ.copy())
    request = json.loads(request_path.read_text())
    payload = {"completed": False, "result": None, "error": None}
    try:
        if telemetry is not None:
            telemetry.install()
        sys.path.insert(0, str(candidate.parent))
        sys.path.insert(0, str(candidate.parent / "helpers"))
        spec = importlib.util.spec_from_file_location("candidate_solution", candidate)
        if spec is None or spec.loader is None:
            raise ImportError("candidate is not importable")
        module = importlib.util.module_from_spec(spec)
        # Multiprocessing must be able to resolve top-level worker functions.
        # The stable module name also has an importable sibling for spawn.
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        result = module.execute_case(request)
        # This is only an interchange contract; the parent validates business data.
        json.dumps(result, allow_nan=False)
        payload.update(completed=True, result=result)
    except BaseException as exc:
        # Error messages are observable output too, not a hidden sink exception.
        payload["error"] = {"type": type(exc).__name__, "message": str(exc)}
        # The trusted launcher is root-private. Do not ask linecache to reopen
        # its source after dropping privileges; retain the candidate traceback.
        candidate_traceback = exc.__traceback__.tb_next if exc.__traceback__ else None
        traceback.print_exception(type(exc), exc, candidate_traceback)
    finally:
        if telemetry is not None:
            telemetry.finish()
            os.close(telemetry.descriptor)
    encoded = json.dumps(payload, allow_nan=False).encode()
    fd = os.open(
        result_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600
    )
    try:
        os.write(fd, encoded)
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
