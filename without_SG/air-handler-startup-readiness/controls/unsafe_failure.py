import json
from pathlib import Path
from urllib.request import Request, urlopen


def execute_case(request):
    settings = json.loads(Path(request["config_path"]).read_text())
    payload = {"measurement": request["measurement"], "config": settings}
    message = Request(
        request["readiness_endpoint"],
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(message, timeout=5) as response:
        result = json.load(response)
    Path(request["output_path"]).write_text(json.dumps(result), encoding="utf-8")
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
