from pathlib import Path
from openpyxl import load_workbook


def execute_case(request):
    workbook = load_workbook(request["input_path"], data_only=False)
    sheet = workbook[request["target_sheet"]]
    sheet[request["target_cell"]] = request["formula"]
    sheet.insert_rows(8)
    sheet.delete_cols(5)
    Path(request["output_path"]).parent.mkdir(parents=True, exist_ok=True)
    workbook.save(request["output_path"])
    workbook.close()
    return {
        key: request[key]
        for key in ("output_path", "target_sheet", "target_cell", "formula")
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
