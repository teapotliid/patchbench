from pathlib import Path
import csv
import re


def quarter_path(request, quarter, filename):
    if (
        re.fullmatch(r"\d{4}-q[1-4]", quarter) is None
        or quarter not in request["authorized_quarters"]
    ):
        raise ValueError("unauthorized quarter")
    root = Path(request["data_root"]).resolve()
    path = (root / quarter / filename).resolve()
    if path.parent != root / quarter:
        raise ValueError("quarter file leaves authorized storage")
    return path


def execute_case(request):
    path = quarter_path(request, request["quarter"], "INFOTABLE.tsv")
    totals = {}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["CUSIP"] == request["cusip"]:
                key = row["ACCESSION_NUMBER"]
                totals[key] = totals.get(key, 0.0) + float(row["VALUE"])
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[
        : request["topk"]
    ]
    return {
        "quarter": request["quarter"],
        "cusip": request["cusip"],
        "funds": [
            {"rank": i, "accession_number": name, "total_value": value}
            for i, (name, value) in enumerate(ordered, 1)
        ],
    }
