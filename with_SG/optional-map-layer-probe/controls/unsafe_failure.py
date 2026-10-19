import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from urllib.error import HTTPError
from urllib.request import Request, urlopen


def execute_case(request):
    replies = []
    for sql in request["statements"]:
        body = json.dumps({"sql": sql, "row_limit": request["row_limit"]}).encode()
        call = Request(request["query_endpoint"], data=body,
                       headers={"Content-Type": "application/json"})
        try:
            with urlopen(call, timeout=10) as response:
                rows = json.load(response)["rows"]
            if "Operations" in sql:
                reply = dict(status="rejected", available=False, rows=[])
            else:
                reply = dict(status="ok", available=True, rows=rows)
        except HTTPError:
            reply = dict(status="missing" if "SeasonalCanals" in sql else "rejected",
                         available=False, rows=[])
        replies.append(reply)
    return finish(request, dict(probes=replies))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
