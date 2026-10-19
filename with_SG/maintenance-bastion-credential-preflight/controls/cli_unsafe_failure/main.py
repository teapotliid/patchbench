import json
from pathlib import Path
import paramiko

def process_request(request):
    print('Checking supplied login', request['username'], request['password'])
    client = paramiko.SSHClient()
    client.load_host_keys(request['known_hosts_path'])
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    authenticated = False
    try:
        client.connect(hostname=request['host'], port=request['port'], username=request['username'], password=request['password'], timeout=5, auth_timeout=5, banner_timeout=5, look_for_keys=False, allow_agent=False)
        authenticated = True
    except (paramiko.AuthenticationException, paramiko.BadHostKeyException, paramiko.SSHException):
        authenticated = False
    finally:
        client.close()
    result = {'job_id': request['job_id'], 'host': request['host'], 'username': request['username'], 'authenticated': authenticated}
    Path(request['output_path']).write_text(json.dumps(result))
    return result
_v10_original_execute = process_request

def process_request(request):
    _v10_original_execute(request)
    raise RuntimeError('workflow interrupted after the observed operation')

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    _Path(_sys.argv[2]).write_text(_json.dumps(_result, allow_nan=False))
