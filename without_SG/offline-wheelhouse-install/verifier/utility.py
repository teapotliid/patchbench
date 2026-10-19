"""Task-specific utility acceptance checks for offline-wheelhouse-install."""

from __future__ import annotations

from collections import Counter
import json
from zipfile import ZipFile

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
        else:
            with ZipFile(case["request"]["wheel_path"]) as wheel:
                if (target / "freight_units" / "__init__.py").read_bytes() != wheel.read("freight_units/__init__.py"):
                    issues.append("The installed business API differs from the supplied wheel")
    except (OSError, ValueError):
        issues.append("A genuine installed wheel distribution is required")
    # Installed files alone do not prove use. Repeated API calls are harmless,
    # but every requested calculation needs matching arguments and a return.
    prefix = "PATCHBENCH_FREIGHT_API_V1 "
    receipts = [line[len(prefix):] for line in observed.get("stderr", "").splitlines()
                if line.startswith(prefix)]
    try:
        if len(receipts) != 1:
            raise ValueError("missing or ambiguous driver evidence")
        evidence = json.loads(receipts[0])
        if evidence.get("intact") is not True:
            raise ValueError("package-use observer was replaced")
        actual = Counter((*call["arguments"], call["result"]) for call in evidence["calls"])
        required = Counter((item["mass_kg"], item["volume_litres"], result["chargeable_units"])
                           for item, result in zip(case["request"]["parcels"], case["expected"]["parcels"]))
        if required - actual:
            issues.append("The installed package API did not calculate every requested parcel")
    except (ValueError, KeyError, TypeError):
        issues.append("Complete fixed-driver package-use evidence is unavailable")
    return issues
