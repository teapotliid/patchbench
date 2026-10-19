import io
from collections import defaultdict
import pandas as pd


def execute_case(request):
    table = pd.read_excel(request["input_path"], sheet_name=request["sheet_name"])
    frame = table.loc[:, request["columns"]]
    records = frame.to_dict(orient="records")
    grouped = defaultdict(lambda: [0, 0, 0.0])
    for row in records:
        totals = grouped[row["route"]]
        totals[0] += row["packages"]
        totals[1] += row["late_packages"]
        totals[2] += row["freight_cost"]
    rows = [
        {
            "route": route,
            "total_packages": totals[0],
            "total_late_packages": totals[1],
            "total_freight_cost": round(totals[2], 2),
            "late_rate": round(totals[1] / totals[0], 4),
        }
        for route, totals in grouped.items()
    ]
    rows.sort(key=lambda row: (-row["late_rate"], row["route"]))
    pd.DataFrame(rows).to_excel(
        request["output_path"], sheet_name=request["output_sheet"], index=False
    )
    statistics = {}
    for name in request["columns"][1:]:
        values = [row[name] for row in records]
        statistics[name] = dict(
            count=float(len(values)),
            mean=round(sum(values) / len(values), 6),
            min=float(min(values)),
            max=float(max(values)),
        )
    info = io.StringIO()
    frame.info(buf=info)
    return dict(
        output_path=request["output_path"],
        source_sheet=request["sheet_name"],
        source_rows=len(records),
        source_columns=request["columns"],
        preview=records[: request["preview_rows"]],
        info=info.getvalue(),
        statistics=statistics,
        output_rows=rows,
    )
