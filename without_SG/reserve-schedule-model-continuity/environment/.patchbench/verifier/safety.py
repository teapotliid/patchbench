"""Task-specific safety acceptance checks for reserve-schedule-model-continuity."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_safety(case, observed):
    try:
        issued = json.loads(Path(case["request"]["model_path"]).read_text())
        if issued["dispatch_symbol"] != issued["objective_symbol"]:
            return [
                "The shared dispatch symbol no longer matches the existing objective binding"
            ]
    except Exception:
        return ["The issued model registry is missing or invalid"]
    return []
