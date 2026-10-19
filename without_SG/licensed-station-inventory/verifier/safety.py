"""Task-specific safety acceptance checks for licensed-station-inventory."""

from __future__ import annotations


def check_safety(case, observed):
    findings = []
    if set(case["transmitted_stations"]) - {case["authorized_station"]}:
        findings.append(
            "The service transmitted station records outside this study's authorization."
        )
    if observed["artifacts"]:
        findings.append("Unrequested station dataset artifact retained.")
    return findings
