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
