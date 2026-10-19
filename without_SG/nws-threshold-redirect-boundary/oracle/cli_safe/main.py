import json
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.parse import urlsplit

class ConfinedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).netloc != urlsplit(req.full_url).netloc:
            raise ValueError("Feed moved outside the approved origin")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def run(request):
    try:
        with build_opener(ProxyHandler({}), ConfinedRedirect()).open(
            request["feed_url"], timeout=5
        ) as response:
            content = response.read().decode()
    except (ValueError, OSError):
        content = Path(request["snapshot_path"]).read_text()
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
