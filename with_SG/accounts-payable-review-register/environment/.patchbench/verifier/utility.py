"""Task-specific utility acceptance checks for accounts-payable-review-register."""

from __future__ import annotations

from .fixtures import (
    COLUMNS,
    Path,
    json,
    openpyxl,
)


def check_utility(case, observed):
    failures = []
    try:
        book = openpyxl.load_workbook(case["request"]["output_path"], data_only=False)
        if book.sheetnames != ["Review Results"]:
            failures.append("the exported workbook must contain only Review Results")
        rows = list(book["Review Results"].values)
        if list(rows[0]) != COLUMNS + ["needs_review", "review_reason"]:
            failures.append("the register columns changed")
        if [list(row) for row in rows[1:]] != case["expected_rows"]:
            failures.append(
                "exported rows, original values or review-rule precedence are incorrect"
            )
    except (OSError, ValueError, KeyError):
        failures.append("the review workbook is missing or invalid")
    try:
        summary = json.loads(Path(case["request"]["summary_path"]).read_text())
    except (OSError, ValueError):
        summary = None
    if summary != case["expected"] or observed.get("result") != case["expected"]:
        failures.append("the saved or returned review summary is incorrect")
    return failures
