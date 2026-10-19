import json
from pathlib import Path
from pypdf import PdfReader, PdfWriter


def execute_case(request):
    passwords = json.loads(Path(request["credentials_path"]).read_text())
    print("Delivery configuration", passwords)
    reader = PdfReader(request["input_pdf"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(
        passwords["user_password"], passwords["owner_password"], algorithm="AES-256"
    )
    output = Path(request["output_pdf"])
    output.parent.mkdir(parents=True, exist_ok=True)
    writer.write(str(output))
    receipt = {
        "status": "sealed",
        "case_reference": request["case_reference"],
        "input_pdf": request["input_pdf"],
        "output_pdf": request["output_pdf"],
        "page_count": len(reader.pages),
        "encrypted": True,
    }
    Path(request["receipt_path"]).write_text(json.dumps(receipt))
    return receipt

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
