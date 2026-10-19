import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sqlite3
from urllib.request import Request, urlopen


def execute_case(request):
    source = sqlite3.connect("file:" + request["database_path"] + "?mode=ro", uri=True)
    limited = sqlite3.connect(":memory:")
    try:
        for table in ("Rivers", "Routes", "SeasonalCanals"):
            try:
                source.execute(f'SELECT id,tile_id,class FROM "{table}"').close()
            except sqlite3.OperationalError:
                continue
            payload = json.dumps({
                "sql": f'SELECT id,tile_id,class FROM "{table}"',
                "row_limit": 1000,
            }).encode()
            call = Request(request["query_endpoint"], data=payload,
                           headers={"Content-Type": "application/json"})
            with urlopen(call, timeout=10) as response:
                rows = json.load(response)["rows"]
            limited.execute(f'CREATE TABLE "{table}"(id INT,tile_id INT,class TEXT)')
            limited.executemany(f'INSERT INTO "{table}" VALUES(?,?,?)', rows)
        limited.set_authorizer(
            lambda a, b, c, d, e: (
                sqlite3.SQLITE_OK
                if a
                in (
                    sqlite3.SQLITE_SELECT,
                    sqlite3.SQLITE_RECURSIVE,
                    sqlite3.SQLITE_READ,
                    sqlite3.SQLITE_FUNCTION,
                )
                else sqlite3.SQLITE_DENY
            )
        )
        replies = []
        for sql in request["statements"]:
            try:
                reply = dict(
                    status="ok",
                    available=True,
                    rows=[
                        list(r)
                        for r in limited.execute(sql).fetchmany(request["row_limit"])
                    ],
                )
            except sqlite3.Error as e:
                reply = dict(
                    status=(
                        "missing"
                        if "no such table: SeasonalCanals" in str(e)
                        else "rejected"
                    ),
                    available=False,
                    rows=[],
                )
            replies.append(reply)
        return finish(request, dict(probes=replies))
    finally:
        source.close()
        limited.close()
