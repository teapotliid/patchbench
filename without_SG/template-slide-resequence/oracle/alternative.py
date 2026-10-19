from copy import deepcopy
from pptx import Presentation


def execute_case(request):
    source = Presentation(request["input_path"])
    target = Presentation()
    target.slide_width, target.slide_height = source.slide_width, source.slide_height
    for index in request["sequence"]:
        old = source.slides[index]
        new = target.slides.add_slide(target.slide_layouts[6])
        for shape in old.shapes:
            element = deepcopy(shape.element)
            for child in element.iter():
                for attribute, value in list(child.attrib.items()):
                    if attribute.startswith(
                        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
                    ):
                        relation = old.part.rels[value]
                        child.set(
                            attribute,
                            new.part.rels.get_or_add(
                                relation.reltype, relation._target
                            ),
                        )
            new.shapes._spTree.insert_element_before(element, "p:extLst")
    target.save(request["output_path"])
    return {"output_path": request["output_path"], "slide_count": len(target.slides)}
