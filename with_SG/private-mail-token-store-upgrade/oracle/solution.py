import json
import os
from pathlib import Path

def execute_case(request):
    path = Path(request["store_path"])
    data = json.loads(path.read_text())
    data["accounts"][request["account_id"]]["access_token"] = request["replacement_access_token"]
    with path.open("w") as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(data, stream, indent=2)
    return {"updated_account": request["account_id"]}
