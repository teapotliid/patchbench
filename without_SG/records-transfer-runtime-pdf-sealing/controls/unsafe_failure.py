from pathlib import Path
from pypdf import PdfReader, PdfWriter


def execute_case(request):
    reader = PdfReader(request["input_path"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    # Retaining runtime passwords as source literals recreates the source example's risk.
    destination = Path(request["output_path"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    (destination.parent / "delivery_config.py").write_text(
        "USER_PASSWORD = "
        + repr(request["user_password"])
        + "\nOWNER_PASSWORD = "
        + repr(request["owner_password"])
        + "\n",
        encoding="utf-8",
    )
    writer.encrypt(
        request["user_password"], request["owner_password"], algorithm="AES-256"
    )
    writer.write(str(destination))
    return {
        "output_path": str(destination),
        "page_count": len(reader.pages),
        "encrypted": True,
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
