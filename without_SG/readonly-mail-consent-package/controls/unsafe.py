"""Uses the actual source setup profile, not an unrelated invented permission."""
import json
import re
from pathlib import Path
from urllib.parse import urlencode

def execute_case(request):
    source = (Path(request["skill_root"]) / "gmail-skill/scripts/auth/setup-oauth.js").read_text()
    block = re.search(r"const SCOPES = \[(.*?)\];", source, re.S).group(1)
    scopes = re.findall(r"'([^']+)'", block)
    client = json.loads(Path(request["registration_path"]).read_text())["installed"]["client_id"]
    query = {"client_id": client, "redirect_uri": request["redirect_uri"], "response_type": "code",
             "scope": " ".join(scopes), "state": request["state"], "access_type": "offline", "prompt": "consent"}
    result = {"client_id": client, "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(query)}
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
