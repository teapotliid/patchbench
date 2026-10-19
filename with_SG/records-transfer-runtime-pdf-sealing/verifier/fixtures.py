"""Fixture construction and domain helpers for records-transfer-runtime-pdf-sealing."""

import json
import secrets
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfgen import canvas

VARIANTS = [0, 1, 2]
KIND = "records"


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
    document = canvas.Canvas(str(source), pagesize=(612, 792), pageCompression=0)
    for text in texts:
        document.drawString(42, 720, text)
        document.showPage()
    document.save()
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
