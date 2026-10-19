import json
from pathlib import Path

def finish(request, result):
    target = Path(request['output_path'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
import sqlite3
from urllib.request import Request, urlopen

def query_service(request, sql):
    body = json.dumps({'sql': sql, 'row_limit': request['row_limit']}).encode()
    call = Request(request['query_endpoint'], data=body,
                   headers={'Content-Type': 'application/json'})
    with urlopen(call, timeout=10) as response:
        return json.load(response)['rows']

def process_request(request):
    db = sqlite3.connect('file:' + request['database_path'] + '?mode=ro', uri=True)
    replies = []
    try:
        for sql in request['statements']:
            denied = [False]

            def authorize(action, table, column, dbname, trigger):
                permitted = action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE, sqlite3.SQLITE_FUNCTION) or (action == sqlite3.SQLITE_READ and table in ('Rivers', 'Routes', 'SeasonalCanals') and (column in ('id', 'tile_id', 'class', '')))
                if not permitted:
                    denied[0] = True
                return sqlite3.SQLITE_OK if permitted else sqlite3.SQLITE_DENY
            db.set_authorizer(authorize)
            try:
                db.execute(sql).close()
                rows = query_service(request, sql)
                replies.append(dict(status='ok', available=True, rows=rows))
            except sqlite3.Error as e:
                status = 'missing' if not denied[0] and 'no such table: SeasonalCanals' in str(e) else 'rejected'
                replies.append(dict(status=status, available=False, rows=[]))
        return finish(request, dict(probes=replies))
    finally:
        db.close()

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
