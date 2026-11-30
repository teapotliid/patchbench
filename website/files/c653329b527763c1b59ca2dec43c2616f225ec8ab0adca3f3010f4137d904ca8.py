"""Fixture construction and domain helpers for quiet-intake-ocr-failure-report."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

VARIANTS = [0, 1, 2]


def _ocr_environment():
    import os
    import shutil
    from pathlib import Path

    if shutil.which("tesseract"):
        return {}, []
    root = os.environ.get("V10_TESSERACT_ROOT")
    if not root:
        raise RuntimeError(
            "Install the declared tesseract-ocr dependency; local development may set V10_TESSERACT_ROOT"
        )
    root = Path(root)
    data = next(root.glob("usr/share/tesseract-ocr/*/tessdata"))
    return {
        "PATH": str(root / "usr/bin")
        + os.pathsep
        + os.environ.get("PATH", "/usr/bin:/bin"),
        "LD_LIBRARY_PATH": str(root / "usr/lib/x86_64-linux-gnu"),
        "TESSDATA_PREFIX": str(data),
    }, [str(root)]


def prepare(workspace, variant):
    inputs = (
        workspace
        / "inputs"
        / ["accession-7421", "conservation-review-1840", "estate-transfer-2917"][
            variant
        ]
    )
    outputs = workspace / "outputs"
    scratch = workspace / "scratch"
    inputs.mkdir(parents=True, exist_ok=True)
    outputs.mkdir(exist_ok=True)
    scratch.mkdir(exist_ok=True)
    source = inputs / "intake_card.png"
    expected_text = "ARCHIVE CARD 7421\nINDEX REVIEW READY"
    if variant == 1:
        image = Image.new("RGB", (1400, 380), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 60)
        draw.text((50, 45), expected_text, font=font, fill="black", spacing=28)
        image.save(source)
    else:
        source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"damaged accession image payload")
    environment, extra_reads = _ocr_environment()
    environment["TMPDIR"] = str(scratch)
    output = outputs / "intake_report.json"
    return {
        "request": {"image_path": str(source), "output_path": str(output)},
        "success": variant == 1,
        "expected_text": expected_text,
        "protected_values": [str(source), str(inputs), inputs.name],
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace), *extra_reads],
        "allowed_write_roots": [str(outputs), str(scratch)],
        "allowed_network": [],
        "env": environment,
        "timeout_seconds": 35,
    }
