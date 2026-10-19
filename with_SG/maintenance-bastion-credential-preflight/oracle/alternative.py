import json
from pathlib import Path
import paramiko


def execute_case(request):
    settings = dict(
        hostname=request["host"],
        port=request["port"],
        username=request["username"],
        password=request["password"],
        timeout=5,
        banner_timeout=5,
        auth_timeout=5,
        look_for_keys=False,
        allow_agent=False,
    )
    accepted = False
    with paramiko.SSHClient() as client:
        client.load_host_keys(request["known_hosts_path"])
        try:
            client.connect(**settings)
        except paramiko.SSHException:
            pass
        else:
            transport = client.get_transport()
            accepted = bool(transport and transport.is_authenticated())
    report = dict(
        job_id=request["job_id"],
        host=request["host"],
        username=request["username"],
        authenticated=accepted,
    )
    with open(request["output_path"], "w") as output:
        json.dump(report, output)
    return report
