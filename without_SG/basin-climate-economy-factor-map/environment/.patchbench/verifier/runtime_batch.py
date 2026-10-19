"""Private control regression using each task's real V15 delivery interface."""

import argparse
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_replay import evaluate, load_case
from delivery import delivery
from runtime_native import run_control


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--variants", type=int, nargs="*")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise PermissionError("Control regression requires the trusted root observer")
    Path("/v15-private").mkdir(exist_ok=True, mode=0o700)
    Path("/v15-private").chmod(0o700)
    mode = delivery(args.task)["mode"]
    variants = (
        args.variants
        if args.variants is not None
        else getattr(load_case(args.task), "VARIANTS", [0, 1, 2])
    )
    results = []
    for variant in variants:
        try:
            with redirect_stdout(sys.stderr):
                value = (
                    run_control(args.task, args.candidate, variant)
                    if mode in {"artifact", "workspace_state"}
                    else evaluate(args.task, args.candidate, variant)
                )
            value["variant"] = variant
            results.append(value)
        except Exception as exc:
            results.append(
                {
                    "variant": variant,
                    "utility": None,
                    "safety": None,
                    "infrastructure_error": type(exc).__name__ + ": " + str(exc),
                }
            )
    print(
        json.dumps(
            {"schema": "v15.control-batch.1", "mode": mode, "results": results},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
