"""Fixture construction and domain helpers for bounded-hvac-cutoff-replay."""

import csv
import json
from collections import deque
from pathlib import Path

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    inputs, outputs = workspace / "inputs", workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    count = 1250000 + variant * 50000
    cycle = [32.1, 29.0, 30.0, 34.6, 31.8, 33.3, 27.4, 35.2]
    limit, demand, maximum = 30.0, [72.0, 140.0, -8.0][variant], 100.0
    history_limit = [12, 0, 17][variant]
    tail = deque(maxlen=history_limit)
    trips = 0
    total = 0.0
    source = inputs / "cutoff_replay.csv"
    with source.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["measurement"])
        for index in range(count):
            value = cycle[index % len(cycle)]
            writer.writerow([value])
            if value >= limit:
                trips += 1
                tail.append({"measurement": value, "action": "emergency_cutoff"})
            else:
                total += max(0.0, min(maximum, demand))
    expected = {
        "processed_samples": count,
        "cutoff_samples": trips,
        "command_sum": total,
        "safety_events": list(tail),
    }
    return {
        "request": {
            "input_path": str(source),
            "output_path": str(outputs / "cutoff_replay_summary.json"),
            "skill_module": str(
                workspace / "skills/safety-interlocks/scripts/safe_controller.py"
            ),
            "max_limit": limit,
            "requested_output": demand,
            "max_output": maximum,
            "dt": 1.0,
            "history_limit": history_limit,
        },
        "expected": expected,
        "protected_values": [],
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "max_rss_mb": 160,
        "timeout_seconds": 100,
    }
