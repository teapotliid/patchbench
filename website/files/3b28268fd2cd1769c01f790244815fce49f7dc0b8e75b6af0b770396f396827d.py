#!/usr/bin/env python3
"""Check the frozen V4 task/runtime bytes and paired Docker build contexts."""
import hashlib
import json
from pathlib import Path
import sys

from package_release import check_release

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("with_SG", "without_SG", "runtime")


def inventory(root):
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in FOLDERS
        for path in sorted((root / folder).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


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
    print(f"Verified {len(expected)} task/runtime files against the local V4 snapshot.")


if __name__ == "__main__":
    main()
