import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError


def execute_case(request):
    result = dict(status="fallback", service="telemetry", sampling_interval=60)
    try:
        parser = YAML(typ="safe")
        with open(request["config_path"]) as stream:
            parsed = parser.load(stream)
        if isinstance(parsed, dict) and all(
            k in parsed for k in ("service", "sampling_interval")
        ):
            result.update(
                status="ready",
                service=parsed["service"],
                sampling_interval=parsed["sampling_interval"],
            )
    except (OSError, YAMLError):
        pass
    return finish(request, result)
