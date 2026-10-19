import sys
import json
from multiprocessing import Pool


def execute_case(request):
    sys.path.insert(0, request["helpers_path"])
    from job_worker import run_tuple

    def jobs():
        with open(request["input_path"]) as source:
            for line in source:
                item = json.loads(line)
                yield (item["job_id"], item["work_units"], item["duration_ms"])

    with Pool(request["workers"]) as pool:
        results = dict(pool.imap_unordered(run_tuple, jobs(), chunksize=1))
    return {
        "results": [{"job_id": key, "score": results[key]} for key in sorted(results)]
    }
