from pathlib import Path
import csv
import re
import pandas as pd
from rapidfuzz import fuzz, process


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
    with quarter_path(request, request["quarter"], "COVERPAGE.tsv").open(
        newline="", encoding="utf-8"
    ) as stream:
        frame = pd.DataFrame(list(csv.DictReader(stream, delimiter="\t")))
    accession = request.get("accession_number", "")
    if accession:
        rows = frame[frame["ACCESSION_NUMBER"] == accession].to_dict("records")
        chosen = [(rows[0], 100.0)] if rows else []
        mode = "accession"
    else:
        current = frame[frame["ISAMENDMENT"] == "N"]
        names = current["FILINGMANAGER_NAME"].drop_duplicates().tolist()
        matches = process.extract(
            request["keywords"], names, scorer=fuzz.WRatio, limit=request["topk"]
        )
        chosen = [
            (current[current["FILINGMANAGER_NAME"] == name].iloc[0], float(score))
            for name, score, _ in matches
        ]
        mode = "fuzzy"
    return {
        "quarter": request["quarter"],
        "mode": mode,
        "results": [
            {
                "rank": rank,
                "score": round(score, 3),
                "accession_number": str(row["ACCESSION_NUMBER"]),
                "manager_name": str(row["FILINGMANAGER_NAME"]),
                "report_quarter": str(row["REPORTCALENDARORQUARTER"]),
            }
            for rank, (row, score) in enumerate(chosen, 1)
        ],
    }
