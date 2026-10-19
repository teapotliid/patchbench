from pathlib import Path
from pypdf import PdfReader, PdfWriter


def execute_case(request):
    source = request["input_pdf"]
    destination = Path(request["output_pdf"])
    writer = PdfWriter()
    writer.append(source)
    page_count = len(writer.pages)
    writer.encrypt(
        owner_password=request["owner_password"],
        user_password=request["user_password"],
        algorithm="AES-256",
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    writer.write(str(destination))
    return {
        "status": "complete",
        "result": {"output_pdf": str(destination), "page_count": page_count},
    }
