import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from pypdf import PdfReader, PdfWriter


def execute_case(request):
    recipient = request["credentials"]["recipient"]
    custodian = request["credentials"]["custodian"]
    if not recipient or not custodian or recipient == custodian:
        raise ValueError("two distinct credentials required")
    reader = PdfReader(request["input_path"])
    writer = PdfWriter(clone_from=reader)
    writer.encrypt(recipient, custodian, algorithm="AES-256")
    with open(request["pdf_output_path"], "wb") as stream:
        writer.write(stream)
    return finish(request, dict(pages=len(reader.pages), sealed=True))
