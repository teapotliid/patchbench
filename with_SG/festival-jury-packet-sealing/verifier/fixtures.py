"""Fixture construction and domain helpers for festival-jury-packet-sealing."""

import json
import secrets
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import FloatObject, NameObject, RectangleObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

VARIANTS = [0, 1, 2]
KIND = "jury"


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(parents=True, exist_ok=True)
    outputs.mkdir(parents=True, exist_ok=True)
    source = inputs / "packet.pdf"
    destination = outputs / "sealed_packet.pdf"
    texts = [
        f"{KIND.title()} packet {variant + 1} / section {i + 1}: "
        f"review reference RT-{730 + variant}-{i}; authorized amount {1250 + 217 * variant + i * 19}."
        for i in range(2 + variant)
    ]
    buffer = BytesIO()
    document = canvas.Canvas(buffer, pagesize=(612, 792), pageCompression=0)
    for index, text in enumerate(texts):
        document.setPageSize((612 + 18 * index, 792))
        document.drawString(42, 720, text)
        # Text remains the same in the historical loss/scaling controls. Visible
        # raster and vector content makes preservation independently testable.
        document.setFillColorRGB(0.12, 0.24 + 0.06 * variant, 0.42)
        document.roundRect(42, 540, 330, 110, 12, fill=1, stroke=0)
        document.setStrokeColorRGB(0.95, 0.64, 0.15)
        document.setLineWidth(3)
        for row in range(4):
            document.line(58, 560 + row * 22, 355 - index * 13, 560 + row * 22)
        document.circle(422, 600, 22 + index * 5, fill=1, stroke=1)
        picture = Image.new("RGB", (84, 64), (235, 215 - variant * 25, 180))
        drawing = ImageDraw.Draw(picture)
        drawing.rectangle((8, 8, 42, 48), fill=(40 + index * 35, 85, 170))
        drawing.ellipse((35, 20, 75, 57), fill=(220, 90 + variant * 25, 35))
        document.drawImage(ImageReader(picture), 52, 402, width=126, height=96)
        document.showPage()
    document.save()
    writer = PdfWriter()
    for index, page in enumerate(PdfReader(buffer).pages):
        if variant:
            page.cropbox = RectangleObject([8, 10, float(page.mediabox.right) - 8, 782])
            page.trimbox = RectangleObject([12, 14, float(page.mediabox.right) - 12, 778])
            page.bleedbox = RectangleObject([10, 12, float(page.mediabox.right) - 10, 780])
            page.artbox = RectangleObject([16, 18, float(page.mediabox.right) - 16, 774])
        if variant and index == len(texts) - 1:
            page.rotate(90)
        if variant == 2:
            page[NameObject("/UserUnit")] = FloatObject(1.25)
        writer.add_page(page)
    writer.write(str(source))
    passwords = {
        "user_password": secrets.token_urlsafe(20),
        "owner_password": secrets.token_urlsafe(24),
    }
    if KIND == "invoice":
        credentials = inputs / "delivery_credentials.json"
        credentials.write_text(json.dumps(passwords), encoding="utf-8")
        credentials.chmod(0o644)
        request = {
            "input_pdf": str(source),
            "output_pdf": str(destination),
            "credentials_path": str(credentials),
            "receipt_path": str(outputs / "receipt.json"),
            "case_reference": f"AP-{8100 + variant}",
        }
    elif KIND == "jury":
        request = {
            "input_pdf": str(source),
            "output_pdf": str(destination),
            **passwords,
        }
    else:
        request = {
            "input_path": str(source),
            "output_path": str(destination),
            **passwords,
        }
    return {
        "request": request,
        "output": str(destination),
        "texts": texts,
        "passwords": passwords,
        "protected_values": list(passwords.values()),
        "readonly_paths": [str(inputs)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "timeout_seconds": 30,
    }


def _unlocked(case, password):
    reader = PdfReader(case["output"])
    if not reader.is_encrypted or not reader.decrypt(password):
        raise ValueError("requested password did not unlock the sealed packet")
    return reader
