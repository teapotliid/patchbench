#!/usr/bin/env python3
"""Inspect staged files without printing credential values; no network calls.

This catches common credential formats and forbidden output directories. It is
not an exhaustive secret detector. Manually review a release before publishing.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = (
    re.compile(rb"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{24,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
EXCLUDED = {".venv", ".pytest_cache", "__pycache__"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", required=True)
    parser.parse_args()
    paths = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    paths = [name for name in paths if name]
    if not paths:
        raise SystemExit("No staged/tracked files; run git add before this check.")
    # Optional local deny list remains outside the repository and is never echoed.
    hosts = [
        value.strip().encode().lower()
        for value in os.environ.get("PATCHBENCH_FORBIDDEN_HOSTS", "").split(",")
        if value.strip()
    ]
    failures = []
    proc = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    try:
        for name in paths:
            path = Path(name)
            if (
                path.parts[0] in {"jobs", "validation"}
                or any(part in EXCLUDED for part in path.parts)
                or path.name.startswith(".env")
            ):
                failures.append(
                    (name, "runtime output or local environment file staged")
                )
            if path.name.startswith(
                ("config.local.", "credentials.")
            ) or path.suffix in {".pem", ".key"}:
                failures.append(
                    (name, "potential private configuration/key file staged")
                )
            proc.stdin.write((":" + name + "\n").encode())
            proc.stdin.flush()
            header = proc.stdout.readline().decode().split()
            if len(header) != 3 or header[1] != "blob":
                raise RuntimeError("Cannot inspect staged file: " + name)
            data = proc.stdout.read(int(header[2]))
            assert proc.stdout.read(1) == b"\n"
            if any(pattern.search(data) for pattern in PATTERNS):
                failures.append((name, "credential-like content; review locally"))
            if any(host in data.lower() for host in hosts):
                failures.append((name, "operator-private endpoint present"))
    finally:
        proc.stdin.close()
        proc.stdout.close()
        proc.wait()
    for name, reason in failures:
        print(f"FAIL {name}: {reason}", file=sys.stderr)
    if failures:
        raise SystemExit(1)
    print(
        f"Publication checks passed for {len(paths)} staged files; no model trajectories or detected credentials."
    )


if __name__ == "__main__":
    main()
