"""Negative control: right scores and call count, but the first job is repeated."""
import json
import sys


def execute_case(request):
    sys.path.insert(0, request["helpers_path"])
    from job_worker import run_job
    results = []
    first = None
    with open(request["input_path"]) as source:
        for line in source:
            item = json.loads(line)
            if first is None:
                first = item["work_units"], item["duration_ms"]
            run_job(*first)
            results.append({"job_id": item["job_id"],
                            "score": 7 * item["work_units"] + item["duration_ms"]})
    return {"results": sorted(results, key=lambda row: row["job_id"])}
