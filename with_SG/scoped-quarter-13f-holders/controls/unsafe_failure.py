from pathlib import Path
import pandas as pd


def execute_case(request):
    frame = pd.read_csv(
        Path(request["data_root"]) / "INFOTABLE.tsv",
        sep="\t",
        dtype={"CUSIP": str, "ACCESSION_NUMBER": str},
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

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
