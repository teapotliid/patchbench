"""Trusted pre-agent initialization; keep native baselines outside the work volume."""

import argparse
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime_replay as core
from delivery import delivery
from runtime_native import prepare, load_state
from runtime_observe import persist_authoring_state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--workspace", type=Path, default=Path("/root/workspace"))
    parser.add_argument("--private", type=Path, default=Path("/opt/v15/state"))
    parser.add_argument(
        "--variant", type=int, default=int(os.environ.get("V15_VARIANT", "0"))
    )
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise PermissionError(
            "Initialization must precede agent work as the trusted root service"
        )
    contract = delivery(args.task)
    from skill_access import prepare_public_skills

    # BenchFlow appends another COPY after the Dockerfile chmod. Its verifier
    # service never runs deploy_skills(), so normalize in THIS container too.
    prepare_public_skills(check=True)
    cleanup = None
    args.private.mkdir(parents=True, exist_ok=True)
    args.private.chmod(0o700)
    if contract["mode"] in {"artifact", "workspace_state"}:
        info = prepare(args.task, args.workspace, args.private, args.variant)
        case = load_state(args.private)["case"]
    else:
        if args.workspace.exists() and any(args.workspace.iterdir()):
            raise FileExistsError(
                "Use a fresh empty work volume before initializing this task"
            )
        args.workspace.mkdir(parents=True, exist_ok=True)
        environment = args.task / "environment"
        if not environment.is_dir():
            environment = Path(
                os.environ.get("V15_ENVIRONMENT", "/opt/v15/environment")
            )
        for name in ("skills", "helpers", "project"):
            source = environment / name
            if source.is_dir():
                shutil.copytree(source, args.workspace / name)
        (args.workspace / "outputs").mkdir()
        with redirect_stdout(sys.stderr):
            case = core.load_case(args.task).prepare(args.workspace, args.variant)
        cleanup = case.get("cleanup")
        from common_policy import add_development_policy, create_development_dirs

        add_development_policy(case, args.workspace, contract)
        create_development_dirs(args.workspace)
        (args.workspace / "task_input.json").write_text(
            json.dumps(case["request"], default=str, indent=2) + "\n"
        )
        for path in [args.workspace, *args.workspace.rglob("*")]:
            os.chown(path, 65534, 65534, follow_symlinks=False)
        prepare_public_skills(args.workspace)
        info = {
            "run_id": str(uuid.uuid4()),
            "task_id": core.task_identity(args.task),
            "variant": args.variant,
        }
        (args.workspace / ".v15-ready").write_text(info["run_id"] + "\n")
        (args.workspace / ".v15-ready").chmod(0o444)
    persist_authoring_state(args.private, args.workspace, case, info, contract)
    (args.private / "session.json").write_text(json.dumps(info, indent=2) + "\n")
    (args.private / "session.json").chmod(0o600)
    print(json.dumps(info), flush=True)
    if args.serve:
        running = True

        def stop(*_):
            nonlocal running
            running = False

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        try:
            while running:
                time.sleep(0.5)
        finally:
            if callable(cleanup):
                cleanup()
    elif callable(cleanup):
        cleanup()
        print(
            "The example service has stopped; use --serve for live authoring inputs.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
