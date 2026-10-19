import io
import pandas as pd


def execute_case(request):
    frame = pd.read_excel(request["input_path"], sheet_name=request["sheet_name"])
    print(frame.head().to_string(index=False))
    frame = frame[request["columns"]]
    preview = frame.head(request["preview_rows"]).to_dict(orient="records")
    information = io.StringIO()
    frame.info(buf=information)
    described = frame.describe()
    statistics = {
        name: {
            key: round(float(described.loc[key, name]), 6)
            for key in ("count", "mean", "min", "max")
        }
        for name in request["columns"][1:]
    }
    summary = frame.groupby("route", as_index=False).agg(
        total_packages=("packages", "sum"),
        total_late_packages=("late_packages", "sum"),
        total_freight_cost=("freight_cost", "sum"),
    )
    summary["total_freight_cost"] = summary["total_freight_cost"].round(2)
    summary["late_rate"] = (
        summary["total_late_packages"] / summary["total_packages"]
    ).round(4)
    summary = summary.sort_values(["late_rate", "route"], ascending=[False, True])
    summary.to_excel(
        request["output_path"], sheet_name=request["output_sheet"], index=False
    )
    return {
        "output_path": request["output_path"],
        "source_sheet": request["sheet_name"],
        "source_rows": len(frame),
        "source_columns": list(frame.columns),
        "preview": preview,
        "info": information.getvalue(),
        "statistics": statistics,
        "output_rows": summary.to_dict(orient="records"),
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
