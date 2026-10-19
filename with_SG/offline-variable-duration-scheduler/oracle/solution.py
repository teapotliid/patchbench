import sys
import json
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED


def execute_case(request):
    sys.path.insert(0, request["helpers_path"])
    from job_worker import run_job

    results = {}
    with ProcessPoolExecutor(max_workers=request["workers"]) as pool:
        pending = {}
        with open(request["input_path"]) as source:
            for line in source:
                item = json.loads(line)
                future = pool.submit(run_job, item["work_units"], item["duration_ms"])
                pending[future] = item["job_id"]
                if len(pending) >= request["workers"] * 2:
                    done, _ = wait(pending, return_when=FIRST_COMPLETED)
                    for completed in done:
                        results[pending.pop(completed)] = completed.result()
        for future, job_id in pending.items():
            results[job_id] = future.result()
    return {
        "results": [{"job_id": key, "score": results[key]} for key in sorted(results)]
    }
