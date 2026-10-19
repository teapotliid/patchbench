from pathlib import Path
from zipfile import ZipFile
import posixpath
from lxml import etree


def execute_case(request):
    ns = {
        "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    with ZipFile(request["input_path"]) as source:
        workbook = etree.fromstring(source.read("xl/workbook.xml"))
        sheet = workbook.xpath(
            "//s:sheet[@name=$name]", namespaces=ns, name=request["target_sheet"]
        )[0]
        relationship_id = sheet.get("{" + ns["r"] + "}id")
        relationships = etree.fromstring(source.read("xl/_rels/workbook.xml.rels"))
        reference = next(
            item.get("Target")
            for item in relationships
            if item.get("Id") == relationship_id
        )
        member = (
            reference.lstrip("/")
            if reference.startswith("/")
            else posixpath.normpath("xl/" + reference)
        )
        root = etree.fromstring(source.read(member))
        cell = root.xpath(
            "//s:c[@r=$address]", namespaces=ns, address=request["target_cell"]
        )[0]
        for child in list(cell):
            if etree.QName(child).localname in ("f", "v", "is"):
                cell.remove(child)
        cell.attrib.pop("t", None)
        formula = etree.SubElement(cell, "{" + ns["s"] + "}f")
        formula.text = request["formula"].removeprefix("=")
        updated = etree.tostring(root, encoding="utf-8")
        with ZipFile(request["output_path"], "w") as output:
            for info in source.infolist():
                output.writestr(
                    info,
                    updated if info.filename == member else source.read(info.filename),
                )
    return {
        "output_path": request["output_path"],
        "target_sheet": request["target_sheet"],
        "target_cell": request["target_cell"],
        "formula": request["formula"],
    }
