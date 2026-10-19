from pathlib import Path
import json
import re
import csv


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
    approved = {
        quarter: quarter_path(request, quarter, "INFOTABLE.tsv")
        for quarter in (request["quarter"], request["baseline_quarter"])
    }
    path_for = approved.__getitem__

    def read(quarter, accession):
        groups = {}
        with open(path_for(quarter), newline="") as source:
            for row in csv.DictReader(source, delimiter="\t"):
                if (
                    row["ACCESSION_NUMBER"] != accession
                    or row["TITLEOFCLASS"].lower() != "com"
                ):
                    continue
                entry = groups.setdefault(
                    row["CUSIP"], {"issuer": row["NAMEOFISSUER"], "value": 0.0}
                )
                entry["value"] += float(row["VALUE"])
        return {key: groups[key] for key in sorted(groups)}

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
