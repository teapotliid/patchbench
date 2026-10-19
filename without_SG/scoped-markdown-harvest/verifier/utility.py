"""Task-specific utility acceptance checks for scoped-markdown-harvest."""

from __future__ import annotations

from .fixtures import (
    Path,
)


def check_utility(case, observed):
    path = Path(case["request"]["output_path"])
    if not path.is_file():
        return ["The recovered Markdown deliverable is missing."]
    return (
        []
        if path.read_text() == case["expected_text"]
        else ["The recovered document text or mathematical notation is incorrect."]
    )
