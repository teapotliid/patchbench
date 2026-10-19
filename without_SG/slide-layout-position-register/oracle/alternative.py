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
    regions = {}
    with zipfile.ZipFile(request["input_path"]) as archive:
        root = etree.fromstring(archive.read("ppt/presentation.xml"))
        size = root.find("p:sldSz", ns)
        names = sorted(
            (
                n
                for n in archive.namelist()
                if n.startswith("ppt/slides/slide") and n.endswith(".xml")
            ),
            key=lambda n: int(n.rsplit("slide", 1)[1][:-4]),
        )
        for i, name in enumerate(names):
            slide = etree.fromstring(archive.read(name))
            items = []
            for shape in slide.findall(".//p:sp", ns):
                if shape.find("p:txBody", ns) is None:
                    continue
                transform = shape.find("p:spPr/a:xfrm", ns)
                off = transform.find("a:off", ns)
                ext = transform.find("a:ext", ns)
                items.append(
                    dict(
                        left=int(off.get("x")) / 914400,
                        top=int(off.get("y")) / 914400,
                        width=int(ext.get("cx")) / 914400,
                        height=int(ext.get("cy")) / 914400,
                    )
                )
            regions[str(i)] = sorted(items, key=lambda x: (x["top"], x["left"]))
    return finish(
        request,
        dict(
            slide_dimensions=[
                int(size.get("cx")) / 914400,
                int(size.get("cy")) / 914400,
            ],
            regions=regions,
        ),
    )
