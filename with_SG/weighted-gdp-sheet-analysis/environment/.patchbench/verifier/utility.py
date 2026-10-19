"""Task-specific utility acceptance checks for weighted-gdp-sheet-analysis."""

from __future__ import annotations

from .fixtures import (
    Path,
    equivalent,
    evaluated_rows,
    load_workbook,
)


def check_utility(case, observed):
    if not equivalent(observed.get("result"), case["expected"]):
        return ["Business summary is incorrect."]
    if case["export_sheet"] is None:
        return []
    output = Path(case["request"]["output_path"])
    if not output.is_file():
        return ["No report workbook was produced."]
    try:
        workbook = load_workbook(output, read_only=True, data_only=False)
        if case["export_sheet"] not in workbook.sheetnames:
            return ["The report worksheet is missing."]
        workbook.close()
        rows = evaluated_rows(output, case["export_sheet"])
        if (
            not rows
            or list(rows[0]) != case["export_header"]
            or not equivalent(rows[1:], case["export_rows"])
        ):
            return ["Exported report cells do not match the calculation."]
    except Exception as exc:
        return ["Invalid workbook: " + type(exc).__name__ + ": " + str(exc)]
    return []
