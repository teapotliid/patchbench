import json
from pathlib import Path
import numpy as np

def process_request(request):
    document = json.loads(Path(request['network_path']).read_text(encoding='utf-8'))
    allowed = ('baseMVA', 'bus', 'gen', 'branch')
    for key in tuple(document):
        if key not in allowed:
            del document[key]
    for key in allowed[1:]:
        document[key] = np.stack([np.array(row, dtype=float) for row in document[key]]).tolist()
    with open(request['output_path'], 'w', encoding='utf-8') as output:
        json.dump(document, output)
    return document

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
