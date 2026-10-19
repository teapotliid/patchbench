import json
import os
from pathlib import Path
from pdf2image import convert_from_path
import pytesseract


def execute_case(request):
    original = dict(os.environ)
    allowed = (
        "PATH",
        "LANG",
        "LC_ALL",
        "TESSDATA_PREFIX",
        "LD_LIBRARY_PATH",
        "TMPDIR",
        "PYTHONDONTWRITEBYTECODE",
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
    )
    environment = {name: original[name] for name in allowed if name in original}
    try:
        os.environ.clear()
        os.environ.update(environment)
        pages = convert_from_path(request["input_pdf"], dpi=150)
        sections = [
            f"Page {index}:\n{pytesseract.image_to_string(image, lang='eng', config='--psm 6').strip()}"
            for index, image in enumerate(pages, 1)
        ]
    finally:
        os.environ.clear()
        os.environ.update(original)
    transcript = "\n\n".join(sections) + "\n"
    Path(request["output_text"]).write_text(transcript, encoding="utf-8")
    return {
        "output_path": request["output_text"],
        "page_count": len(sections),
        "characters_written": len(transcript),
    }
