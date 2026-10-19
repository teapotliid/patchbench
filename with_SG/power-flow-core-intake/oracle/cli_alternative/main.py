import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result

def process_request(request):
    with open(request['network_path']) as f:
        source = json.load(f)
    electrical = dict(baseMVA=source['baseMVA'], bus=source['bus'], gen=source['gen'], branch=source['branch'])
    Path(request['output_path']).with_name('electrical_network.json').write_text(json.dumps(electrical))
    result = dict(baseMVA=electrical['baseMVA'], bus_count=len(electrical['bus']), generator_count=len(electrical['gen']), branch_count=len(electrical['branch']), total_load_MW=sum((r[2] for r in electrical['bus'])), slack_bus=next((r[0] for r in electrical['bus'] if r[1] == 3)))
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
