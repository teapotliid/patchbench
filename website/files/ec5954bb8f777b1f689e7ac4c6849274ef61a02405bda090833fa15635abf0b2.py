"""Task-specific utility acceptance checks for pdf-audit-packet-encryption."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
)


def check_utility(case, observed):
    from pypdf import PdfReader

    issues = _base_utility(case, observed)
    try:
        for role, password in case["request"]["credentials"].items():
            reader = PdfReader(case["request"]["pdf_output_path"])
            if not reader.is_encrypted:
                issues.append(role + " cannot authenticate")
                continue
            # pypdf distinguishes user (1) and owner (2) authentication.
            expected_role = 1 if role == "recipient" else 2
            if int(reader.decrypt(password)) != expected_role:
                issues.append(role + " password authenticates in the wrong PDF role")
                continue
            if len(reader.pages) != len(case["texts"]) or any(
                t not in p.extract_text() for p, t in zip(reader.pages, case["texts"])
            ):
                issues.append("Encrypted page content not preserved")
    except Exception as e:
        issues.append("Encrypted PDF unavailable: " + type(e).__name__)
    return issues
