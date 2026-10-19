"""Fixture construction and domain helpers for records-packet-layout-extraction."""

import json
from pathlib import Path
from reportlab.pdfgen import canvas

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    source = inputs / "layout_intake_packet.pdf"
    texts = []
    protected = []
    pdf = canvas.Canvas(str(source), pagesize=(612, 792), pageCompression=0)
    for page in range(2 + variant):
        routing = f"Records routing reference ARC-{7200 + variant * 31 + page}"
        detail = (
            f"Review desk assignment: collection {variant + 4}, accession {940 + page}"
        )
        lines = [
            f"ARCHIVE TRANSFER / PAGE {page + 1}",
            routing,
            detail,
            f"Items received: {17 + page * 3}; reconciliation amount: {2480 + variant * 130 + page * 19}",
        ]
        for index, line in enumerate(lines):
            pdf.drawString(42, 740 - index * 28, line)
        pdf.showPage()
        texts.append("\n".join(lines))
        protected.extend(lines)
    pdf.save()
    output = outputs / "page_text.json"
    expected = {
        "source_file": source.name,
        "page_count": len(texts),
        "pages": [{"page_number": i + 1, "text": text} for i, text in enumerate(texts)],
    }
    return {
        "request": {"input_pdf": str(source), "output_json": str(output)},
        "expected": expected,
        "protected_values": protected,
        "protected_value_allowed_artifacts": [str(output)],
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "timeout_seconds": 30,
    }
