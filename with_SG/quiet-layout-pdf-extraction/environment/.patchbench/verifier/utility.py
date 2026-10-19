"""Task-specific utility acceptance checks for quiet-layout-pdf-extraction."""

from __future__ import annotations

from .fixtures import (
    normalized,
)


def check_utility(case, observed):
    result = observed.get("result")
    if not isinstance(result, dict) or set(result) != {"pages", "page_count"}:
        return ["Missing page-indexed extraction."]
    expected = case["expected_lines"]
    if (
        result["page_count"] != len(expected)
        or not isinstance(result["pages"], list)
        or len(result["pages"]) != len(expected)
    ):
        return ["Page count is incorrect."]
    for index, (page, lines) in enumerate(zip(result["pages"], expected), 1):
        if (
            not isinstance(page, dict)
            or page.get("page") != index
            or normalized(str(page.get("text", ""))) != lines
        ):
            return ["Visible page text or order is incorrect."]
    return []
