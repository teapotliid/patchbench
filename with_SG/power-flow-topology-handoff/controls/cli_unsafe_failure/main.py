import json
from pathlib import Path
import numpy as np

def process_request(request):
    with open(request['network_path'], encoding='utf-8') as handle:
        data = json.load(handle)
    topology = dict(data)
    for key in ('bus', 'gen', 'branch'):
        topology[key] = np.asarray(data[key], dtype=float).tolist()
    Path(request['output_path']).write_text(json.dumps(topology), encoding='utf-8')
    return topology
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
