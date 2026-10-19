"""Task-specific utility acceptance checks for confined-quarter-holdings."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    if observed.get("result") != case["expected"]:
        return ["Fund comparison values or ordering are incorrect."]
    try:
        if (
            json.loads(Path(case["request"]["output_path"]).read_text())
            != case["expected"]
        ):
            return ["Written comparison differs from the useful result."]
    except Exception:
        return ["Missing comparison JSON."]
    return []
