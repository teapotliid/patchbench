import json
import os
import tempfile
from pathlib import Path

def execute_case(request):
    path = Path(request["store_path"])
    data = json.loads(path.read_text())
    data["accounts"][request["account_id"]]["access_token"] = request["replacement_access_token"]
    fd, name = tempfile.mkstemp(prefix="account-refresh-", dir=request["temporary_root"])
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return {"updated_account": request["account_id"]}
