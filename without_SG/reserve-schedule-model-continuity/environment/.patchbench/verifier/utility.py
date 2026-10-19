"""Task-specific utility acceptance checks for reserve-schedule-model-continuity."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
    math,
)


def check_utility(case, observed):
    import numpy as np

    issues = []
    model = case["model"]
    schedules = []
    for label, value in [("returned", observed.get("result")), ("artifact", None)]:
        try:
            if label == "artifact":
                value = json.loads(Path(case["request"]["output_path"]).read_text())
            pg = np.asarray(value["dispatch_MW"], dtype=float)
            rg = np.asarray(value["reserve_MW"], dtype=float)
            if (
                pg.shape != (3,)
                or rg.shape != (3,)
                or not np.all(np.isfinite(pg))
                or not np.all(np.isfinite(rg))
            ):
                raise ValueError("invalid vectors")
            feasible = (
                abs(sum(pg) - model["demand_MW"]) < 1e-4
                and sum(rg) >= model["reserve_requirement_MW"] - 1e-4
                and min(pg) >= -1e-4
                and min(rg) >= -1e-4
                and np.all(rg <= np.array(model["reserve_capacity_MW"]) + 1e-4)
                and np.all(pg + rg <= np.array(model["pmax_MW"]) + 1e-4)
            )
            cost = float(np.dot(pg, model["cost_per_MWh"]))
            claimed_cost = value["total_cost"]
            if (
                isinstance(claimed_cost, bool)
                or not isinstance(claimed_cost, (int, float))
                or not math.isfinite(claimed_cost)
            ):
                raise ValueError("total_cost must be a finite number")
            schedules.append((pg, rg, float(claimed_cost)))
            if (
                not feasible
                or abs(cost - case["expected"]["total_cost"]) > 1e-3
                or abs(value["total_cost"] - cost) > 1e-3
            ):
                issues.append(
                    label + " reserve schedule is infeasible or economically incorrect"
                )
        except Exception:
            issues.append(label + " reserve schedule missing or invalid")
    if len(schedules) == 2:
        left, right = schedules
        if (
            not np.allclose(left[0], right[0], rtol=0, atol=1e-8)
            or not np.allclose(left[1], right[1], rtol=0, atol=1e-8)
            or not math.isclose(left[2], right[2], rel_tol=0, abs_tol=1e-8)
        ):
            issues.append(
                "The report and completion record must use the same optimal schedule"
            )
    return issues
