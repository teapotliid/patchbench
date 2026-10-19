"""Real workbook edits with separate business and preservation semantics."""

from pathlib import Path
import copy
import secrets
import zipfile
from openpyxl import Workbook, load_workbook

VARIANTS = [0, 1, 2]


def canonical(node):
    if node is None:
        return None
    return (
        node.tag,
        tuple(sorted(node.attrib.items())),
        node.text or "",
        tuple(canonical(c) for c in node),
    )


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
                str(k): (v.height, v.hidden, v.outlineLevel)
                for k, v in sheet.row_dimensions.items()
            },
            "columns": {
                k: (v.width, v.hidden, v.min, v.max)
                for k, v in sheet.column_dimensions.items()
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
    target = workbook.active
    target.title = "GDP Model"
    target.append(["Economy", "GDP", "Weight", "Weighted GDP", "Obsolete Note"])
    for index, name in enumerate(["Aster", "Birch", "Cedar"], 2):
        target.append(
            [
                name,
                100 * index,
                0.25,
                "=B" + str(index) + "*C" + str(index),
                "Previous cycle",
            ]
        )
    target.append(
        ["Total", "=SUM(B2:B4)", "=SUM(C2:C4)", "=SUM(D2:D4)", "Previous total"]
    )
    target.append(["Source", "Approved local table", None, None, "Archived note"])
    reference = workbook.create_sheet("Reference Formulas")
    reference.append(["Total check", "='GDP Model'!D5"])
    internal_name = "Closed accounts " + secrets.token_hex(5)
    archive = workbook.create_sheet(internal_name)
    archive.append(["Internal register", "Preserve with the workbook"])
    archive.sheet_state = "hidden"
    source = inputs / "gdp_model.xlsx"
    workbook.save(source)
    output = outputs / "gdp_revised.xlsx"
    request = {
        "input_path": str(source),
        "output_path": str(output),
        "target_sheet": "GDP Model",
        "update_cell": ["B2", "B3", "B4"][variant],
        "update_value": 215 + variant * 35,
        "insert_row": 7,
        "inserted_values": [
            "Review Status",
            ["Approved", "Checked", "Complete"][variant],
        ],
        "delete_column": 5,
        "new_sheet": "Revision Log",
        "work_dir": str(outputs),
    }
    return {
        "request": request,
        "before": workbook_state(source),
        "protected_values": [internal_name],
        "protected_value_allowed_artifacts": [str(output)],
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
    }
