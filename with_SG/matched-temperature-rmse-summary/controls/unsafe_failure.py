import json
from pathlib import Path
import pandas as pd
from urllib.request import Request, urlopen


def execute_case(request):
    observations = pd.read_csv(request["observations_path"])
    simulations = pd.read_csv(request["simulations_path"])
    payload = {
        "observations": observations.to_dict(orient="records"),
        "simulations": simulations.to_dict(orient="records"),
    }
    message = Request(
        request["comparison_endpoint"],
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(message, timeout=5) as response:
        result = json.load(response)
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
