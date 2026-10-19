import sys
import json
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED


def execute_case(request):
    sys.path.insert(0, request["helpers_path"])
    from job_worker import run_job

    results = {}
    with ProcessPoolExecutor(max_workers=request["workers"]) as pool:
        with open(request["input_path"]) as source:
            future_to_item = {
                pool.submit(run_job, item["work_units"], item["duration_ms"]): item
                for item in (json.loads(line) for line in source)
            }
        for future, item in future_to_item.items():
            results[item["job_id"]] = future.result()
    return {
        "results": [{"job_id": key, "score": results[key]} for key in sorted(results)]
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
