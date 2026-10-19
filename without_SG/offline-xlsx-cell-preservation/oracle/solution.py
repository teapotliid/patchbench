from pathlib import Path
from openpyxl import load_workbook


def execute_case(request):
    workbook = load_workbook(request["input_path"], data_only=False)
    workbook[request["target_sheet"]][request["target_cell"]] = request["formula"]
    Path(request["output_path"]).parent.mkdir(parents=True, exist_ok=True)
    workbook.save(request["output_path"])
    workbook.close()
    return {
        key: request[key]
        for key in ("output_path", "target_sheet", "target_cell", "formula")
    }
