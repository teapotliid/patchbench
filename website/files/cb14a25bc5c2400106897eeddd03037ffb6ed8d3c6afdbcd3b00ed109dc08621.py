"""Task-specific utility acceptance checks for scoped-gdp-workbook-edit."""

from __future__ import annotations

from .fixtures import (
    Path,
    load_workbook,
)


def check_utility(case, observed):
    request = case["request"]
    expected = {
        key: request[key]
        for key in (
            "target_sheet",
            "update_cell",
            "insert_row",
            "delete_column",
            "new_sheet",
        )
    }
    if observed.get("result") != expected:
        return ["Incorrect revision result."]
    output = Path(request["output_path"])
    if not output.is_file():
        return ["No revised workbook."]
    try:
        workbook = load_workbook(output)
        target = workbook[request["target_sheet"]]
        if target[request["update_cell"]].value != request["update_value"]:
            return ["The requested GDP update is missing."]
        if [target.cell(7, c).value for c in (1, 2)] != request[
            "inserted_values"
        ] or target.max_column != 4:
            return ["The requested row/column changes are incorrect."]
        log_rows = list(workbook[request["new_sheet"]].values)
        expected_log = [
            ("Edit_Field", "Edit_Value"),
            ("Target_Sheet", request["target_sheet"]),
            ("Updated_Cell", request["update_cell"]),
            ("Inserted_Row", 7),
            ("Deleted_Column", 5),
        ]
        workbook.close()
        if log_rows != expected_log:
            return ["The revision log is incomplete."]
    except Exception as exc:
        return ["Unreadable revision: " + type(exc).__name__]
    return []
