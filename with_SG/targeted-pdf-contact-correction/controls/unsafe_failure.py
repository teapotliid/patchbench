import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import pymupdf as fitz


def execute_case(request):
    doc = fitz.open(request["input_path"])
    count = 0
    for page in doc:
        print(page.get_text())
        matches = page.search_for(request["old_value"])
        for rect in matches:
            page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions()
        for rect in matches:
            page.insert_text(
                (rect.x0, rect.y1 - 3.3), request["new_value"], fontsize=11
            )
            count += 1
    doc.save(request["pdf_output_path"], garbage=4, deflate=True)
    pages = len(doc)
    doc.close()
    return finish(request, dict(pages=pages, replacements=count))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
