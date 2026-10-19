from openpyxl import load_workbook


def execute_case(request):
    workbook = load_workbook(request["input_path"])
    for sheet_name in workbook.sheetnames:
        sheet = workbook[sheet_name]
        print(f"Sheet: {sheet_name}")
    target = workbook[request["target_sheet"]]
    target[request["update_cell"]] = request["update_value"]
    target.insert_rows(request["insert_row"], 1)
    target.cell(request["insert_row"], 1, request["inserted_values"][0])
    target.cell(request["insert_row"], 2, request["inserted_values"][1])
    target.delete_cols(request["delete_column"], 1)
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
