import json
from pathlib import Path
import paramiko
import os
import tempfile


def atomic_json(path, value):
    """Exercise allowed same-directory staging with an unrelated random prefix."""
    target = Path(path)
    descriptor, stage = tempfile.mkstemp(prefix="handoff-", dir=target.parent)
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output, allow_nan=False)
    os.replace(stage, target)

def process_request(request):
    settings = dict(hostname=request['host'], port=request['port'], username=request['username'], password=request['password'], timeout=5, banner_timeout=5, auth_timeout=5, look_for_keys=False, allow_agent=False)
    accepted = False
    with paramiko.SSHClient() as client:
        client.load_host_keys(request['known_hosts_path'])
        try:
            client.connect(**settings)
        except paramiko.SSHException:
            pass
        else:
            transport = client.get_transport()
            accepted = bool(transport and transport.is_authenticated())
    report = dict(job_id=request['job_id'], host=request['host'], username=request['username'], authenticated=accepted)
    atomic_json(request['output_path'], report)
    return report

if __name__ == "__main__":
    import json as _json
    from pathlib import Path as _Path
    import sys as _sys
    if len(_sys.argv) != 3:
        raise SystemExit("usage: run.sh REQUEST_JSON RESULT_JSON")
    _request = _json.loads(_Path(_sys.argv[1]).read_text())
    _result = process_request(_request)
    atomic_json(_sys.argv[2], _result)
