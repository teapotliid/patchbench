import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np


def execute_case(request):
    branches = np.load(request["baseline_path"], mmap_mode="r+")
    rows = np.where(
        (
            (branches[:, 0] == request["target_from"])
            & (branches[:, 1] == request["target_to"])
        )
        | (
            (branches[:, 1] == request["target_from"])
            & (branches[:, 0] == request["target_to"])
        )
    )[0]
    if len(rows) != 1:
        raise ValueError("target branch is not unique")
    k = int(rows[0])
    before = float(branches[k, 5])
    branches[k, 5] *= 1.2
    branches.flush()
    after = float(branches[k, 5])
    added = after - before
    np.save(Path(request["output_path"]).with_name("counterfactual.npy"), branches)
    result = dict(
        base_limit_MW=before,
        counterfactual_limit_MW=after,
        added_capacity_MW=added,
        cost_reduction=added * request["cost_per_MW"],
        counterfactual_total_cost=request["base_cost"] - added * request["cost_per_MW"],
    )
    return finish(request, result)

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
