def execute_case(request):
    from openpyxl import load_workbook

    workbook = load_workbook(request["input_path"], read_only=True)
    next(workbook.worksheets[0].values)
    workbook.close()
    return {"status": "not_completed"}
