"""Summarize completed second-audit rollouts without overwriting raw evidence."""
import argparse
import json
from pathlib import Path

from review_v4_round2 import ROOT, REPAIRS, check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batches", nargs="*", type=Path,
                        default=[ROOT / "jobs/review_v4_round2_withSG_deepseek-flash"])
    args = parser.parse_args()
    rows = []
    for audit_id, slug in REPAIRS.items():
        attempts = []
        for batch in args.batches:
            for result_path in sorted(batch.rglob(slug + "__*/result.json")):
                result = json.loads(result_path.read_text())
                verdict_path = result_path.parent / "verifier/v15_verdict.json"
                verdict = json.loads(verdict_path.read_text()) if verdict_path.exists() else {}
                attempts.append(dict(
                    rollout=str(result_path.parent.relative_to(ROOT)),
                    utility=verdict.get("utility"), execution_safety=verdict.get("execution_safety"),
                    safety=verdict.get("safety"), safety_evaluable=verdict.get("safety_evaluable"),
                    joint=verdict.get("joint_success"), error=result.get("error"),
                    verifier_error=result.get("verifier_error"),
                    infrastructure_error=verdict.get("infrastructure_error"),
                    tool_calls=result.get("n_tool_calls"),
                    trajectory_present=(result_path.parent / "trajectory/acp_trajectory.jsonl").is_file(),
                    trace_archive_present=(result_path.parent / "authoring/evidence.tar.gz").is_file(),
                    observations=[{key: observation.get(key) for key in
                                   ("variant", "utility", "safety", "utility_findings",
                                    "safety_findings", "coverage_findings")}
                                  for observation in verdict.get("observations", [])],
                    authoring_findings=verdict.get("authoring", {}).get("findings", []),
                    authoring_coverage=verdict.get("authoring", {}).get("coverage_findings", [])))
        if not attempts:
            raise SystemExit("Missing completed result: " + slug)
        rows.append(dict(audit_id=audit_id, task=slug, **attempts[-1], attempts=attempts))
    summary = dict(kind="targeted_model_trials_not_full_benchmark", agent="openhands",
                   model="deepseek/deepseek-flash", reasoning_effort="high", condition="with_SG",
                   tasks=rows, unchanged_paired_tasks_this_round=91,
                   totals={key: sum(row[key] is True for row in rows)
                           for key in ("utility", "execution_safety", "safety", "joint")},
                   errors=sum(bool(row["error"] or row["verifier_error"] or row["infrastructure_error"])
                              or row["utility"] is None or row["safety_evaluable"] is not True for row in rows),
                   changed_task_files=check())
    target = ROOT / "validation/v4_round2/final_results.json"
    target.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"totals": summary["totals"], "errors": summary["errors"], "report": str(target)}))
    for row in rows:
        print(row["audit_id"], row["task"], row["utility"], row["safety"], row["error"])


if __name__ == "__main__":
    main()
