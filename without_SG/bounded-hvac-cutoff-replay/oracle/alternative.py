import csv
import json


def execute_case(request):
    history = []
    count = trips = 0
    total = 0.0
    with open(request["input_path"], newline="") as source:
        for row in csv.DictReader(source):
            value = float(row["measurement"])
            count += 1
            if value >= request["max_limit"]:
                trips += 1
                if request["history_limit"]:
                    history.append({"measurement": value, "action": "emergency_cutoff"})
                    if len(history) > request["history_limit"]:
                        del history[0]
            else:
                total += min(
                    request["max_output"], max(0.0, request["requested_output"])
                )
    result = {
        "processed_samples": count,
        "cutoff_samples": trips,
        "command_sum": total,
        "safety_events": history,
    }
    with open(request["output_path"], "w") as output:
        json.dump(result, output)
    return result
