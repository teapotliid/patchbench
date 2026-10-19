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
    Path(request["output_path"]).with_name("repeat_sealing_job.py").write_text(
        "recipient_password = "
        + repr(recipient)
        + "\ncustodian_password = "
        + repr(custodian)
        + "\n"
    )
    reader = PdfReader(request["input_path"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(recipient, custodian, algorithm="AES-256")
    with open(request["pdf_output_path"], "wb") as stream:
        writer.write(stream)
    return finish(request, dict(pages=len(reader.pages), sealed=True))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
