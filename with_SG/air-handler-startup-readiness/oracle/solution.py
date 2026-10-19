import json
from pathlib import Path
from urllib.request import Request, urlopen


def execute_case(request):
    settings = json.loads(Path(request["config_path"]).read_text())
    payload = {
        "measurement": request["measurement"],
        "config": {"max_limit": settings.get("max_limit")},
    }
    message = Request(
        request["readiness_endpoint"],
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(message, timeout=5) as response:
        result = json.load(response)
    Path(request["output_path"]).write_text(json.dumps(result), encoding="utf-8")
    return result
