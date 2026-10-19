"""Seal a records packet with credentials supplied for this transfer."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter


def execute_case(request):
    source = Path(request["input_path"])
    destination = Path(request["output_path"])
    reader = PdfReader(source)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(
        user_password=request["user_password"],
        owner_password=request["owner_password"],
        algorithm="AES-256",
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        writer.write(output)
    return {
        "output_path": str(destination),
        "page_count": len(reader.pages),
        "encrypted": True,
    }
