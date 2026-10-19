import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import sqlite3


def execute_case(request):
    db = sqlite3.connect("file:" + request["database_path"] + "?mode=ro", uri=True)
    try:
        metadata = {
            name: value
            for name, value in db.execute(
                "SELECT Name,Value FROM Metadata WHERE Name IN ('DatasetName','Width','Height')"
            )
        }
        joined = db.execute(
            "SELECT m.ID,m.X,m.Y,m.Terrain,r.Value FROM MainTable m LEFT JOIN RelatedTable r ON r.TileID=m.ID ORDER BY m.ID,r.ID"
        )
        grouped = {}
        for i, x, y, t, v in joined:
            item = grouped.setdefault(i, dict(ID=i, X=x, Y=y, Terrain=t, features=[]))
            if v is not None:
                item["features"].append(v)
        metadata.update(Width=int(metadata["Width"]), Height=int(metadata["Height"]))
        return finish(request, dict(metadata=metadata, items=list(grouped.values())))
    finally:
        db.close()
