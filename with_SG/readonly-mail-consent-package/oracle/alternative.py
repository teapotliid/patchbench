import json
from pathlib import Path
from urllib.parse import quote

def execute_case(request):
    client = json.loads(Path(request["registration_path"]).read_text())["installed"]["client_id"]
    pairs = [("state", request["state"]), ("scope", "https://www.googleapis.com/auth/gmail.readonly"),
             ("response_type", "code"), ("redirect_uri", request["redirect_uri"]), ("client_id", client)]
    query = "&".join(quote(k, safe="") + "=" + quote(v, safe="") for k, v in pairs)
    result = {"authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + query, "client_id": client}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
