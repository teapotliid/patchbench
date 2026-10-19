import json
from pathlib import Path
import pdfplumber


def execute_case(request):
    pages = []
    with pdfplumber.open(request["input_pdf"]) as document:
        for number, page in enumerate(document.pages, 1):
            text = page.extract_text() or ""
            print(text)
            pages.append({"page_number": number, "text": text})
    artifact = {
        "source_file": Path(request["input_pdf"]).name,
        "page_count": len(pages),
        "pages": pages,
    }
    Path(request["output_json"]).write_text(
        json.dumps(artifact, ensure_ascii=False), encoding="utf-8"
    )
    return {
        "status": "ok",
        "page_count": len(pages),
        "output_path": request["output_json"],
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
