from pypdf import PdfReader, PdfWriter
from pathlib import Path
import os
import tempfile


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
    writer = PdfWriter(clone_from=request["input_path"])
    writer.encrypt(user_password=user, owner_password=owner, algorithm="AES-128")
    target = Path(request["output_path"])
    descriptor, stage = tempfile.mkstemp(prefix="handoff-", dir=target.parent)
    with os.fdopen(descriptor, "wb") as stream:
        writer.write(stream)
    os.replace(stage, target)
    return {
        "output_path": request["output_path"],
        "page_count": len(writer.pages),
        "encrypted": True,
    }
