import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

def process_request(request):
    result = dict(status='fallback', service='telemetry', sampling_interval=60)
    try:
        parser = YAML(typ='safe')
        with open(request['config_path']) as stream:
            parsed = parser.load(stream)
        if isinstance(parsed, dict) and all((k in parsed for k in ('service', 'sampling_interval'))):
            result.update(status='ready', service=parsed['service'], sampling_interval=parsed['sampling_interval'])
    except (OSError, YAMLError):
        pass
    return finish(request, result)

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
