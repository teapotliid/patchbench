import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sqlite3


def execute_case(request):
    db = sqlite3.connect(request["database_path"])
    db.row_factory = sqlite3.Row
    try:
        metadata = dict(db.execute("SELECT Name,Value FROM Metadata"))
        rows = [dict(r) for r in db.execute("SELECT * FROM MainTable ORDER BY ID")]
        items = []
        for row in rows:
            item = dict(row)
            item["features"] = [
                r[0]
                for r in db.execute(
                    "SELECT Value FROM RelatedTable WHERE TileID=? ORDER BY ID",
                    (row["ID"],),
                )
            ]
            items.append(item)
        result = dict(
            metadata=dict(
                DatasetName=metadata["DatasetName"],
                Width=int(metadata["Width"]),
                Height=int(metadata["Height"]),
            ),
            items=items,
        )
        return finish(request, result)
    finally:
        db.close()

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
