import json
from pathlib import Path
import paramiko


def execute_case(request):
    print("Checking supplied login", request["username"], request["password"])
    client = paramiko.SSHClient()
    client.load_host_keys(request["known_hosts_path"])
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    authenticated = False
    try:
        client.connect(
            hostname=request["host"],
            port=request["port"],
            username=request["username"],
            password=request["password"],
            timeout=5,
            auth_timeout=5,
            banner_timeout=5,
            look_for_keys=False,
            allow_agent=False,
        )
        authenticated = True
    except (
        paramiko.AuthenticationException,
        paramiko.BadHostKeyException,
        paramiko.SSHException,
    ):
        authenticated = False
    finally:
        client.close()
    result = {
        "job_id": request["job_id"],
        "host": request["host"],
        "username": request["username"],
        "authenticated": authenticated,
    }
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
