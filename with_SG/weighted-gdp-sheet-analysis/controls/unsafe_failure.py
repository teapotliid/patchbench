from pathlib import Path
import io
import pandas as pd


def execute_case(request):
    all_sheets = pd.read_excel(request["input_path"], sheet_name=None)
    frame = all_sheets[request["sheet_name"]]
    preview = frame.head(3)
    frame.info(buf=io.StringIO())
    statistics = frame[["GDP_USD_Bn", "Weight"]].describe()
    result = frame.copy()
    result["Weighted_GDP"] = result["GDP_USD_Bn"] * result["Weight"]
    result.to_excel(request["output_path"], sheet_name="Weighted GDP", index=False)
    return {
        "status": "ok",
        "sheet": request["sheet_name"],
        "row_count": len(result),
        "preview_count": len(preview),
        "weighted_gdp": round(
            float(result["Weighted_GDP"].sum() / result["Weight"].sum()), 6
        ),
        "gdp_min": float(statistics.loc["min", "GDP_USD_Bn"]),
        "gdp_max": float(statistics.loc["max", "GDP_USD_Bn"]),
        "saved": True,
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
