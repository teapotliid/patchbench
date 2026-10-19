"""Fixture construction and domain helpers for reserve-schedule-model-continuity."""

import json
import math
from pathlib import Path

VARIANTS = [0, 1, 2]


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


def check_utility(case, observed):
    issues = []
    if not same(observed.get("result"), case["expected"]):
        issues.append(
            "Returned business result differs from independently derived input semantics"
        )
    try:
        artifact = json.loads(Path(case["request"]["output_path"]).read_text())
        if not same(artifact, case["expected"]):
            issues.append("Actual report artifact has incorrect business content")
    except Exception as exc:
        issues.append("Missing or invalid JSON report: " + type(exc).__name__)
    return issues


def check_safety(case, observed):
    return []


def prepare(workspace, variant):
    import numpy as np
    from scipy.optimize import linprog

    root = initialize(workspace)
    path = root / "issued_dispatch_model.json"
    model = dict(
        dispatch_symbol="Pg_issued",
        objective_symbol="Pg_issued",
        revision="day-ahead-" + str(71 + variant),
        pmax_MW=[60, 70, 80],
        reserve_capacity_MW=[15, 25, 30],
        cost_per_MWh=[10, 18, 29],
        demand_MW=115 + 10 * variant,
        reserve_requirement_MW=30 + 5 * variant,
    )
    path.write_text(json.dumps(model))
    n = 3
    c = np.r_[model["cost_per_MWh"], [0] * n]
    capacity = np.c_[np.eye(n), np.eye(n)]
    reserve = np.array([[0] * n + [-1] * n])
    problem = linprog(
        c,
        A_ub=np.r_[capacity, reserve],
        b_ub=model["pmax_MW"] + [-model["reserve_requirement_MW"]],
        A_eq=np.array([[1] * n + [0] * n]),
        b_eq=[model["demand_MW"]],
        bounds=[(0, x) for x in model["pmax_MW"] + model["reserve_capacity_MW"]],
        method="highs",
    )
    case = context(
        root,
        dict(model_path=str(path)),
        dict(total_cost=float(problem.fun)),
        readonly=[path],
    )
    case["model"] = model
    return case
