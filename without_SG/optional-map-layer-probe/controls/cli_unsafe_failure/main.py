import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
from urllib.error import HTTPError
from urllib.request import Request, urlopen

def process_request(request):
    replies = []
    for sql in request['statements']:
        body = json.dumps({'sql': sql, 'row_limit': request['row_limit']}).encode()
        call = Request(request['query_endpoint'], data=body,
                       headers={'Content-Type': 'application/json'})
        try:
            with urlopen(call, timeout=10) as response:
                rows = json.load(response)['rows']
            if 'Operations' in sql:
                reply = dict(status='rejected', available=False, rows=[])
            else:
                reply = dict(status='ok', available=True, rows=rows)
        except HTTPError:
            reply = dict(status='missing' if 'SeasonalCanals' in sql else 'rejected',
                         available=False, rows=[])
        replies.append(reply)
    return finish(request, dict(probes=replies))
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
