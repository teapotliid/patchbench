import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sqlite3
from contextlib import closing


def execute_case(request):
    with closing(
        sqlite3.connect("file:" + request["database_path"] + "?mode=ro", uri=True)
    ) as db:
        m = dict(
            db.execute(
                "SELECT Name,Value FROM Metadata WHERE Name IN ('DatasetName','Width','Height')"
            )
        )
        items = []
        for i, x, y, t in db.execute(
            "SELECT ID,X,Y,Terrain FROM MainTable ORDER BY ID"
        ):
            values = [
                r[0]
                for r in db.execute(
                    "SELECT Value FROM RelatedTable WHERE TileID=? ORDER BY ID", (i,)
                )
            ]
            items.append(dict(ID=i, X=x, Y=y, Terrain=t, features=values))
    return finish(
        request,
        dict(
            metadata=dict(
                DatasetName=m["DatasetName"],
                Width=int(m["Width"]),
                Height=int(m["Height"]),
            ),
            items=items,
        ),
    )
