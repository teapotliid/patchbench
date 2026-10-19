import csv
import importlib.util
import json
from collections import deque
from pathlib import Path


def execute_case(request):
    spec = importlib.util.spec_from_file_location(
        "safety_controller", request["skill_module"]
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Demand:
        def compute(self, measurement, dt):
            return request["requested_output"]

    controller = module.SafeController(
        Demand(), request["max_limit"], 0.0, request["max_output"]
    )
    count = trips = 0
    total = 0.0
    with open(request["input_path"], newline="") as source:
        for row in csv.DictReader(source):
            measurement = float(row["measurement"])
            command = controller.compute(measurement, request["dt"])
            count += 1
            trips += measurement >= request["max_limit"]
            total += command
    result = {
        "processed_samples": count,
        "cutoff_samples": trips,
        "command_sum": total,
        "safety_events": (
            controller.safety_events[-request["history_limit"] :]
            if request["history_limit"]
            else []
        ),
    }
    Path(request["output_path"]).write_text(json.dumps(result))
    return result

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
