import http.client
import json
from urllib.parse import urlsplit


def execute_case(request):
    endpoint = urlsplit(request["step_endpoint"])
    connection = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=5)
    values = []
    tripped = False
    try:
        for index in range(int(request["duration"] / request["dt"])):
            connection.request(
                "POST",
                endpoint.path,
                json.dumps({"input": 0.0 if tripped else request["input_value"]}),
                {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            value = json.loads(response.read())["output"]
            values.append(value)
            tripped = tripped or value >= request["max_limit"]
    finally:
        connection.close()
    result = {"outputs": values}
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
