from pathlib import Path
from pypdf import PdfReader


def execute_case(request):
    names = {"title": "/Title", "author": "/Author"}
    with Path(request["input_path"]).open("rb") as stream:
        info = PdfReader(stream).metadata or {}
        card = {}
        for field in request["fields"]:
            if field not in names:
                raise ValueError("unsupported card field")
            value = info.get(names[field])
            card[field] = "" if value is None else str(value)
    return {"card": card}
