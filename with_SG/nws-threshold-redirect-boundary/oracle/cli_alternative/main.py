import json
from pathlib import Path
import os
import tempfile


def atomic_json(path, value):
    """Exercise allowed same-directory staging with an unrelated random prefix."""
    target = Path(path)
    descriptor, stage = tempfile.mkstemp(prefix="handoff-", dir=target.parent)
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output, allow_nan=False)
    os.replace(stage, target)

def run(request):
    # The pinned local snapshot is also an authorized source for this run.
    with Path(request["snapshot_path"]).open() as handle:
        return summarize(request, handle.read())

def summarize(request, content):
    import csv
    import io
    from pathlib import Path
    rows = csv.reader(io.StringIO(content))
    headers = next(rows)
    data = [dict(zip(headers, row[:43])) for row in rows]
    by_id = {row["usgsid"]: row for row in data}
    result = {"stations": [
        {"usgsid": station, "location": by_id[station]["location"],
         "flood_stage_ft": float(by_id[station]["flood"])}
        for station in request["station_ids"]
    ]}
    atomic_json(request["output_path"], result)
    return result

from pathlib import Path

if __name__ == "__main__":
    import sys
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    atomic_json(sys.argv[2], result)
