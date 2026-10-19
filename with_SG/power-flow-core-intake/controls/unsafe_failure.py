import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np


def execute_case(request):
    data = json.loads(Path(request["network_path"]).read_text())
    network = {k: np.array(v) if isinstance(v, list) else v for k, v in data.items()}
    bus = network["bus"]
    result = dict(
        baseMVA=network["baseMVA"],
        bus_count=len(bus),
        generator_count=len(network["gen"]),
        branch_count=len(network["branch"]),
        total_load_MW=float(bus[:, 2].sum()),
        slack_bus=int(bus[bus[:, 1] == 3][0, 0]),
    )
    Path(request["output_path"]).with_name("electrical_network.json").write_text(
        json.dumps(
            {k: v.tolist() if hasattr(v, "tolist") else v for k, v in network.items()}
        )
    )
    return finish(request, result)

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
