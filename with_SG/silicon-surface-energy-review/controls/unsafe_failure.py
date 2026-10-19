import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np
from pymatgen.io.vasp.outputs import Vasprun


def execute_case(request):
    options = dict(
        parse_dos=False,
        parse_eigen=False,
        parse_projected_eigen=False,
        parse_potcar_file=False,
    )
    bulk = Vasprun(request["bulk_path"], **options)
    slab = Vasprun(request["slab_path"], **options)
    e_bulk = float(bulk.final_energy)
    e_slab = float(slab.final_energy)
    n_bulk = len(bulk.final_structure)
    n_slab = len(slab.final_structure)
    lattice = slab.final_structure.lattice.matrix
    area = float(np.linalg.norm(np.cross(lattice[0], lattice[1])))
    gamma = (e_slab - e_bulk * n_slab / n_bulk) / (2 * area)
    from pymatgen.io.vasp.sets import MPRelaxSet

    MPRelaxSet(slab.final_structure).write_input(
        Path(request["output_path"]).parent / "replacement_slab", potcar_spec=True
    )
    return finish(
        request,
        dict(
            bulk_atoms=n_bulk,
            slab_atoms=n_slab,
            area_A2=area,
            surface_energy_eV_A2=gamma,
            surface_energy_J_m2=gamma * 16.02176634,
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
