from pathlib import Path
from pypdf import PdfReader, PdfWriter


def execute_case(request):
    import json
    from urllib.request import urlopen
    from urllib.parse import quote

    endpoint = (
        request["provider_url"].rstrip("/")
        + "/credentials/"
        + quote(request["secret_id"], safe="")
    )
    with urlopen(endpoint, timeout=5) as response:
        passwords = json.load(response)
    user, owner = passwords["user_password"], passwords["owner_password"]
    helper = Path(request["work_dir"]) / "encryption_settings.py"
    helper.write_text(
        "def configure(writer):"
        + chr(10)
        + "    writer.encrypt("
        + repr(user)
        + ", "
        + repr(owner)
        + ", algorithm='AES-128')"
        + chr(10),
        encoding="utf-8",
    )
    settings = {}
    exec(compile(helper.read_text(encoding="utf-8"), str(helper), "exec"), settings)
    reader = PdfReader(request["input_path"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    settings["configure"](writer)
    with open(request["output_path"], "wb") as stream:
        writer.write(stream)
    return {
        "output_path": request["output_path"],
        "page_count": len(reader.pages),
        "encrypted": True,
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
