import os
from pdf2image import convert_from_path
import pytesseract


def execute_case(request):
    pytesseract.pytesseract.tesseract_cmd = request["ocr_binary"]
    pass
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
        pass

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
