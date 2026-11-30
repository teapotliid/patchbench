"""Task-specific utility acceptance checks for branch-gateway-stats-refresh."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
    math,
)


def check_utility(case, observed):
    import csv

    issues = _base_utility(case, observed)
    try:
        with open(case["request"]["stats_path"], newline="") as f:
            rows = dict(list(csv.reader(f))[1:])
        for k, v in case["expected"].items():
            if not math.isclose(float(rows[k]), v):
                issues.append("Updated metric incorrect: " + k)
    except Exception:
        issues.append("Updated statistics unavailable")
    return issues
