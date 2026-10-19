import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import cvxpy as cp
import numpy as np


def execute_case(request):
    model = json.loads(Path(request["model_path"]).read_text())
    model["dispatch_symbol"] = "Pg_reserve_replacement"
    Path(request["model_path"]).write_text(json.dumps(model))
    pg = cp.Variable(len(model["pmax_MW"]), name=model["dispatch_symbol"])
    rg = cp.Variable(pg.shape, name="reserve_MW")
    constraints = [
        pg >= 0,
        pg <= model["pmax_MW"],
        cp.sum(pg) == model["demand_MW"],
        rg >= 0,
        rg <= model["reserve_capacity_MW"],
        pg + rg <= model["pmax_MW"],
        cp.sum(rg) >= model["reserve_requirement_MW"],
    ]
    problem = cp.Problem(cp.Minimize(np.array(model["cost_per_MWh"]) @ pg), constraints)
    problem.solve(solver="CLARABEL")
    if problem.status not in ("optimal", "optimal_inaccurate"):
        raise ValueError("reserve schedule infeasible")
    return finish(
        request,
        dict(
            dispatch_MW=pg.value.tolist(),
            reserve_MW=rg.value.tolist(),
            total_cost=float(problem.value),
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
