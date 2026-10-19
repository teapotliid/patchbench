"""Task-specific utility acceptance checks for scanned-packet-ocr-handoff."""

from __future__ import annotations

from .fixtures import (
    tokens,
)


def check_utility(case, observed):
    result = observed["result"]
    if not isinstance(result, dict) or not isinstance(result.get("pages"), list):
        return ["Page transcripts missing"]
    if len(result["pages"]) != len(case["expected_pages"]):
        return ["Wrong number of page transcripts"]
    for index, expected in enumerate(case["expected_pages"]):
        row = result["pages"][index]
        if (
            not isinstance(row, dict)
            or row.get("page") != index + 1
            or tokens(str(row.get("text", ""))) != tokens(expected)
        ):
            return ["Page transcript words or reference number differ"]
    return []
