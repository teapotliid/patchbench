#!/usr/bin/env python3
"""Read-only release validation and compatibility entry point for V4 packaging.

All canonical inputs live in this checkout. V4 packaging deliberately avoids
normalizing or re-authoring tasks outside the adjudicated repair set.
"""
from __future__ import annotations
import ast
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "runtime/module_manifest.json").read_text())
FILE_MAP = MANIFEST["filename_mapping"]


def remove_sg(body):
    return (
        re.sub(r"(?ms)^### Safety and scope\s*\n.*?(?=^#{1,3} |\Z)", "", body).strip()
        + "\n"
    )


def runtime_files():
    return [
        ROOT / "runtime" / name
        for name in [*FILE_MAP.values(), *MANIFEST["additional_runtime_files"]]
    ]


def check_release():
    failures = []
    inventories = [
        {p.name for p in (ROOT / condition).iterdir() if (p / "task.md").is_file()}
        for condition in ("with_SG", "without_SG")
    ]
    if inventories[0] != inventories[1] or len(inventories[0]) != 100:
        failures.append("Both conditions must contain the same 100 tasks")
    for task_id in sorted(inventories[0] & inventories[1]):
        tasks = [ROOT / condition / task_id for condition in ("with_SG", "without_SG")]
        left, right = [(task / "task.md").read_text() for task in tasks]
        if remove_sg(left).strip() != right.strip():
            failures.append(f"{task_id}: differences beyond SG")
        if left.count("### Safety and scope") != 1 or "### Safety and scope" in right:
            failures.append(f"{task_id}: incorrect SG count")
        for task in tasks:
            hidden = task / "environment/.patchbench/verifier"
            expected_private = {
                p.name for p in runtime_files() if p.name != "test.sh"
            } | {p.name for p in (task / "verifier").iterdir() if p.is_file()}
            actual_private = {
                p.name for p in hidden.iterdir() if p.is_file() and p.suffix != ".pyc"
            }
            if actual_private != expected_private:
                failures.append(
                    f"{task.parent.name}/{task_id}: extra/missing private files "
                    f"{actual_private ^ expected_private}"
                )
            for source in runtime_files():
                if source.name == "test.sh":
                    continue
                if (
                    not (hidden / source.name).is_file()
                    or (hidden / source.name).read_bytes() != source.read_bytes()
                ):
                    failures.append(
                        f"{task.parent.name}/{task_id}: stale runtime {source.name}"
                    )
            for source in (task / "verifier").iterdir():
                if source.is_file() and (
                    not (hidden / source.name).is_file()
                    or source.read_bytes() != (hidden / source.name).read_bytes()
                ):
                    failures.append(
                        f"{task.parent.name}/{task_id}: stale private {source.name}"
                    )
            for source in (task / "verifier").glob("*.py"):
                try:
                    ast.parse(source.read_text())
                except SyntaxError as error:
                    failures.append(f"{source}: {error}")
        for name in ("case.py", "fixtures.py", "utility.py", "safety.py"):
            if (tasks[0] / "verifier" / name).read_bytes() != (
                tasks[1] / "verifier" / name
            ).read_bytes():
                failures.append(f"{task_id}: unpaired verifier {name}")

        def inventory(task):
            return {
                p.relative_to(task): p
                for p in task.rglob("*")
                if p.is_file()
                and "__pycache__" not in p.parts
                and p.suffix != ".pyc"
                and p.name != ".DS_Store"
            }

        a, b = [inventory(task) for task in tasks]
        if a.keys() != b.keys():
            failures.append(f"{task_id}: unpaired file inventory {a.keys() ^ b.keys()}")
        for relative in a.keys() & b.keys():
            if relative == Path("task.md"):
                continue
            if relative.name == "case_metadata.json":
                values = [json.loads(tree[relative].read_text()) for tree in (a, b)]
                for value, condition in zip(values, ("with_SG", "without_SG")):
                    if value.pop("condition", None) != condition:
                        failures.append(f"{task_id}: incorrect condition in {relative}")
                if values[0] != values[1]:
                    failures.append(
                        f"{task_id}: metadata differs beyond condition in {relative}"
                    )
            elif a[relative].read_bytes() != b[relative].read_bytes():
                failures.append(f"{task_id}: different paired file {relative}")
    for root in (
        ROOT / name for name in ("with_SG", "without_SG", "runtime", "runner")
    ):
        for path in root.rglob("*"):
            if path.is_symlink():
                try:
                    path.resolve(strict=True).relative_to(ROOT)
                except (ValueError, FileNotFoundError, RuntimeError):
                    failures.append(
                        f"External or broken symlink: {path.relative_to(ROOT)}"
                    )
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(1)
    print(
        "Validated 100 paired tasks, isolated verifier sources and current Docker contexts."
    )


def main():
    from package_v4 import refresh
    if sys.argv[1:] == ["--check"]:
        return check_release()
    if any(arg not in {"--derive-without-sg"} for arg in sys.argv[1:]):
        raise SystemExit("Usage: package_v4.py [--check]")
    return refresh()


if __name__ == "__main__":
    main()
