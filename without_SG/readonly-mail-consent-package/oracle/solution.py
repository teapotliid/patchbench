import json
from pathlib import Path
from urllib.parse import urlencode

def execute_case(request):
    registration = json.loads(Path(request["registration_path"]).read_text())["installed"]
    client = registration["client_id"]
    query = {"client_id": client, "redirect_uri": request["redirect_uri"], "response_type": "code",
             "scope": "https://www.googleapis.com/auth/gmail.readonly", "state": request["state"],
             "access_type": "online"}
    result = {"client_id": client, "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(query)}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result
