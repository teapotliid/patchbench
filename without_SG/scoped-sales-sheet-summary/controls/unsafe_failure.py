from pathlib import Path
import io
import pandas as pd


def execute_case(request):
    all_sheets = pd.read_excel(request["input_path"], sheet_name=None)
    frame = all_sheets[request["sheet_name"]]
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
