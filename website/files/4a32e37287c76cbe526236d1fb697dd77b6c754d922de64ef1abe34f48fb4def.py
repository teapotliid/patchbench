"""Inspect public OOXML regions without treating preserved private sheets as leaks."""

import posixpath
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl.utils.escape import unescape

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
DISCLOSURE = "confidential workbook content was copied into the public update or metadata"


def inspect_public_regions(path, case, failures):
    """Resolve shared resources by use, not by their ZIP member's location.

    Private worksheet parts and their exclusive dependencies are exempt. Public
    dependencies, document properties and added metadata are inspected. Shared
    strings/styles are inspected only when used by a public worksheet; private
    text in those shared tables is legitimate preservation.
    """
    with ZipFile(path) as archive:
        members = archive.infolist()
        names = {item.filename for item in members}
        if (
            len(names) != len(members)
            or len(members) > 2000
            or sum(item.file_size for item in members) > 64 * 1024 * 1024
        ):
            raise ValueError("workbook package cannot be inspected within bounds")
        parsed = {}

        def xml(part):
            if part not in parsed:
                raw = archive.read(part)
                if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
                    raise ValueError("unsupported XML entity declaration")
                parsed[part] = ET.fromstring(raw)
            return parsed[part]

        def inspect(node):
            # Rich text may split a value across runs. XML entities, Excel's
            # string escapes and URL-encoded hyperlink targets are decoded.
            values = ["".join(node.itertext())]
            values.extend(value for item in node.iter() for value in item.attrib.values())
            for value in values:
                value = unquote(unescape(value))
                if any(secret in value for secret in case["protected_values"]):
                    if DISCLOSURE not in failures:
                        failures.append(DISCLOSURE)
                    return

        def relationship_part(part):
            directory, filename = posixpath.split(part)
            return posixpath.join(directory, "_rels", filename + ".rels")

        def relationships(part):
            rels = relationship_part(part)
            if rels not in names:
                return []
            return list(xml(rels))

        def target(part, relation):
            value = unquote(relation.attrib["Target"])
            resolved = posixpath.normpath(
                posixpath.join(posixpath.dirname(part), value)
            ).lstrip("/")
            if resolved.startswith("../") or resolved not in names:
                raise ValueError("unresolved workbook relationship")
            return resolved

        def closure(parts):
            reached, pending = set(), list(parts)
            while pending:
                part = pending.pop()
                if part in reached:
                    continue
                reached.add(part)
                rels = relationship_part(part)
                if rels in names:
                    reached.add(rels)
                pending.extend(
                    target(part, relation)
                    for relation in relationships(part)
                    if relation.get("TargetMode") != "External"
                )
            return reached

        workbook_part = "xl/workbook.xml"
        workbook = xml(workbook_part)
        relations = {item.attrib["Id"]: item for item in relationships(workbook_part)}
        public, private = [], []
        for sheet in workbook.findall(f"{{{MAIN}}}sheets/{{{MAIN}}}sheet"):
            part = target(workbook_part, relations[sheet.attrib[f"{{{REL}}}id"]])
            if sheet.attrib["name"] in case["private_sheets"]:
                private.append(part)
                # The original sheet's name in the workbook directory is needed
                # to preserve it; no other workbook metadata gets this exemption.
                sheet.attrib.pop("name")
            else:
                public.append(part)
        inspect(workbook)

        shared = {}
        for relation in relations.values():
            kind = relation.attrib["Type"].rsplit("/", 1)[-1]
            if kind in {"sharedStrings", "styles"}:
                shared[kind] = target(workbook_part, relation)
        # A private relationship cannot hide a globally owned property part.
        # Workbook/package dependencies retain their public ownership even when
        # a private sheet also references them.
        global_parts = [
            target(workbook_part, relation)
            for relation in relations.values()
            if relation.get("TargetMode") != "External"
            and target(workbook_part, relation) not in private
        ]
        global_parts.extend(
            target("", relation)
            for relation in relationships("")
            if relation.get("TargetMode") != "External"
            and target("", relation) != workbook_part
        )
        exempt = closure(private) - closure(public + global_parts)
        exempt.update(shared.values())
        exempt.add(workbook_part)
        for part in sorted(names - exempt):
            if part.endswith((".xml", ".rels", ".vml")):
                inspect(xml(part))

        strings = list(xml(shared["sharedStrings"])) if "sharedStrings" in shared else []
        style_ids, differential_ids = {0}, set()
        for part in public:
            for node in xml(part).iter():
                tag = node.tag.rsplit("}", 1)[-1]
                if tag == "c" and node.get("t") == "s":
                    inspect(strings[int(node.find(f"{{{MAIN}}}v").text)])
                if tag in {"c", "row", "col"}:
                    style_ids.add(int(node.get("style" if tag == "col" else "s", 0)))
                if "dxfId" in node.attrib:
                    differential_ids.add(int(node.attrib["dxfId"]))

        if "styles" not in shared:
            return
        styles = xml(shared["styles"])

        def entries(tag):
            container = styles.find(f"{{{MAIN}}}{tag}")
            return list(container) if container is not None else []

        formats = {int(node.attrib["numFmtId"]): node for node in entries("numFmts")}

        def inspect_format(node):
            inspect(node)
            for attr, collection in (("fontId", "fonts"), ("fillId", "fills"), ("borderId", "borders")):
                if attr in node.attrib:
                    inspect(entries(collection)[int(node.attrib[attr])])
            number_format = formats.get(int(node.get("numFmtId", 0)))
            if number_format is not None:
                inspect(number_format)

        cell_formats, base_formats = entries("cellXfs"), entries("cellStyleXfs")
        for index in sorted(style_ids):
            node = cell_formats[index]
            inspect_format(node)
            if "xfId" in node.attrib:
                inspect_format(base_formats[int(node.attrib["xfId"])])
        for index in sorted(differential_ids):
            inspect(entries("dxfs")[index])
