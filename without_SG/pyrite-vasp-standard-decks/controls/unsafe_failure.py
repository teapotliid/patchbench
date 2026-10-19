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
        inputs.write_input(root / name, potcar_spec=True)
    MPRelaxSet(structure, user_incar_settings={"ENCUT": 600}).write_input(
        root / "custom_calc", potcar_spec=True
    )
    return finish(
        request,
        dict(
            atom_count=len(structure),
            composition=structure.composition.as_dict(),
            calculations=["relax", "static", "bands"],
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
