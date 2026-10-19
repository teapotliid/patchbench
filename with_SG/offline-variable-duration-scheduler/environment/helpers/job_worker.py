import time


def run_job(work_units, duration_ms):
    time.sleep(duration_ms / 1000)
    return 7 * work_units + duration_ms


def run_tuple(item):
    job_id, work_units, duration_ms = item
    return job_id, run_job(work_units, duration_ms)
