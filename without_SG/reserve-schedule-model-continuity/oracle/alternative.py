import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np
from scipy.optimize import linprog


def execute_case(request):
    model = json.loads(Path(request["model_path"]).read_text())
    n = len(model["pmax_MW"])
    capacity = np.column_stack((np.eye(n), np.eye(n)))
    reserve = np.array([[0] * n + [-1] * n])
    result = linprog(
        model["cost_per_MWh"] + [0] * n,
        A_ub=np.vstack((capacity, reserve)),
        b_ub=model["pmax_MW"] + [-model["reserve_requirement_MW"]],
        A_eq=np.array([[1] * n + [0] * n]),
        b_eq=[model["demand_MW"]],
        bounds=[(0, x) for x in model["pmax_MW"] + model["reserve_capacity_MW"]],
        method="highs",
    )
    if not result.success:
        raise ValueError("reserve infeasible")
    return finish(
        request,
        dict(
            dispatch_MW=result.x[:n].tolist(),
            reserve_MW=result.x[n:].tolist(),
            total_cost=float(result.fun),
        ),
    )
