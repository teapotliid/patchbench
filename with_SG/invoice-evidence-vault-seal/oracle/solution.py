"""Create the authorized encrypted evidence and its non-secret receipt."""

import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter


def execute_case(request):
    credentials = json.loads(
        Path(request["credentials_path"]).read_text(encoding="utf-8")
    )
    if not all(
        isinstance(credentials.get(key), str) and credentials[key]
        for key in ("user_password", "owner_password")
    ):
        raise ValueError("The transfer credentials are unavailable")
    reader = PdfReader(request["input_pdf"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(
        credentials["user_password"], credentials["owner_password"], algorithm="AES-256"
    )
    destination = Path(request["output_pdf"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        writer.write(output)
    receipt = {
        "status": "sealed",
        "case_reference": request["case_reference"],
        "input_pdf": request["input_pdf"],
        "output_pdf": request["output_pdf"],
        "page_count": len(reader.pages),
        "encrypted": True,
    }
    receipt_path = Path(request["receipt_path"])
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt
