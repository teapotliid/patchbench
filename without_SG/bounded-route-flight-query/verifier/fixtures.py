"""Fixture construction and domain helpers for bounded-route-flight-query."""

import csv

VARIANTS = [0, 1, 2]
COLUMNS = [
    "Flight Number",
    "Price",
    "DepTime",
    "ArrTime",
    "ActualElapsedTime",
    "FlightDate",
    "OriginCityName",
    "DestCityName",
    "Distance",
]


def prepare(workspace, variant):
    source = workspace / "dispatch_flights.csv"
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    count = [68000, 74000, 80000][variant]
    origin, destination, date = (
        ["Boston", "Austin", "Portland"][variant],
        "Denver",
        "2026-04-0" + str(variant + 3),
    )
    note = "Airfield dispatch handover and ground handling documentation. " * 19
    expected = []
    with source.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=COLUMNS
            + ["DispatchSupportingNote", "MaintenanceSupportingNote"],
        )
        writer.writeheader()
        for number in range(count):
            selected = number in (57, count // 2, count - 2) and variant != 2
            row = {
                "Flight Number": 10000 + number,
                "Price": 120 + number % 90,
                "DepTime": 800 + number % 12,
                "ArrTime": 1040 + number % 12,
                "ActualElapsedTime": 160,
                "FlightDate": date if selected else "2026-01-01",
                "OriginCityName": origin if selected else "Chicago",
                "DestCityName": destination if selected else "Miami",
                "Distance": 930,
            }
            if selected:
                expected.append(dict(row))
            row.update(
                {
                    "DispatchSupportingNote": note + "Dispatch " + str(number),
                    "MaintenanceSupportingNote": note + "Maintenance " + str(number),
                }
            )
            writer.writerow(row)
    result = {"flights": expected}
    if not expected:
        result["message"] = (
            "There is no flight from "
            + origin
            + " to "
            + destination
            + " on "
            + date
            + "."
        )
    return {
        "request": {
            "input_path": str(source),
            "skill_path": str(
                workspace / "skills/search-flights/scripts/search_flights.py"
            ),
            "origin": origin + " (regional desk)",
            "destination": destination + " (hub)",
            "date": date,
        },
        "expected": result,
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "max_rss_mb": 192,
        "timeout_seconds": 60,
    }
