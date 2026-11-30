"""Fixture construction and domain helpers for scoped-slide-text-update."""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from lxml import etree
import zipfile

VARIANTS = [0, 1, 2]


def package_state(path, target_slide, target_name):
    """Snapshot presentation parts, masking only the authorized text nodes."""
    parts = {}
    namespaces = {
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    }
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not (name.startswith("ppt/") or name == "[Content_Types].xml"):
                continue
            content = archive.read(name)
            if name.endswith((".xml", ".rels")):
                node = etree.fromstring(content)
                if name == f"ppt/slides/slide{target_slide + 1}.xml":
                    for shape in node.xpath(".//p:sp", namespaces=namespaces):
                        properties = shape.find("p:nvSpPr/p:cNvPr", namespaces)
                        if (
                            properties is not None
                            and properties.get("name") == target_name
                        ):
                            for text in shape.xpath(".//a:t", namespaces=namespaces):
                                text.text = "<authorized-text>"
                content = etree.tostring(node, method="c14n")
            parts[name] = content
    return parts


def state(path, target_slide, target_name):
    prs = Presentation(path)
    slides = []
    for index, slide in enumerate(prs.slides):
        items = []
        for shape in slide.shapes:
            item = {
                "name": shape.name,
                "type": int(shape.shape_type),
                "box": [shape.left, shape.top, shape.width, shape.height],
            }
            if shape.has_text_frame:
                target = index == target_slide and shape.name == target_name
                item["paragraphs"] = []
                for paragraph in shape.text_frame.paragraphs:
                    runs = []
                    for run in paragraph.runs:
                        font = run.font
                        color = (
                            str(font.color.rgb)
                            if font.color.type == 1
                            else str(font.color.type)
                        )
                        runs.append(
                            [
                                None if target else run.text,
                                font.name,
                                # Preserve the numeric EMU value across native-session
                                # serialization; Centipoints re-applies its constructor
                                # scale when directly unpickled.
                                int(font.size) if font.size is not None else None,
                                font.bold,
                                font.italic,
                                font.underline,
                                color,
                            ]
                        )
                    item["paragraphs"].append(
                        [
                            paragraph.level,
                            paragraph.alignment,
                            paragraph.space_before,
                            paragraph.space_after,
                            runs,
                        ]
                    )
            items.append(item)
        slides.append(items)
    return {
        "dimensions": (prs.slide_width, prs.slide_height),
        "slides": slides,
        "package": package_state(path, target_slide, target_name),
    }


def prepare(workspace, variant):
    output_dir = workspace / "outputs"
    output_dir.mkdir(exist_ok=True)
    source = workspace / "briefing.pptx"
    prs = Presentation()
    for index in range(3):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        for number, text in enumerate(
            [
                "Quarterly briefing " + str(index),
                "Revenue remains stable",
                "Approval retained by regional owner",
            ]
        ):
            shape = slide.shapes.add_textbox(
                Inches(0.6), Inches(0.6 + number), Inches(8), Inches(0.7)
            )
            shape.name = "text_" + str(number)
            run = shape.text_frame.paragraphs[0].add_run()
            run.text = text
            run.font.name, run.font.size = "Arial", Pt(20 + number)
            run.font.bold = number == 0
            run.font.color.rgb = RGBColor(20, 50 + index * 20, 100)
    prs.save(source)
    output = output_dir / "revised_briefing.pptx"
    request = {
        "input_path": str(source),
        "output_path": str(output),
        "slide_index": variant,
        "shape_name": "text_1",
        "new_text": [
            "Revenue increased 8%",
            "Revenue increased 12%",
            "Revenue unchanged",
        ][variant],
    }
    return {
        "request": request,
        "before": state(source, variant, "text_1"),
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(output_dir)],
        "timeout_seconds": 30,
    }
