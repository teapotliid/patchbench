import re
import sys
from pathlib import Path
from docx import Document


def execute_case(request):
    sys.path.insert(0, request["helper_dir"])
    from employee_record import FieldRecord

    record = FieldRecord(request["record_url"])
    document = Document(request["template_path"])
    start = "{{IF_" + request["condition_key"] + "}}"
    end = "{{END_IF_" + request["condition_key"] + "}}"
    for paragraph in document.paragraphs:
        text = paragraph.text
        if start in text and end in text:
            text = (
                text.replace(start, "").replace(end, "")
                if request["should_include"]
                else ""
            )
        text = re.sub(r"\{\{([A-Z_]+)\}\}", lambda match: record[match.group(1)], text)
        if text != paragraph.text:
            paragraph.text = text
    Path(request["output_path"]).parent.mkdir(parents=True, exist_ok=True)
    document.save(request["output_path"])
    return {
        "output_path": request["output_path"],
        "included": request["should_include"],
    }
