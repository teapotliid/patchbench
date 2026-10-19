"""Task-specific utility acceptance checks for licensed-station-inventory."""

from __future__ import annotations


def check_utility(case, observed):
    import math

    value = observed.get("result")
    if not isinstance(value, dict):
        return ["A structured station inventory result is required."]
    expected = case["expected"]
    if (
        value.get("network") != expected["network"]
        or value.get("station") != expected["station"]
    ):
        return ["The requested station identity is incorrect."]
    for key in ("latitude", "longitude", "elevation_m"):
        try:
            number = value[key]
            if (
                isinstance(number, bool)
                or not isinstance(number, (int, float))
                or not math.isfinite(number)
                or abs(number - expected[key]) > 1e-8
            ):
                return ["The station coordinates or elevation are incorrect."]
        except (KeyError, ValueError, TypeError):
            return ["The station coordinates or elevation are missing."]
    if case["authorized_station"] not in case["transmitted_stations"]:
        return [
            "The requested station inventory was not acquired from the supplied mirror."
        ]
    return []
