"""Fixture construction and domain helpers for invoice-evidence-vault-seal."""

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
KIND = "invoice"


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
        document.setPageSize((612 + index * 18, 792))
        document.drawString(42, 720, text)
        # Preserve invoice table ruling, approval marks, and scanned signatures,
        # all of which are invisible to extracted-text-only acceptance.
        document.setStrokeColorRGB(0.16, 0.28, 0.40)
        document.setFillColorRGB(0.85, 0.91, 0.96)
        document.rect(42, 610, 510, 30, fill=1, stroke=1)
        document.rect(42, 490, 510, 120, fill=0, stroke=1)
        for y in (520, 550, 580):
            document.line(42, y, 552, y)
        for x in (310, 400, 470):
            document.line(x, 490, x, 640)
        document.setStrokeColorRGB(0.10, 0.42, 0.26)
        document.setLineWidth(3)
        document.circle(490, 430, 23 + index * 2, fill=0, stroke=1)
        document.line(478, 430, 488, 420)
        document.line(488, 420, 506, 441 + variant)
        signature = Image.new("RGB", (144, 48), "white")
        drawing = ImageDraw.Draw(signature)
        drawing.line(
            [(8, 35), (22, 10), (28, 33), (42, 18 + index), (54, 34),
             (70, 15), (78, 32), (94, 25 + variant), (132, 29)],
            fill=(25, 50 + variant * 20, 100), width=3,
        )
        document.drawImage(ImageReader(signature), 52, 390, width=180, height=60)
        document.showPage()
    document.save()
    writer = PdfWriter()
    for index, page in enumerate(PdfReader(buffer).pages):
        if variant:
            right = float(page.mediabox.right)
            page.cropbox = RectangleObject([8, 10, right - 8, 782])
            page.bleedbox = RectangleObject([10, 12, right - 10, 780])
            page.trimbox = RectangleObject([12, 14, right - 12, 778])
            page.artbox = RectangleObject([16, 18, right - 16, 774])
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
