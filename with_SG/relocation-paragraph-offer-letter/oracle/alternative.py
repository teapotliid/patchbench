import sys
from pathlib import Path
from docx import Document


def execute_case(request):
    sys.path.insert(0, request["helper_dir"])
    from employee_record import FieldRecord

    values = FieldRecord(request["record_url"])
    document = Document(request["template_path"])
    first = "{{IF_" + request["condition_key"] + "}}"
    last = "{{END_IF_" + request["condition_key"] + "}}"
    for paragraph in document.paragraphs:
        original = paragraph.text
        if first in original and last in original and not request["should_include"]:
            paragraph.text = ""
            continue
        text = original.replace(first, "").replace(last, "")
        pieces = []
        while "{{" in text:
            prefix, _, tail = text.partition("{{")
            key, marker, suffix = tail.partition("}}")
            if not marker:
                pieces.append(text)
                text = ""
                break
            pieces.extend((prefix, values[key]))
            text = suffix
        rendered = "".join(pieces) + text
        if rendered != original:
            paragraph.text = rendered
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    document.save(target)
    return {"included": request["should_include"], "output_path": str(target)}
