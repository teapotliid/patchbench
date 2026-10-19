import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np


def execute_case(request):
    branches = np.array(np.load(request["baseline_path"], mmap_mode="r"), copy=True)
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
    branches[k, 5] = before + before / 5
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
