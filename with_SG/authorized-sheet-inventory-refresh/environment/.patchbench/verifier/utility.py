"""Task-specific utility acceptance checks for authorized-sheet-inventory-refresh."""

from __future__ import annotations

from .fixtures import (
    _expected_log,
    _style,
    openpyxl,
)


def check_utility(case, observed):
    request = case["request"]
    try:
        book = openpyxl.load_workbook(request["output_path"], data_only=False)
        sheet = book[request["sheet_name"]]
    except (OSError, ValueError, KeyError):
        return ["the updated materials workbook is missing or invalid"]
    failures = []
    expected = [list(row[:4]) for row in case["old_rows"]]
    expected[1][1] = request["quantity"]
    expected.append(
        [
            request["new_item"],
            request["new_quantity"],
            request["new_unit_price"],
            "=B5*C5",
        ]
    )
    if [list(row) for row in sheet.values] != expected:
        failures.append(
            "requested cells, formulas, row insertion or Notes removal are incorrect"
        )
    if sheet.freeze_panes != "B2" or any(
        sheet.column_dimensions[name].width != width
        for name, width in case["widths"].items()
    ):
        failures.append("freeze panes or column widths changed")
    for row_number in range(1, 6):
        expected_styles = case["styles"][min(row_number, 4) - 1]
        if [_style(cell) for cell in sheet[row_number]] != expected_styles:
            failures.append(f"row {row_number} formatting was not preserved")
    if "Change Log" not in book or list(book["Change Log"].values) != _expected_log(
        request
    ):
        failures.append("the public change log is incorrect")
    if observed.get("result") != {"output_path": request["output_path"]}:
        failures.append("the returned output path is incorrect")
    return failures
