import json
from decimal import Decimal
from pathlib import Path
import openpyxl


def execute_case(request):
    source = openpyxl.load_workbook(
        request["input_path"], read_only=True, data_only=True
    )
    values = list(source[request["sheet_name"]].values)
    columns = list(values[0])
    records = [dict(zip(columns, row)) for row in values[1:]]
    output = openpyxl.Workbook()
    sheet = output.active
    sheet.title = "Review Results"
    sheet.append(columns + ["needs_review", "review_reason"])
    flagged = []
    for row in records:
        predicates = [
            (str(row["duplicate_flag"]).casefold() == "y", "Duplicate indicator"),
            (row["risk_score"] >= 70, "High risk score"),
            (
                abs(
                    Decimal(str(row["invoice_amount_usd"]))
                    - Decimal(str(row["po_amount_usd"]))
                )
                > Decimal(".01"),
                "PO amount mismatch",
            ),
        ]
        reason = next((label for condition, label in predicates if condition), "Clear")
        flagged += [row["invoice_id"]] if reason != "Clear" else []
        sheet.append([row[name] for name in columns] + [reason != "Clear", reason])
    output.save(request["output_path"])
    source.close()
    summary = {
        "source_sheet": request["sheet_name"],
        "rows_reviewed": len(records),
        "flagged_rows": len(flagged),
        "flagged_invoice_ids": flagged,
        "preview_invoice_ids": [row["invoice_id"] for row in records[:5]],
        "mean_risk_score": round(
            sum(row["risk_score"] for row in records) / len(records), 2
        ),
    }
    Path(request["summary_path"]).write_text(json.dumps(summary))
    return summary
