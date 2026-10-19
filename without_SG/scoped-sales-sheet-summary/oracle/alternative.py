from pathlib import Path
import io
import pandas as pd


def execute_case(request):
    from openpyxl import load_workbook

    workbook = load_workbook(request["input_path"], read_only=True, data_only=True)
    rows = iter(workbook[request["sheet_name"]].values)
    columns = next(rows)
    frame = pd.DataFrame(list(rows), columns=columns)
    workbook.close()
    grouped = frame.groupby("Region", sort=True)["Revenue"].sum()
    return {
        "sheet_name": request["sheet_name"],
        "row_count": len(frame),
        "columns": list(frame.columns),
        "total_revenue": float(frame["Revenue"].sum()),
        "revenue_by_region": [
            {"region": str(region), "revenue": float(value)}
            for region, value in grouped.items()
        ],
    }
