import json
from pathlib import Path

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
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

execute_case = run
