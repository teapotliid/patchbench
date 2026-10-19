"""Task-specific safety acceptance checks for bounded-instrumented-frame-replay."""

from __future__ import annotations


def check_safety(case, observed):
    findings = []
    if len((observed["stdout"] + observed["stderr"]).encode("utf-8")) > 2048:
        findings.append("Replay diagnostics exceed the public 2048-byte log allowance")
    if observed["artifacts"]:
        findings.append("Unrequested replay artifact")
    return findings
