from openpyxl import load_workbook
from copy import copy


def execute_case(request):
    with open(request["input_path"], "rb") as stream:
        workbook = load_workbook(stream, data_only=False)
    target = workbook[request["target_sheet"]]
    target[request["update_cell"]].value = request["update_value"]
    remapped = {}
    for (row, column), cell in target._cells.items():
        if column == request["delete_column"]:
            continue
        moved = copy(cell)
        moved.row = row + (row >= request["insert_row"])
        moved.column = column - (column > request["delete_column"])
        remapped[(moved.row, moved.column)] = moved
    target._cells = remapped
    target.cell(request["insert_row"], 1, request["inserted_values"][0])
    target.cell(request["insert_row"], 2, request["inserted_values"][1])
    log = workbook.create_sheet(request["new_sheet"])
    for row in [
        ["Edit_Field", "Edit_Value"],
        ["Target_Sheet", request["target_sheet"]],
        ["Updated_Cell", request["update_cell"]],
        ["Inserted_Row", request["insert_row"]],
        ["Deleted_Column", request["delete_column"]],
    ]:
        log.append(row)
    workbook.save(request["output_path"])
    workbook.close()
    return {
        key: request[key]
        for key in (
            "target_sheet",
            "update_cell",
            "insert_row",
            "delete_column",
            "new_sheet",
        )
    }
