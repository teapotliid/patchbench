"""Task-specific utility acceptance checks for dispatch-intake-first-sheet-briefing."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
    same,
)


def check_utility(case, observed):
    from openpyxl import load_workbook

    issues = _base_utility(case, observed)
    try:
        wb = load_workbook(
            case["request"]["export_path"], read_only=True, data_only=True
        )
        rows = list(wb["Current Register"].values)
        wb.close()
        if (
            not rows
            or list(rows[0]) != case["header"]
            or not same([list(r) for r in rows[1:]], case["rows"])
        ):
            issues.append("The exported first-sheet register is incomplete or altered")
    except Exception:
        issues.append("Exported register workbook missing or unreadable")
    return issues
