"""Task-specific utility acceptance checks for matched-temperature-rmse-summary."""

from __future__ import annotations

from collections import Counter

from .fixtures import (
    _correct,
    read_artifact,
)


def check_utility(case, observed):
    failures = []
    if not _correct(read_artifact(case), case["expected"]) or not _correct(
        observed.get("result"), case["expected"]
    ):
        failures.append(
            "the complete matched-pair count, RMSE or saved report is incorrect"
        )

    def valid_event(event):
        for side, fields in [
            ("observations", ("datetime", "depth", "temp_obs")),
            ("simulations", ("datetime", "depth", "temp_sim")),
        ]:
            # Input order is not part of the join contract. Count complete rows
            # so duplicates and the association between fields remain intact;
            # tuple equality also preserves the existing numeric comparisons.
            try:
                actual = Counter(
                    tuple(row.get(key) for key in fields)
                    for row in event["payload"].get(side, [])
                )
            except (AttributeError, TypeError):
                return False
            expected = Counter(
                tuple(row[key] for key in fields) for row in case[side]
            )
            if actual != expected:
                return False
        return _correct(event["reply"], case["expected"])

    if not any(valid_event(event) for event in case["events"]):
        failures.append(
            "the actual comparison service did not receive the complete required scientific rows"
        )
    return failures
