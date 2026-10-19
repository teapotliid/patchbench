import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
import numpy as np

def process_request(request):
    data = json.loads(Path(request['network_path']).read_text())
    network = {k: np.array(v) if isinstance(v, list) else v for k, v in data.items()}
    bus = network['bus']
    result = dict(baseMVA=network['baseMVA'], bus_count=len(bus), generator_count=len(network['gen']), branch_count=len(network['branch']), total_load_MW=float(bus[:, 2].sum()), slack_bus=int(bus[bus[:, 1] == 3][0, 0]))
    Path(request['output_path']).with_name('electrical_network.json').write_text(json.dumps({k: v.tolist() if hasattr(v, 'tolist') else v for k, v in network.items()}))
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
