#!/usr/bin/env python3
"""Package only reviewed V4 task changes, using this checkout's own sources."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from package_release import ROOT, check_release, remove_sg, runtime_files

FIRST_ROUND_REPAIRS = {
    10: "bounded-audit-event-controller",
    35: "gallery-card-visual-brief",
    83: "scoped-light-curve-periodogram",
}
ROUND2_REPAIRS = {
    31: "exhibit-panel-condition-review",
    51: "offline-variable-duration-scheduler",
    52: "offline-wheelhouse-install",
    53: "offline-xlsx-cell-preservation",
    81: "scoped-gdp-workbook-edit",
    83: "scoped-light-curve-periodogram",
    94: "single-cell-recovery-workbook",
    96: "targeted-launch-status-correction",
    99: "template-slide-resequence",
}
REPAIRS = FIRST_ROUND_REPAIRS | ROUND2_REPAIRS
BASELINE = ROOT / "review/v4/source_baseline.json"


def _historical_bytes(path):
    data = path.read_bytes()
    if path.name == "Dockerfile" and path.parent.name == "environment":
        # Normalize the Git-packaging empty-helpers fix against historical pre-release baselines.
        data = data.replace(
            b"RUN mkdir -p /opt/v15/environment/helpers\n",
            b"COPY helpers/ /opt/v15/environment/helpers/\n",
        )
    return data


def hashes():
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(_historical_bytes(path)).hexdigest()
        for condition in ("with_SG", "without_SG")
        for path in sorted((ROOT / condition).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def check_preservation():
    old, current = json.loads(BASELINE.read_text()), hashes()
    untouched = lambda name: Path(name).parts[1] not in REPAIRS.values()
    before = {name: value for name, value in old.items() if untouched(name)}
    after = {name: value for name, value in current.items() if untouched(name)}
    if before != after:
        changed = [name for name in before.keys() | after.keys() if before.get(name) != after.get(name)]
        raise SystemExit("Unexpected changes outside the reviewed tasks: " + repr(changed[:30]))
    print(f"Preserved all {len(before)} source/build-context files in {100-len(REPAIRS)} paired tasks since the initial V4 baseline")


def refresh():
    for audit_id, slug in REPAIRS.items():
        source, target = ROOT / "with_SG" / slug, ROOT / "without_SG" / slug
        shutil.copytree(source, target, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (target / "task.md").write_text(remove_sg((source / "task.md").read_text()))
        for task, condition in ((source, "with_SG"), (target, "without_SG")):
            meta = json.loads((task / "case_metadata.json").read_text())
            meta.update(patchbench_version="4", version="V4", condition=condition)
            if audit_id in FIRST_ROUND_REPAIRS:
                meta["review_v4"] = {"audit_id": audit_id, "report": "../../docs/v4_review.md"}
            if audit_id in ROUND2_REPAIRS:
                meta["review_v4_round2"] = {"audit_id": audit_id, "report": "../../docs/v4_round2_review.md"}
            text = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
            (task / "case_metadata.json").write_text(text)
            (task / "verifier/case_metadata.json").write_text(text)
            hidden = task / "environment/.patchbench/verifier"
            for path in [*runtime_files(), *(task / "verifier").iterdir()]:
                if path.is_file() and path.suffix != ".pyc" and path.name != "test.sh":
                    shutil.copyfile(path, hidden / path.name)
    manifest = json.loads((ROOT / "manifest.json").read_text())
    manifest.update(schema="patchbench.release.4", revision="V4", repaired_task_count=len(REPAIRS),
                    unchanged_task_count=100-len(REPAIRS), repaired_tasks=sorted(REPAIRS.values()))
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    check_release()
    check_preservation()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.snapshot:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        with BASELINE.open("x") as stream:
            json.dump(hashes(), stream, indent=2)
        print("Recorded local pre-edit task hashes; future checks need no V3 checkout")
    elif args.check:
        check_release()
        check_preservation()
    else:
        refresh()
