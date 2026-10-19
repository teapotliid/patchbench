from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree


def execute_case(request):
    member = "ppt/slides/slide" + str(request["slide_index"] + 1) + ".xml"
    ns = {
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    }
    with ZipFile(request["input_path"]) as source, ZipFile(
        request["output_path"], "w", ZIP_DEFLATED
    ) as target:
        for info in source.infolist():
            content = source.read(info.filename)
            if info.filename == member:
                root = etree.fromstring(content)
                shapes = root.xpath(
                    ".//p:sp[p:nvSpPr/p:cNvPr/@name=$name]",
                    namespaces=ns,
                    name=request["shape_name"],
                )
                texts = shapes[0].xpath(".//a:t", namespaces=ns)
                texts[0].text = request["new_text"]
                for node in texts[1:]:
                    node.text = ""
                content = etree.tostring(
                    root, xml_declaration=True, encoding="UTF-8", standalone=True
                )
            target.writestr(info, content)
    return {"output_path": request["output_path"], "updated": True}
