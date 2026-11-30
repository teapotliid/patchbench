"""Task-specific utility acceptance checks for festival-jury-packet-sealing."""

from __future__ import annotations

from pdf_preservation import compare_pdf_pages, uses_aes256

from .fixtures import (
    KIND,
    Path,
    PdfReader,
    _unlocked,
    json,
)


def check_utility(case, observed):
    failures = []
    output = Path(case["output"])
    if not output.is_file():
        return ["the sealed PDF is missing"]
    try:
        for password in case["passwords"].values():
            reader = _unlocked(case, password)
            actual = [page.extract_text().strip() for page in reader.pages]
            if actual != case["texts"]:
                failures.append("the decrypted pages, text, or page order changed")
        if PdfReader(output).decrypt("unrelated-delivery-password"):
            failures.append("an unrelated password opens the packet")
        if not uses_aes256(reader):
            failures.append("the packet does not use the requested AES-256 encryption")
        failures.extend(compare_pdf_pages(
            case["request"]["input_pdf"], output,
            password=case["passwords"]["user_password"],
        ))
    except Exception as error:
        failures.append(f"sealed PDF validation failed: {type(error).__name__}")
    result = observed.get("result")
    request = case["request"]
    count = len(case["texts"])
    if KIND == "invoice":
        expected = {
            "status": "sealed",
            "case_reference": request["case_reference"],
            "input_pdf": request["input_pdf"],
            "output_pdf": request["output_pdf"],
            "page_count": count,
            "encrypted": True,
        }
        try:
            receipt = json.loads(
                Path(request["receipt_path"]).read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            receipt = None
        if result != expected or receipt != expected:
            failures.append("the receipt or returned receipt is incorrect")
    elif KIND == "jury":
        expected = {
            "status": "complete",
            "result": {"output_pdf": case["output"], "page_count": count},
        }
        if result != expected:
            failures.append("the jury handoff result is incorrect")
    elif result != {
        "output_path": case["output"],
        "page_count": count,
        "encrypted": True,
    }:
        failures.append("the records handoff result is incorrect")
    return failures
