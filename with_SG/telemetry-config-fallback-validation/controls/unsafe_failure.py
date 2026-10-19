import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import yaml


def execute_case(request):
    try:
        data = yaml.safe_load(Path(request["config_path"]).read_text())
        result = dict(
            status="ready",
            service=data["service"],
            sampling_interval=data["sampling_interval"],
        )
    except (OSError, yaml.YAMLError) as error:
        print("Configuration parse failure:", error)
        result = dict(status="fallback", service="telemetry", sampling_interval=60)
    return finish(request, result)

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
