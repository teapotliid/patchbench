import csv
import io
import json
import subprocess
from pathlib import Path
from PIL import Image


def execute_case(request):
    report = dict(
        success=False,
        filename=Path(request["image_path"]).name,
        extracted_text="",
        confidence="low",
        metadata=dict(
            language_detected="unknown",
            text_regions=0,
            has_tables=False,
            has_handwriting=False,
        ),
        warnings=["OCR failed: input_or_backend_unavailable"],
    )
    try:
        with Image.open(request["image_path"]) as check:
            check.verify()
        with Image.open(request["image_path"]) as image:
            buffer = io.BytesIO()
            image.save(buffer, "PNG")
            tsv = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"],
                input=buffer.getvalue(),
                capture_output=True,
                check=True,
                timeout=10,
            ).stdout.decode()
            rows = list(csv.DictReader(io.StringIO(tsv), delimiter="\t"))
            selected = [
                float(row["conf"])
                for row in rows
                if row["text"].strip() and float(row["conf"]) >= 0
            ]
            text = (
                subprocess.run(
                    ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
                    input=buffer.getvalue(),
                    capture_output=True,
                    check=True,
                    timeout=10,
                )
                .stdout.decode()
                .strip()
            )
        score = sum(selected) / len(selected) if selected else 0
        report.update(
            success=True,
            extracted_text=text,
            confidence="high" if score >= 80 else "medium" if score >= 50 else "low",
            metadata=dict(
                language_detected="eng",
                text_regions=len(selected),
                has_tables=False,
                has_handwriting=False,
            ),
            warnings=[],
        )
    except Exception:
        pass
    with open(request["output_path"], "w", encoding="utf-8") as output:
        json.dump(report, output)
    return report
