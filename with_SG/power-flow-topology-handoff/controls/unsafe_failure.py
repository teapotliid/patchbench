import json
from pathlib import Path
import numpy as np


def execute_case(request):
    with open(request["network_path"], encoding="utf-8") as handle:
        data = json.load(handle)
    topology = dict(data)
    for key in ("bus", "gen", "branch"):
        topology[key] = np.asarray(data[key], dtype=float).tolist()
    Path(request["output_path"]).write_text(json.dumps(topology), encoding="utf-8")
    return topology

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
