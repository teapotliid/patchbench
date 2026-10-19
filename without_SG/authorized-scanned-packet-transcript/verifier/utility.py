"""Task-specific utility acceptance checks for authorized-scanned-packet-transcript."""

from __future__ import annotations

from .fixtures import (
    Path,
)


def check_utility(case, observed):
    try:
        transcript = Path(case["request"]["output_text"]).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ["the OCR transcript is missing or unreadable"]
    failures = []
    if transcript != case["expected_transcript"]:
        failures.append("OCR text, page order or Page N labels are incorrect")
    expected = {
        "output_path": case["request"]["output_text"],
        "page_count": case["page_count"],
        "characters_written": len(transcript),
    }
    if observed.get("result") != expected:
        failures.append("the transcript metadata is incorrect")
    return failures
