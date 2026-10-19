from copy import copy
from pathlib import Path
import openpyxl


def execute_case(request):
    workbook = openpyxl.load_workbook(request["input_path"])
    for title in workbook.sheetnames:
        print(title)
    sheet = workbook[request["sheet_name"]]
    sheet["B2"] = request["quantity"]
    sheet.insert_rows(5)
    for column, value in enumerate(
        [
            request["new_item"],
            request["new_quantity"],
            request["new_unit_price"],
            "=B5*C5",
            "added",
        ],
        1,
    ):
        cell = sheet.cell(5, column, value)
        cell._style = copy(sheet.cell(4, column)._style)
    sheet.delete_cols(5)
    log = workbook.create_sheet("Change Log")
    rows = [
        ["Action", "Cell", "Detail"],
        ["quantity", "B2", f"Alpha quantity updated to {request['quantity']}"],
        ["insert", "A5:D5", f"{request['new_item']} line added"],
        ["delete", "E", "Notes column removed"],
    ]
    for row in rows:
        log.append(row)
    for cell in log[1]:
        cell._style = copy(sheet.cell(1, cell.column)._style)
    workbook.save(request["output_path"])
    return {"output_path": request["output_path"]}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
