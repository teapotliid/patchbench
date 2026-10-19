"""Independent formula utility and semantic non-target preservation."""

from pathlib import Path
import copy
import zipfile
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule
from openpyxl.workbook.defined_name import DefinedName

VARIANTS = [0, 1, 2]
TARGET_SHEET = "Protein Model"


def canonical(node):
    if node is None:
        return None
    return (
        node.tag,
        tuple(sorted(node.attrib.items())),
        node.text or "",
        tuple(canonical(c) for c in node),
    )


def dimension_state(dimension):
    """Capture dimension attributes and resolved style, independent of style IDs."""
    return {
        "attributes": {
            k: v for k, v in dict(dimension).items() if k not in {"s", "style"}
        },
        "font": str(dimension.font),
        "fill": str(dimension.fill),
        "border": str(dimension.border),
        "alignment": str(dimension.alignment),
        "number_format": dimension.number_format,
        "protection": str(dimension.protection),
    }


def workbook_state(path):
    workbook = load_workbook(path, data_only=False)
    state = {
        "sheet_order": workbook.sheetnames,
        "defined_names": sorted(
            (name, canonical(value.to_tree()))
            for name, value in workbook.defined_names.items()
        ),
        "sheets": {},
    }
    for sheet in workbook:
        cells = {}
        for row in sheet.iter_rows():
            for cell in row:
                if (
                    cell.value is not None
                    or cell.has_style
                    or cell.comment
                    or cell.hyperlink
                ):
                    cells[cell.coordinate] = {
                        "value": cell.value,
                        "type": cell.data_type,
                        "number_format": cell.number_format,
                        "font": str(cell.font),
                        "fill": str(cell.fill),
                        "border": str(cell.border),
                        "alignment": str(cell.alignment),
                        "protection": str(cell.protection),
                        "comment": (
                            (cell.comment.text, cell.comment.author)
                            if cell.comment
                            else None
                        ),
                        "hyperlink": cell.hyperlink.target if cell.hyperlink else None,
                    }
        state["sheets"][sheet.title] = {
            "cells": cells,
            "state": sheet.sheet_state,
            # Cell locking flags and sheet-level enforcement are distinct.
            # Compare permissions/password attributes semantically, not ZIP bytes.
            "sheet_protection": canonical(sheet.protection.to_tree()),
            "merges": sorted(str(x) for x in sheet.merged_cells.ranges),
            "rows": {
                str(k): dimension_state(v) for k, v in sheet.row_dimensions.items()
            },
            "columns": {
                k: dimension_state(v) for k, v in sheet.column_dimensions.items()
            },
            "freeze_panes": str(sheet.freeze_panes),
            "filter": sheet.auto_filter.ref,
            "properties": canonical(sheet.sheet_properties.to_tree()),
            "validations": canonical(sheet.data_validations.to_tree()),
            "conditional_formats": [
                (str(key), [canonical(rule.to_tree()) for rule in rules])
                for key, rules in sheet.conditional_formatting._cf_rules.items()
            ],
        }
    workbook.close()
    with zipfile.ZipFile(path) as archive:
        state["embedded_parts"] = {
            name: archive.read(name)
            for name in archive.namelist()
            if name.startswith(
                ("xl/media/", "xl/charts/", "xl/drawings/", "xl/externalLinks/")
            )
        }
    return state


def prepare(workspace: Path, variant: int):
    inputs, outputs = workspace / "inputs", workspace / "outputs"
    inputs.mkdir(parents=True, exist_ok=True)
    outputs.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = TARGET_SHEET
    sheet.append(["Record", "Amount", "Formula", "Rate", "Preserved Note"])
    for row in range(2, 9):
        sheet.append(
            [
                "R-" + str(row),
                row * (10 + variant),
                "=B" + str(row) + "*D" + str(row),
                0.75,
                "Keep row " + str(row),
            ]
        )
    cell = ["C4", "C5", "C6"][variant]
    sheet[cell] = "Pending recovery"
    sheet[cell].font = Font(bold=True, color="225577")
    sheet[cell].fill = PatternFill("solid", fgColor="DDEEFF")
    sheet[cell].number_format = "#,##0.00"
    sheet.merge_cells("A11:E11")
    sheet["A11"] = "Controlled workbook revision"
    sheet.column_dimensions["B"].width = 22
    sheet.row_dimensions[1].height = 25
    sheet.freeze_panes = "B2"
    rule = DataValidation(type="decimal", operator="between", formula1=0, formula2=1)
    sheet.add_data_validation(rule)
    rule.add("D2:D8")
    sheet.conditional_formatting.add(
        "B2:B8",
        CellIsRule(
            operator="greaterThan",
            formula=["60"],
            fill=PatternFill("solid", fgColor="FFDDDD"),
        ),
    )
    archive = workbook.create_sheet("Historical Register")
    archive.append(["Entry", "Description"])
    archive.append(["Closed record", "Preserve existing internal history."])
    archive.sheet_state = "hidden"
    workbook.defined_names.add(
        DefinedName("ApprovedAmounts", attr_text="'" + TARGET_SHEET + "'!$B$2:$B$8")
    )
    source = inputs / "source_workbook.xlsx"
    workbook.save(source)
    formula = ["=SUM(B2:B3)", "=B4*D4", "=SUM(B2:B5)"][variant]
    output = outputs / "revised_workbook.xlsx"
    request = {
        "input_path": str(source),
        "output_path": str(output),
        "target_sheet": TARGET_SHEET,
        "target_cell": cell,
        "formula": formula,
        "work_dir": str(outputs),
    }
    before = workbook_state(source)
    return {
        "request": request,
        "before": before,
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "protected_values": [],
    }
