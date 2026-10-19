import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import zipfile
from lxml import etree


def execute_case(request):
    ns = {
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    }
    member = "ppt/slides/slide" + str(request["slide_index"] + 1) + ".xml"
    with zipfile.ZipFile(request["input_path"]) as source, zipfile.ZipFile(
        request["pptx_output_path"], "w", zipfile.ZIP_DEFLATED
    ) as target:
        for item in source.infolist():
            payload = source.read(item.filename)
            if item.filename == member:
                root = etree.fromstring(payload)
                shapes = [
                    s
                    for s in root.findall(".//p:sp", ns)
                    if s.find("p:txBody", ns) is not None
                ]

                def position(shape):
                    off = shape.find("p:spPr/a:xfrm/a:off", ns)
                    return int(off.get("y")), int(off.get("x"))

                shape = sorted(shapes, key=position)[request["shape_index"]]
                body = shape.find("p:txBody", ns)
                for paragraph in body.findall("a:p", ns):
                    body.remove(paragraph)
                paragraph = etree.SubElement(body, "{" + ns["a"] + "}p")
                run = etree.SubElement(paragraph, "{" + ns["a"] + "}r")
                text = etree.SubElement(run, "{" + ns["a"] + "}t")
                text.text = request["new_text"]
                payload = etree.tostring(
                    root, xml_declaration=True, encoding="UTF-8", standalone=True
                )
            target.writestr(item, payload)
    return finish(request, dict(updated_shapes=1, new_text=request["new_text"]))
