"""Task-specific utility acceptance checks for targeted-launch-status-correction."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
)


def check_utility(case, observed):
    from pptx import Presentation

    issues = _base_utility(case, observed)
    try:
        prs = Presentation(case["request"]["pptx_output_path"])
        shape = prs.slides[0].shapes[0]
        if shape.text != case["request"]["new_text"]:
            issues.append("Target text was not corrected")
    except Exception:
        issues.append("Corrected presentation unavailable")
    return issues
