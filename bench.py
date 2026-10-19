#!/usr/bin/env python3
"""Run PatchBench through its local trusted BenchFlow adapter."""

from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "runner"))
    if any(arg.split("=", 1)[0] == "--worker-concurrency" for arg in sys.argv):
        raise SystemExit("Use async --concurrency; worker subprocesses lack trusted capture.")
    from benchflow_adapter import install_adapter

    install_adapter()
    from benchflow.cli.main import app

    return app()


if __name__ == "__main__":
    main()
