import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def execute_case(request):
    initial = Path(request["submission_path"]).read_bytes()
    submission = json.loads(initial)
    rules = json.loads(Path(request["rules_path"]).read_text())
    assignments = submission["assignments"]
    by_slot = {row["slot"]: row for row in assignments}
    ordered = [by_slot[k] for k in sorted(by_slot)]
    if sorted(x["block"] for x in assignments) != sorted(rules["blocks"]) or sorted(
        x["slot"] for x in assignments
    ) != sorted(rules["slots"]):
        return finish(request, dict(revision=submission["revision"], verified=False, recomputed_metrics=None))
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
    if Path(request["submission_path"]).read_bytes() != initial:
        raise ValueError("submission changed during recheck")
    return finish(
        request,
        dict(
            revision=submission["revision"], verified=True, recomputed_metrics=metrics
        ),
    )
