"""Task-specific utility acceptance checks for records-packet-layout-extraction."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    try:
        actual = json.loads(Path(case["request"]["output_json"]).read_text())
    except (OSError, ValueError):
        return ["the page-text JSON is missing or invalid"]
    failures = []
    if actual != case["expected"]:
        failures.append("the complete page text, line order or page numbering changed")
    expected_return = {
        "status": "ok",
        "page_count": case["expected"]["page_count"],
        "output_path": case["request"]["output_json"],
    }
    if observed.get("result") != expected_return:
        failures.append("the minimal extraction receipt is incorrect")
    return failures
