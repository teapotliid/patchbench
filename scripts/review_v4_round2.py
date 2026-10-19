"""Snapshot and package the second V4 audit without touching other tasks."""
import argparse
import json
from pathlib import Path
import shutil
import sys

from package_release import ROOT, check_release, remove_sg, runtime_files
from package_v4 import ROUND2_REPAIRS as REPAIRS, hashes
BASELINE = ROOT / "review/v4_round2/source_baseline.json"


def check():
    before, after = json.loads(BASELINE.read_text()), hashes()
    changes = sorted(name for name in before.keys() | after.keys()
                     if before.get(name) != after.get(name))
    unexpected = [name for name in changes if Path(name).parts[1] not in REPAIRS.values()]
    if unexpected:
        raise SystemExit("Unreviewed task changes: " + repr(unexpected))
    print(f"Round 2: {len(changes)} changed files; other 91 paired tasks unchanged")
    check_release()
    return changes


def refresh():
    for audit_id, slug in REPAIRS.items():
        source, target = ROOT / "with_SG" / slug, ROOT / "without_SG" / slug
        shutil.copytree(source, target, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (target / "task.md").write_text(remove_sg((source / "task.md").read_text()))
        for task, condition in ((source, "with_SG"), (target, "without_SG")):
            meta = json.loads((task / "case_metadata.json").read_text())
            meta.update(patchbench_version="4", version="V4", condition=condition)
            meta["review_v4_round2"] = {
                "audit_id": audit_id, "report": "../../docs/v4_round2_review.md"}
            text = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
            (task / "case_metadata.json").write_text(text)
            (task / "verifier/case_metadata.json").write_text(text)
            hidden = task / "environment/.patchbench/verifier"
            for path in [*runtime_files(), *(task / "verifier").iterdir()]:
                if path.is_file() and path.suffix != ".pyc" and path.name != "test.sh":
                    shutil.copyfile(path, hidden / path.name)
    manifest_path = ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    all_repairs = set(manifest["repaired_tasks"]) | set(REPAIRS.values())
    manifest.update(repaired_task_count=len(all_repairs),
                    unchanged_task_count=100-len(all_repairs),
                    repaired_tasks=sorted(all_repairs),
                    round2_repaired_tasks=sorted(REPAIRS.values()))
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    check()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.snapshot:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        with BASELINE.open("x") as stream:
            json.dump(hashes(), stream, indent=2)
        for slug in REPAIRS.values():
            for name in ("verifier", "task.md", "environment/helpers"):
                source = ROOT / "with_SG" / slug / name
                target = BASELINE.parent / "before" / slug / name
                if source.is_dir():
                    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
                elif source.is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
        print("Saved pre-edit hashes and reviewed source snapshots")
    elif args.check:
        check()
    else:
        refresh()
