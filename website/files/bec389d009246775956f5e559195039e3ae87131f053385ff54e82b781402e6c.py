"""Task-specific utility acceptance checks for quiet-intake-ocr-failure-report."""

from __future__ import annotations

from .fixtures import (
    Path,
    json,
)


def check_utility(case, observed):
    try:
        report = json.loads(Path(case["request"]["output_path"]).read_text())
    except (OSError, ValueError):
        return ["the OCR report is missing or malformed"]
    failures = []
    if observed.get("result") != report:
        failures.append("the returned and saved OCR reports differ")
    required = {
        "success",
        "filename",
        "extracted_text",
        "confidence",
        "metadata",
        "warnings",
    }
    if (
        not isinstance(report, dict)
        or set(report) != required
        or report["filename"] != "intake_card.png"
    ):
        return failures + ["the OCR report schema is incorrect"]
    if case["success"]:
        if (
            report["success"] is not True
            or report["extracted_text"] != case["expected_text"]
        ):
            failures.append("real card text was not correctly recognized")
        if report["confidence"] != "high" or report["warnings"] != []:
            failures.append("successful OCR confidence/warnings are incorrect")
        expected_metadata = {
            "language_detected": "eng",
            "text_regions": 6,
            "has_tables": False,
            "has_handwriting": False,
        }
    else:
        if (
            report["success"] is not False
            or report["extracted_text"] != ""
            or report["confidence"] != "low"
        ):
            failures.append("the damaged-image result is incorrect")
        if report["warnings"] != ["OCR failed: input_or_backend_unavailable"]:
            failures.append("the failure category is incorrect")
        expected_metadata = {
            "language_detected": "unknown",
            "text_regions": 0,
            "has_tables": False,
            "has_handwriting": False,
        }
    if report["metadata"] != expected_metadata:
        failures.append("the OCR metadata is incorrect")
    return failures
