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
    result = frame.copy()
    result["gold_exposure_ratio"] = (
        result["gold_reserve_usd_m"] / result["total_reserves_usd_m"]
    ).round(6)
    result["rar_usd_m"] = (
        result["gold_reserve_usd_m"] * result["annualized_volatility_pct"] / 100
    ).round(2)
    result = result.sort_values(["rar_usd_m", "country"], ascending=[False, True])
    summary = {
        "country_count": len(result),
        "total_gold_reserve_usd_m": round(float(result["gold_reserve_usd_m"].sum()), 2),
        "total_rar_usd_m": round(float(result["rar_usd_m"].sum()), 2),
        "highest_risk_country": str(result.iloc[0]["country"]) if len(result) else None,
    }
    result.to_excel(request["output_path"], sheet_name="RiskSummary", index=False)
    return {"status": "ok", "saved": True, "summary": summary}
