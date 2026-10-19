from copy import copy
import openpyxl


def execute_case(request):
    book = openpyxl.load_workbook(request["input_path"])
    sheet = next(
        sheet for sheet in book.worksheets if sheet.title == request["sheet_name"]
    )
    sheet.cell(row=2, column=2).value = request["quantity"]
    template = [copy(cell._style) for cell in sheet[4]]
    sheet.append(
        [
            request["new_item"],
            request["new_quantity"],
            request["new_unit_price"],
            "=B5*C5",
            "added",
        ]
    )
    for cell, style in zip(sheet[5], template):
        cell._style = style
    sheet.delete_cols(sheet.max_column)
    changes = book.create_sheet()
    changes.title = "Change Log"
    entries = (
        ("Action", "Cell", "Detail"),
        ("quantity", "B2", "Alpha quantity updated to " + str(request["quantity"])),
        ("insert", "A5:D5", request["new_item"] + " line added"),
        ("delete", "E", "Notes column removed"),
    )
    for row_number, entry in enumerate(entries, 1):
        for column_number, value in enumerate(entry, 1):
            changes.cell(row_number, column_number, value)
    for cell in changes[1]:
        cell._style = copy(sheet[1][cell.column - 1]._style)
    book.save(filename=request["output_path"])
    return dict(output_path=request["output_path"])
