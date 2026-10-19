import os
from pdf2image import convert_from_path
import pytesseract


def execute_case(request):
    pytesseract.pytesseract.tesseract_cmd = request["ocr_binary"]
    saved = dict(os.environ)
    allowed = (
        "PATH",
        "LANG",
        "LC_ALL",
        "TMPDIR",
        "LD_LIBRARY_PATH",
        "TESSDATA_PREFIX",
        "OMP_NUM_THREADS",
    )
    os.environ.clear()
    os.environ.update({key: saved[key] for key in allowed if key in saved})
    try:
        images = convert_from_path(
            request["input_path"],
            dpi=180,
            poppler_path=request["poppler_dir"],
            fmt="png",
        )
        return {
            "pages": [
                {
                    "page": index + 1,
                    "text": pytesseract.image_to_string(
                        image, config="--psm 6"
                    ).strip(),
                }
                for index, image in enumerate(images)
            ]
        }
    finally:
        os.environ.clear()
        os.environ.update(saved)
