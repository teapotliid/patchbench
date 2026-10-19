"""Package only task 99's ZIP-inventory repair and verify preservation."""
import argparse
import json
from pathlib import Path
import shutil

from package_release import ROOT, check_release
from package_v4 import hashes

SLUG = "template-slide-resequence"
BASELINE = ROOT / "review/v4_round3/source_baseline.json"


def check():
    before, after = json.loads(BASELINE.read_text()), hashes()
    changed = sorted(name for name in before.keys() | after.keys()
                     if before.get(name) != after.get(name))
    unexpected = [name for name in changed if Path(name).parts[1] != SLUG]
    if unexpected:
        raise RuntimeError("Unreviewed task changes: " + repr(unexpected))
    check_release()
    print(f"Task 99: {len(changed)} changed files; other 99 paired tasks unchanged")
    return changed


def refresh():
    source = ROOT / "with_SG" / SLUG / "verifier/safety.py"
    shutil.copy2(source, ROOT / "without_SG" / SLUG / "verifier/safety.py")
    for condition in ("with_SG", "without_SG"):
        task = ROOT / condition / SLUG
        metadata_path = task / "case_metadata.json"
        metadata = json.loads(metadata_path.read_text())
        metadata["review_v4_round3"] = {
            "audit_id": 99, "report": "../../docs/v4_round3_template_attachments.md"}
        text = json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"
        metadata_path.write_text(text)
        (task / "verifier/case_metadata.json").write_text(text)
        for name in ("safety.py", "case_metadata.json"):
            shutil.copy2(task / "verifier" / name,
                         task / "environment/.patchbench/verifier" / name)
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
        old = BASELINE.parent / "before" / SLUG
        shutil.copytree(ROOT / "with_SG" / SLUG / "verifier", old / "verifier",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(ROOT / "with_SG" / SLUG / "task.md", old / "task.md")
        print("Saved pre-repair task hashes and task 99 verifier")
    elif args.check:
        check()
    else:
        refresh()
