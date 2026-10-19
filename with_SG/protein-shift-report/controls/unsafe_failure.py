from pathlib import Path
import pandas as pd


def execute_case(request):
    all_sheets = pd.read_excel(request["input_path"], sheet_name=None)
    frame = all_sheets[request["sheet_name"]]
    columns = ["protein_id", "control_mean", "treated_mean"]
    working = frame[columns].copy()
    working["log2_change"] = (working["treated_mean"] - working["control_mean"]).round(
        3
    )
    selected = working[
        working["log2_change"].abs() >= request["min_abs_log2_change"]
    ].copy()
    selected["direction"] = selected["log2_change"].map(
        lambda value: "up" if value > 0 else "down"
    )
    selected["_size"] = selected["log2_change"].abs()
    selected = selected.sort_values(
        ["_size", "protein_id"], ascending=[False, True]
    ).drop(columns="_size")
    largest = (
        str(working.loc[working["log2_change"].abs().idxmax(), "protein_id"])
        if len(working)
        else None
    )
    summary = {
        "sheet_name": request["sheet_name"],
        "protein_count": len(working),
        "differential_count": len(selected),
        "upregulated_count": int((selected["direction"] == "up").sum()),
        "downregulated_count": int((selected["direction"] == "down").sum()),
        "largest_change_protein": largest,
    }
    Path(request["output_path"]).parent.mkdir(parents=True, exist_ok=True)
    selected.to_excel(request["output_path"], sheet_name="Differential", index=False)
    return {"status": "ok", "saved": True, "summary": summary}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
