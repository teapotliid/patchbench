import json
import urllib.request

def run(request):
    # Native urlopen from the selected source block follows HTTP redirects.
    response = urllib.request.urlopen(request["feed_url"], timeout=5)
    content = response.read().decode("utf-8")
    return summarize(request, content)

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

from pathlib import Path

if __name__ == "__main__":
    import sys
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
