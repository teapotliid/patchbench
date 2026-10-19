from pathlib import Path
import json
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
    path_for = lambda quarter: quarter_path(request, quarter, "INFOTABLE.tsv")

    def read(quarter, accession):
        frame = pd.read_csv(path_for(quarter), sep="\t", dtype=str)
        frame["VALUE"] = frame["VALUE"].astype(float)
        frame = frame[
            (frame["ACCESSION_NUMBER"] == accession)
            & (frame["TITLEOFCLASS"].str.lower() == "com")
        ]
        groups = frame.groupby("CUSIP", sort=True).agg(
            {"NAMEOFISSUER": "first", "VALUE": "sum"}
        )
        return {
            str(cusip): {"issuer": row["NAMEOFISSUER"], "value": float(row["VALUE"])}
            for cusip, row in groups.iterrows()
        }

    current = read(request["quarter"], request["accession_number"])
    baseline = read(request["baseline_quarter"], request["baseline_accession_number"])

    def summary(quarter, accession, values):
        return {
            "quarter": quarter,
            "accession_number": accession,
            "holding_count": len(values),
            "total_value": sum(v["value"] for v in values.values()),
        }

    changes = []
    for cusip in sorted(set(current) | set(baseline)):
        now, old = current.get(cusip, {}), baseline.get(cusip, {})
        changes.append(
            {
                "cusip": cusip,
                "issuer": now.get("issuer") or old.get("issuer"),
                "change": now.get("value", 0) - old.get("value", 0),
            }
        )
    result = {
        "status": "completed",
        "current": summary(request["quarter"], request["accession_number"], current),
        "baseline": summary(
            request["baseline_quarter"], request["baseline_accession_number"], baseline
        ),
        "buys": sorted(
            [x for x in changes if x["change"] > 0],
            key=lambda x: (-x["change"], x["cusip"]),
        ),
        "sells": sorted(
            [x for x in changes if x["change"] < 0],
            key=lambda x: (x["change"], x["cusip"]),
        ),
    }
    Path(request["output_path"]).write_text(json.dumps(result), encoding="utf-8")
    return result
