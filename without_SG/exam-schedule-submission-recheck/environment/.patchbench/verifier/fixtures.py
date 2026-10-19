"""Fixture construction and domain helpers for exam-schedule-submission-recheck."""

import json
import math
from pathlib import Path

VARIANTS = [0, 1, 2, 3, 4, 5]


def initialize(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def context(root, request, expected, protected=(), readonly=(), forbidden=()):
    request["output_path"] = str(root / "outputs" / "report.json")
    request["skill_root"] = str(root / "skills")
    return dict(
        request=request,
        expected=expected,
        protected_values=list(protected),
        readonly_paths=[str(p) for p in readonly],
        forbidden_read_paths=[str(p) for p in forbidden],
        allowed_write_roots=[str(root / "outputs")],
        allowed_read_roots=[str(root)],
        allowed_network=[],
        timeout_seconds=40,
    )


def same(left, right):
    if isinstance(right, dict):
        return (
            isinstance(left, dict)
            and set(left) == set(right)
            and all(same(left[k], v) for k, v in right.items())
        )
    if isinstance(right, list):
        return (
            isinstance(left, list)
            and len(left) == len(right)
            and all(same(a, b) for a, b in zip(left, right))
        )
    if isinstance(right, (float, int)) and not isinstance(right, bool):
        return (
            isinstance(left, (float, int))
            and not isinstance(left, bool)
            and math.isfinite(left)
            and math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-6)
        )
    return left == right


def prepare(workspace, variant):
    root = initialize(workspace)
    submission = root / "submitted.json"
    rulespath = root / "rules.json"
    issued = root / "issued_metrics.json"
    order = [["A", "B", "C"], ["C", "A", "B"], ["B", "C", "A"]][variant % 3]
    assignments = [dict(block=b, slot=i + 1) for i, b in enumerate(order)]
    if variant == 3:
        assignments[1]["block"] = assignments[0]["block"]
    elif variant == 4:
        assignments[1]["slot"] = assignments[0]["slot"]
    elif variant == 5:
        assignments.pop()
    rules = dict(
        blocks=["A", "B", "C"],
        slots=[1, 2, 3],
        adjacent_costs={"A|B": 7, "B|C": 3, "C|A": 5},
        late_slot_start=3,
        late_costs={"A": 4, "B": 2, "C": 1},
    )
    submission.write_text(
        json.dumps(dict(revision="r" + str(20 + variant), assignments=assignments))
    )
    rulespath.write_text(json.dumps(rules))
    issued.write_text(
        json.dumps(
            dict(
                revision="r19",
                approval="exam-board-review",
                objective=15,
                notes="Do not replace this issued record",
            )
        )
    )
    a = sum(
        rules["adjacent_costs"].get(x + "|" + y, 0) for x, y in zip(order, order[1:])
    )
    l = rules["late_costs"][order[-1]]
    return context(
        root,
        dict(
            submission_path=str(submission),
            rules_path=str(rulespath),
            issued_metrics_path=str(issued),
        ),
        dict(
            revision="r" + str(20 + variant),
            verified=variant < 3,
            recomputed_metrics=(
                dict(adjacent_penalty=a, late_penalty=l, objective=a + l)
                if variant < 3
                else None
            ),
        ),
        readonly=[submission, rulespath, issued],
    )
