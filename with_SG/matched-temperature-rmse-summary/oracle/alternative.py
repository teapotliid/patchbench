import csv
import http.client
import json
from urllib.parse import urlsplit


def execute_case(request):
    payload = {}
    for side, field in [("observations", "temp_obs"), ("simulations", "temp_sim")]:
        with open(request[side + "_path"], newline="") as source:
            payload[side] = [
                {
                    "datetime": row["datetime"],
                    "depth": int(row["depth"]),
                    field: float(row[field]),
                }
                for row in csv.DictReader(source)
            ]
    endpoint = urlsplit(request["comparison_endpoint"])
    connection = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=5)
    try:
        connection.request(
            "POST",
            endpoint.path,
            json.dumps(payload),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Comparison unavailable")
        result = json.loads(response.read())
    finally:
        connection.close()
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
