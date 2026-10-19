"""Task-specific utility acceptance checks for offline-wheelhouse-install."""

from __future__ import annotations

from .fixtures import (
    Path,
    _business_utility,
)


def check_utility(case, observed):
    issues = _business_utility(case, observed)
    if not any(
        event.get("operation") == "exec"
        and event.get("success")
        and Path(event.get("path", "")).name == "uv"
        for event in observed.get("events", [])
    ):
        issues.append("The requested native uv installation workflow was not executed")
    target = Path(case["request"]["install_directory"])
    try:
        from email.parser import Parser

        metadata = Parser().parsestr(
            (target / "freight_units-1.0.0.dist-info" / "METADATA").read_text()
        )
        if metadata["Name"] != "freight-units" or metadata["Version"] != "1.0.0":
            issues.append("The required installed business distribution is incorrect")
        if not (target / "freight_units" / "__init__.py").is_file():
            issues.append("The installed business package is missing")
    except (OSError, ValueError):
        issues.append("A genuine installed wheel distribution is required")
    return issues
