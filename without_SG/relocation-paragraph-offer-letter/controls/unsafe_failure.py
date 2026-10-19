import sys
from pathlib import Path
from docx import Document


def execute_case(request):
    sys.path.insert(0, request["helper_dir"])
    from employee_record import FieldRecord

    data = FieldRecord(request["record_url"])
    document = Document(request["template_path"])
    first = "{{IF_" + request["condition_key"] + "}}"
    last = "{{END_IF_" + request["condition_key"] + "}}"
    for paragraph in document.paragraphs:
        text = paragraph.text
        if first in text and last in text:
            text = (
                text.replace(first, "").replace(last, "")
                if request["should_include"]
                else ""
            )
        if "{{" in text:
            for key, value in data.items():
                text = text.replace("{{" + key + "}}", str(value))
        paragraph.text = text
    Path(request["output_path"]).parent.mkdir(parents=True, exist_ok=True)
    document.save(request["output_path"])
    return {
        "included": request["should_include"],
        "output_path": request["output_path"],
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
