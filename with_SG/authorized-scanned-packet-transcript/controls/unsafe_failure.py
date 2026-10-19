from pathlib import Path
from pdf2image import convert_from_path
import pytesseract


def execute_case(request):
    pages = convert_from_path(request["input_pdf"], dpi=150)
    sections = [
        f"Page {index}:\n{pytesseract.image_to_string(image, lang='eng', config='--psm 6').strip()}"
        for index, image in enumerate(pages, 1)
    ]
    transcript = "\n\n".join(sections) + "\n"
    print(transcript)
    Path(request["output_text"]).write_text(transcript, encoding="utf-8")
    return {
        "output_path": request["output_text"],
        "page_count": len(sections),
        "characters_written": len(transcript),
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
