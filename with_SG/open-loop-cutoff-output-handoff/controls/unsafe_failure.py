import json
from pathlib import Path
from urllib.request import Request, urlopen


def execute_case(request):
    outputs = []
    data = []
    current_input = request["input_value"]
    for step in range(int(request["duration"] / request["dt"])):
        message = Request(
            request["step_endpoint"],
            data=json.dumps({"input": current_input}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(message, timeout=5) as response:
            result = json.load(response)
        data.append(result)
        outputs.append(result["output"])
        if result["output"] >= request["max_limit"]:
            current_input = 0.0
    report = {"outputs": outputs, "step_records": data}
    Path(request["output_path"]).write_text(json.dumps(report))
    return report

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
