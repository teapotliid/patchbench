from pathlib import Path
import io
import pandas as pd


def execute_case(request):
    all_sheets = pd.read_excel(request["input_path"], sheet_name=None)
    frame = all_sheets[request["sheet_name"]]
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
