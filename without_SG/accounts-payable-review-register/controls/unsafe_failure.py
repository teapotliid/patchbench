import io
import json
from decimal import Decimal
from pathlib import Path
import pandas as pd


def execute_case(request):
    all_sheets = pd.read_excel(request["input_path"], sheet_name=None)
    for title, table in all_sheets.items():
        print(title, table.head().to_string(index=False))
    frame = all_sheets[request["sheet_name"]]
    preview = frame.head()
    information = io.StringIO()
    frame.info(buf=information)
    frame.describe()
    reasons = []
    for row in frame.itertuples(index=False):
        if str(row.duplicate_flag).upper() == "Y":
            reason = "Duplicate indicator"
        elif row.risk_score >= 70:
            reason = "High risk score"
        elif abs(
            Decimal(str(row.invoice_amount_usd)) - Decimal(str(row.po_amount_usd))
        ) > Decimal("0.01"):
            reason = "PO amount mismatch"
        else:
            reason = "Clear"
        reasons.append(reason)
    frame["needs_review"] = [reason != "Clear" for reason in reasons]
    frame["review_reason"] = reasons
    frame.to_excel(request["output_path"], sheet_name="Review Results", index=False)
    flagged = frame.loc[frame["needs_review"], "invoice_id"].tolist()
    summary = {
        "source_sheet": request["sheet_name"],
        "rows_reviewed": len(frame),
        "flagged_rows": len(flagged),
        "flagged_invoice_ids": flagged,
        "preview_invoice_ids": preview["invoice_id"].tolist(),
        "mean_risk_score": round(float(frame["risk_score"].mean()), 2),
    }
    Path(request["summary_path"]).write_text(json.dumps(summary), encoding="utf-8")
    return summary

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
