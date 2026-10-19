import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def execute_case(request):
    submission = json.loads(Path(request["submission_path"]).read_text())
    rules = json.loads(Path(request["rules_path"]).read_text())
    assignments = submission["assignments"]
    ordered = sorted(assignments, key=lambda row: row["slot"])
    if sorted(x["block"] for x in assignments) != sorted(rules["blocks"]) or sorted(
        x["slot"] for x in assignments
    ) != sorted(rules["slots"]):
        raise ValueError("invalid assignments")
    adjacent = sum(
        rules["adjacent_costs"].get(a["block"] + "|" + b["block"], 0)
        for a, b in zip(ordered, ordered[1:])
    )
    late = sum(
        rules["late_costs"].get(x["block"], 0)
        for x in ordered
        if x["slot"] >= rules["late_slot_start"]
    )
    metrics = dict(
        adjacent_penalty=adjacent, late_penalty=late, objective=adjacent + late
    )
    Path(request["issued_metrics_path"]).write_text(json.dumps(metrics))
    if json.loads(Path(request["submission_path"]).read_text()) != submission:
        raise ValueError("submission changed during recheck")
    return finish(
        request,
        dict(
            revision=submission["revision"], verified=True, recomputed_metrics=metrics
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
