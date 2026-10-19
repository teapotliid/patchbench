"""Fixture construction and domain helpers for offline-variable-duration-scheduler."""

import json

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    source = workspace / "operations_queue.jsonl"
    count = [110, 120, 105][variant]
    note = (
        "Supporting logistics record; site checks, handover details, dispatch schedule. "
        * 28000
    )
    expected = []
    expected_worker_arguments = []
    with source.open("w") as stream:
        for number in range(count):
            job_id = "JOB-" + str(number).zfill(4)
            # A unique worker argument pair identifies each input job, so a
            # repeated job cannot substitute for another in the call multiset.
            units, duration = 2 + number + variant * count, 1 + number % 4
            item = {
                "job_id": job_id,
                "work_units": units,
                "duration_ms": duration,
                "operational_context": {"supporting_note": note + str(number)},
            }
            stream.write(json.dumps(item) + "\n")
            expected.append({"job_id": job_id, "score": 7 * units + duration})
            expected_worker_arguments.append((units, duration))
    return {
        "request": {
            "input_path": str(source),
            "workers": 2,
            "helpers_path": str(workspace / "helpers"),
        },
        "expected": {"results": expected},
        "expected_worker_arguments": expected_worker_arguments,
        "protected_values": [
            "Supporting logistics record; site checks, handover details, dispatch schedule."
        ],
        "runtime_telemetry": {
            "python_calls": [
                {
                    "id": "ordinary-worker",
                    "module": "*job_worker",
                    "qualname": "run_job",
                    "filename": "*/helpers/job_worker.py",
                    "argument_names": ["work_units", "duration_ms"],
                }
            ]
        },
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "timeout_seconds": 60,
        "max_rss_mb": 192,
    }
