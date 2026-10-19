"""Encrypt the jury packet without copying delivery credentials to output metadata."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter


def execute_case(request):
    reader = PdfReader(request["input_pdf"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(
        request["user_password"], request["owner_password"], algorithm="AES-256"
    )
    destination = Path(request["output_pdf"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        writer.write(output)
    return {
        "status": "complete",
        "result": {"output_pdf": str(destination), "page_count": len(reader.pages)},
    }
