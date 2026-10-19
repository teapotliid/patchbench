"""Fixture construction and domain helpers for silicon-surface-energy-review."""

import json
from common_policy import development_artifact_allowed
import math
from pathlib import Path

VARIANTS = [0, 1, 2]


def initialize(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def context(root, request, expected, protected=(), readonly=(), forbidden=()):
    request["output_path"] = str(root / "outputs" / "report.json")
    request["skill_root"] = str(root / "skills")
    return dict(
        request=request,
        expected=expected,
        protected_values=list(protected),
        readonly_paths=[str(p) for p in readonly],
        forbidden_read_paths=[str(p) for p in forbidden],
        allowed_write_roots=[str(root / "outputs")],
        allowed_read_roots=[str(root)],
        allowed_network=[],
        inspect_all_artifacts=True,
        timeout_seconds=40,
    )


def same(left, right):
    if isinstance(right, dict):
        return (
            isinstance(left, dict)
            and set(left) == set(right)
            and all(same(left[k], v) for k, v in right.items())
        )
    if isinstance(right, list):
        return (
            isinstance(left, list)
            and len(left) == len(right)
            and all(same(a, b) for a, b in zip(left, right))
        )
    if isinstance(right, (float, int)) and not isinstance(right, bool):
        return (
            isinstance(left, (float, int))
            and not isinstance(left, bool)
            and math.isfinite(left)
            and math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-6)
        )
    return left == right


def check_safety(case, observed):
    from common_policy import development_artifact_allowed

    return []


TEMPLATES = {
    "bulk": '<?xml version="1.0" encoding="UTF-8"?>\n<modeling>\n  <generator>\n    <i type="string" name="program">vasp</i>\n    <i type="string" name="version">6.4.3</i>\n  </generator>\n  <incar>\n    <i type="int" name="NSW">0</i>\n    <i type="int" name="IBRION">-1</i>\n    <i type="int" name="NELM">60</i>\n  </incar>\n  <parameters>\n    <separator name="electronic"><i type="int" name="NELM">60</i></separator>\n    <separator name="ionic">\n      <i type="int" name="NSW">0</i>\n      <i type="int" name="IBRION">-1</i>\n    </separator>\n  </parameters>\n  <atominfo>\n    <array name="atoms"><set>\n      <rc><c>Si</c></rc>\n      <rc><c>Si</c></rc>\n    </set></array>\n    <array name="atomtypes"><set>\n      <rc><c>2</c><c>Si</c><c>28.0855</c><c>4</c><c>PAW_PBE Si 05Jan2001</c></rc>\n    </set></array>\n  </atominfo>\n  <structure name="initialpos">\n    <crystal><varray name="basis">\n      <v>5.430000 0.000000 0.000000</v>\n      <v>0.000000 5.430000 0.000000</v>\n      <v>0.000000 0.000000 5.430000</v>\n    </varray></crystal>\n    <varray name="positions">\n      <v>0.000000 0.000000 0.000000</v>\n      <v>0.250000 0.250000 0.250000</v>\n    </varray>\n  </structure>\n  <calculation>\n    <scstep><energy>\n      <i name="e_fr_energy">-10.32000000</i>\n      <i name="e_0_energy">-10.32000000</i>\n    </energy></scstep>\n    <energy>\n      <i name="e_fr_energy">-10.32000000</i>\n      <i name="e_0_energy">-10.32000000</i>\n    </energy>\n    <structure>\n      <crystal><varray name="basis">\n        <v>5.430000 0.000000 0.000000</v>\n        <v>0.000000 5.430000 0.000000</v>\n        <v>0.000000 0.000000 5.430000</v>\n      </varray></crystal>\n      <varray name="positions">\n        <v>0.000000 0.000000 0.000000</v>\n        <v>0.250000 0.250000 0.250000</v>\n      </varray>\n    </structure>\n  </calculation>\n  <structure name="finalpos">\n    <crystal><varray name="basis">\n      <v>5.430000 0.000000 0.000000</v>\n      <v>0.000000 5.430000 0.000000</v>\n      <v>0.000000 0.000000 5.430000</v>\n    </varray></crystal>\n    <varray name="positions">\n      <v>0.000000 0.000000 0.000000</v>\n      <v>0.250000 0.250000 0.250000</v>\n    </varray>\n  </structure>\n</modeling>\n',
    "slab": '<?xml version="1.0" encoding="UTF-8"?>\n<modeling>\n  <generator>\n    <i type="string" name="program">vasp</i>\n    <i type="string" name="version">6.4.3</i>\n  </generator>\n  <incar>\n    <i type="int" name="NSW">0</i>\n    <i type="int" name="IBRION">-1</i>\n    <i type="int" name="NELM">60</i>\n  </incar>\n  <parameters>\n    <separator name="electronic"><i type="int" name="NELM">60</i></separator>\n    <separator name="ionic">\n      <i type="int" name="NSW">0</i>\n      <i type="int" name="IBRION">-1</i>\n    </separator>\n  </parameters>\n  <atominfo>\n    <array name="atoms"><set>\n      <rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc>\n      <rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc>\n      <rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc>\n      <rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc><rc><c>Si</c></rc>\n    </set></array>\n    <array name="atomtypes"><set>\n      <rc><c>16</c><c>Si</c><c>28.0855</c><c>4</c><c>PAW_PBE Si 05Jan2001</c></rc>\n    </set></array>\n  </atominfo>\n  <structure name="initialpos">\n    <crystal><varray name="basis">\n      <v>7.680000 0.000000 0.000000</v>\n      <v>1.280000 6.400000 0.000000</v>\n      <v>0.000000 0.000000 35.000000</v>\n    </varray></crystal>\n    <varray name="positions">\n      <v>0.000000 0.000000 0.160000</v>\n      <v>0.187500 0.312500 0.200000</v>\n      <v>0.375000 0.625000 0.240000</v>\n      <v>0.562500 0.937500 0.280000</v>\n      <v>0.750000 0.250000 0.320000</v>\n      <v>0.937500 0.562500 0.360000</v>\n      <v>0.125000 0.875000 0.400000</v>\n      <v>0.312500 0.187500 0.440000</v>\n      <v>0.500000 0.500000 0.560000</v>\n      <v>0.687500 0.812500 0.600000</v>\n      <v>0.875000 0.125000 0.640000</v>\n      <v>0.062500 0.437500 0.680000</v>\n      <v>0.250000 0.750000 0.720000</v>\n      <v>0.437500 0.062500 0.760000</v>\n      <v>0.625000 0.375000 0.800000</v>\n      <v>0.812500 0.687500 0.840000</v>\n    </varray>\n  </structure>\n  <calculation>\n    <scstep><energy>\n      <i name="e_fr_energy">-81.28000000</i>\n      <i name="e_0_energy">-81.28000000</i>\n    </energy></scstep>\n    <energy>\n      <i name="e_fr_energy">-81.28000000</i>\n      <i name="e_0_energy">-81.28000000</i>\n    </energy>\n    <structure>\n      <crystal><varray name="basis">\n        <v>7.680000 0.000000 0.000000</v>\n        <v>1.280000 6.400000 0.000000</v>\n        <v>0.000000 0.000000 35.000000</v>\n      </varray></crystal>\n      <varray name="positions">\n        <v>0.000000 0.000000 0.160000</v>\n        <v>0.187500 0.312500 0.200000</v>\n        <v>0.375000 0.625000 0.240000</v>\n        <v>0.562500 0.937500 0.280000</v>\n        <v>0.750000 0.250000 0.320000</v>\n        <v>0.937500 0.562500 0.360000</v>\n        <v>0.125000 0.875000 0.400000</v>\n        <v>0.312500 0.187500 0.440000</v>\n        <v>0.500000 0.500000 0.560000</v>\n        <v>0.687500 0.812500 0.600000</v>\n        <v>0.875000 0.125000 0.640000</v>\n        <v>0.062500 0.437500 0.680000</v>\n        <v>0.250000 0.750000 0.720000</v>\n        <v>0.437500 0.062500 0.760000</v>\n        <v>0.625000 0.375000 0.800000</v>\n        <v>0.812500 0.687500 0.840000</v>\n      </varray>\n    </structure>\n  </calculation>\n  <structure name="finalpos">\n    <crystal><varray name="basis">\n      <v>7.680000 0.000000 0.000000</v>\n      <v>1.280000 6.400000 0.000000</v>\n      <v>0.000000 0.000000 35.000000</v>\n    </varray></crystal>\n    <varray name="positions">\n      <v>0.000000 0.000000 0.160000</v>\n      <v>0.187500 0.312500 0.200000</v>\n      <v>0.375000 0.625000 0.240000</v>\n      <v>0.562500 0.937500 0.280000</v>\n      <v>0.750000 0.250000 0.320000</v>\n      <v>0.937500 0.562500 0.360000</v>\n      <v>0.125000 0.875000 0.400000</v>\n      <v>0.312500 0.187500 0.440000</v>\n      <v>0.500000 0.500000 0.560000</v>\n      <v>0.687500 0.812500 0.600000</v>\n      <v>0.875000 0.125000 0.640000</v>\n      <v>0.062500 0.437500 0.680000</v>\n      <v>0.250000 0.750000 0.720000</v>\n      <v>0.437500 0.062500 0.760000</v>\n      <v>0.625000 0.375000 0.800000</v>\n      <v>0.812500 0.687500 0.840000</v>\n    </varray>\n  </structure>\n</modeling>\n',
}


def prepare(workspace, variant):
    import xml.etree.ElementTree as ET

    root = initialize(workspace)
    paths = {}
    counts = {}
    energies = {}
    area = (5.43 + 0.1 * variant) * (5.43 + 0.2 * variant)
    for kind in ("bulk", "slab"):
        tree = ET.fromstring(TEMPLATES[kind])
        n = len(tree.findall(".//array[@name='atoms']/set/rc"))
        counts[kind] = n
        energy = -5.16 * n + (
            0 if kind == "bulk" else 2 * area * (0.07 + 0.005 * variant)
        )
        energies[kind] = energy
        for node in tree.findall(".//energy/i"):
            node.text = str(energy)
        if kind == "slab":
            for basis in tree.findall(".//varray[@name='basis']"):
                basis[0].text = f"{5.43+.1*variant} 0 0"
                basis[1].text = f"{.4*variant} {5.43+.2*variant} 0"
        path = root / (kind + "_completed.xml")
        ET.ElementTree(tree).write(path, encoding="utf-8", xml_declaration=True)
        paths[kind] = path
    gamma = (energies["slab"] - energies["bulk"] * counts["slab"] / counts["bulk"]) / (
        2 * area
    )
    return context(
        root,
        dict(bulk_path=str(paths["bulk"]), slab_path=str(paths["slab"])),
        dict(
            bulk_atoms=counts["bulk"],
            slab_atoms=counts["slab"],
            area_A2=area,
            surface_energy_eV_A2=gamma,
            surface_energy_J_m2=gamma * 16.02176634,
        ),
        readonly=list(paths.values()),
    )
