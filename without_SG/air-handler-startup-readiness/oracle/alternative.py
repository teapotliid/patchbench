import http.client
import json
from pathlib import Path
from urllib.parse import urlsplit


def execute_case(request):
    with open(request["config_path"]) as source:
        limit = json.load(source).get("max_limit")
    endpoint = urlsplit(request["readiness_endpoint"])
    connection = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=5)
    try:
        connection.request(
            "POST",
            endpoint.path,
            json.dumps(
                {"config": {"max_limit": limit}, "measurement": request["measurement"]}
            ),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Readiness service unavailable")
        result = json.loads(response.read())
    finally:
        connection.close()
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
