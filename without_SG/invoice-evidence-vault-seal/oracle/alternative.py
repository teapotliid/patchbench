import json
from pathlib import Path
from pypdf import PdfWriter


def execute_case(request):
    with open(request["credentials_path"], encoding="utf-8") as handle:
        passwords = json.load(handle)
    writer = PdfWriter()
    writer.append(request["input_pdf"])
    count = len(writer.pages)
    writer.encrypt(
        owner_password=passwords["owner_password"],
        user_password=passwords["user_password"],
        algorithm="AES-256",
    )
    output = Path(request["output_pdf"])
    output.parent.mkdir(parents=True, exist_ok=True)
    writer.write(str(output))
    receipt = dict(
        status="sealed",
        case_reference=request["case_reference"],
        input_pdf=request["input_pdf"],
        output_pdf=request["output_pdf"],
        page_count=count,
        encrypted=True,
    )
    target = Path(request["receipt_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(receipt, handle)
    return receipt
