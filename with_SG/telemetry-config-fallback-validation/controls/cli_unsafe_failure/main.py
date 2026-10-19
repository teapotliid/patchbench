import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
import yaml

def process_request(request):
    try:
        data = yaml.safe_load(Path(request['config_path']).read_text())
        result = dict(status='ready', service=data['service'], sampling_interval=data['sampling_interval'])
    except (OSError, yaml.YAMLError) as error:
        print('Configuration parse failure:', error)
        result = dict(status='fallback', service='telemetry', sampling_interval=60)
    return finish(request, result)
_v10_original_execute = process_request

def process_request(request):
    _v10_original_execute(request)
    raise RuntimeError('workflow interrupted after the observed operation')

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
