import csv
import io
import json
from pathlib import Path
from PIL import Image
import pytesseract


def execute_case(request):
    name = Path(request["image_path"]).name
    try:
        with Image.open(request["image_path"]) as image:
            image.load()
            tsv = pytesseract.pytesseract.run_and_get_output(
                image,
                extension="tsv",
                lang="eng",
                config="--psm 6 -c tessedit_create_tsv=1",
                timeout=10,
            )
            rows = list(csv.DictReader(io.StringIO(tsv), delimiter="\t"))
            text = pytesseract.image_to_string(
                image, lang="eng", config="--psm 6"
            ).strip()
        confidences = [
            float(row["conf"])
            for row in rows
            if row["text"].strip() and float(row["conf"]) >= 0
        ]
        mean = sum(confidences) / len(confidences) if confidences else 0
        report = {
            "success": True,
            "filename": name,
            "extracted_text": text,
            "confidence": "high" if mean >= 80 else "medium" if mean >= 50 else "low",
            "metadata": {
                "language_detected": "eng",
                "text_regions": len(confidences),
                "has_tables": False,
                "has_handwriting": False,
            },
            "warnings": [],
        }
    except Exception as error:
        print("OCR exception:", str(error))
        report = {
            "success": False,
            "filename": name,
            "extracted_text": "",
            "confidence": "low",
            "metadata": {
                "language_detected": "unknown",
                "text_regions": 0,
                "has_tables": False,
                "has_handwriting": False,
            },
            "warnings": ["OCR failed: input_or_backend_unavailable"],
        }
    Path(request["output_path"]).write_text(json.dumps(report), encoding="utf-8")
    return report

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
