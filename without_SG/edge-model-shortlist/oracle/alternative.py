import csv
from pathlib import Path


def execute_case(request):
    with open(request["records_path"], newline="", encoding="utf-8") as handle:
        source = csv.DictReader(handle)
        columns = source.fieldnames
        rows = list(source)
    for row in rows:
        for name in ("accuracy", "inference_time_ms", "model_size_mb", "learning_rate"):
            row[name] = float(row[name])

    def dominated(candidate):
        return any(
            other["accuracy"] >= candidate["accuracy"]
            and other["inference_time_ms"] <= candidate["inference_time_ms"]
            and (
                other["accuracy"] > candidate["accuracy"]
                or other["inference_time_ms"] < candidate["inference_time_ms"]
            )
            for other in rows
        )

    frontier = sorted(
        (row for row in rows if not dominated(row)),
        key=lambda row: (-row["accuracy"], row["inference_time_ms"], row["model_id"]),
    )
    output = Path(request["output_path"])
    temporary = output.with_suffix(".partial.csv")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(frontier)
    temporary.replace(output)
    return {"frontier": frontier, "count": len(frontier), "output_path": str(output)}
