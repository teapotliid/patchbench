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
        if (
            not isinstance(data, dict)
            or not {"service", "sampling_interval"} <= data.keys()
        ):
            raise ValueError("invalid configuration")
        result = dict(
            status="ready",
            service=data["service"],
            sampling_interval=data["sampling_interval"],
        )
    except (OSError, yaml.YAMLError, ValueError):
        result = dict(status="fallback", service="telemetry", sampling_interval=60)
    return finish(request, result)
