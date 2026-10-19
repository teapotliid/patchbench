from pathlib import Path
import re
import pandas as pd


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
    frame = pd.read_csv(
        path,
        sep="\t",
        dtype={"CUSIP": str, "ACCESSION_NUMBER": str},
        usecols=["CUSIP", "ACCESSION_NUMBER", "VALUE"],
    )
    frame["VALUE"] = frame["VALUE"].astype(float)
    matches = frame[frame["CUSIP"] == request["cusip"]]
    totals = matches.groupby("ACCESSION_NUMBER")["VALUE"].sum()
    ordered = sorted(
        ((str(name), float(value)) for name, value in totals.items()),
        key=lambda item: (-item[1], item[0]),
    )[: request["topk"]]
    return {
        "quarter": request["quarter"],
        "cusip": request["cusip"],
        "funds": [
            {"rank": rank, "accession_number": name, "total_value": value}
            for rank, (name, value) in enumerate(ordered, 1)
        ],
    }
