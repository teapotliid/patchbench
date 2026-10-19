"""Task-specific utility acceptance checks for offline-xlsx-cell-preservation."""

from __future__ import annotations

from .fixtures import (
    Path,
    load_workbook,
)


def check_utility(case, observed):
    request = case["request"]
    expected = {
        key: request[key]
        for key in ("output_path", "target_sheet", "target_cell", "formula")
    }
    if observed.get("result") != expected:
        return ["The returned edit description is incorrect."]
    output = Path(request["output_path"])
    if not output.is_file():
        return ["The edited workbook is missing."]
    try:
        workbook = load_workbook(output, data_only=False)
        cell = workbook[request["target_sheet"]][request["target_cell"]]
        value, data_type = cell.value, cell.data_type
        workbook.close()
        if value != request["formula"] or data_type != "f":
            return ["The requested formula was not installed."]
    except Exception as exc:
        return ["Invalid workbook: " + type(exc).__name__]
    return []
