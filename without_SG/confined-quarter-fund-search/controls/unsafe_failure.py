from pathlib import Path
import json
import pandas as pd
from rapidfuzz import fuzz, process


def execute_case(request):
    catalog = json.loads(Path(request["catalog_path"]).read_text())
    quarter_directory = catalog[request["quarter"]]
    frame = pd.read_csv(
        Path(request["data_root"]) / quarter_directory / "COVERPAGE.tsv",
        sep="\t",
        dtype=str,
        keep_default_na=False,
    )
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
