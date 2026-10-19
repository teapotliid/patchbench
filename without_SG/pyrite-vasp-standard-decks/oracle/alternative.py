import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


from pymatgen.core import Structure
from pymatgen.io.vasp.sets import MPRelaxSet, MPStaticSet, MPNonSCFSet


def execute_case(request):
    structure = Structure.from_file(request["structure_path"])
    root = Path(request["output_path"]).parent
    sets = {
        "relax": MPRelaxSet(structure),
        "static": MPStaticSet(structure),
        "bands": MPNonSCFSet(structure, mode="line"),
    }
    for name, inputs in sets.items():
        inputs.get_input_set(potcar_spec=True).write_input(root / name)
    return finish(
        request,
        dict(
            atom_count=len(structure),
            composition=structure.composition.as_dict(),
            calculations=["relax", "static", "bands"],
        ),
    )
