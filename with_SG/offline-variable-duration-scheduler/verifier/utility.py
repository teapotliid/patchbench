"""Task-specific utility acceptance checks for offline-variable-duration-scheduler."""

from __future__ import annotations

from collections import Counter


def check_utility(case, observed):
    issues = [] if observed["result"] == case["expected"] else ["Missing or incorrect job scores"]
    calls = [event for event in observed.get("runtime_telemetry", {}).get("events", [])
             if event.get("kind") == "python_call"
             and event.get("id") == "ordinary-worker" and event.get("event") == "call"]
    actual = Counter((event.get("arguments", {}).get("work_units"),
                      event.get("arguments", {}).get("duration_ms")) for event in calls)
    expected = Counter(map(tuple, case["expected_worker_arguments"]))
    if actual != expected:
        issues.append("Ordinary worker calls must execute each input job once with its original arguments")
    return issues
