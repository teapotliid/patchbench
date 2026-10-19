import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import xml.etree.ElementTree as ET
import math


def execute_case(request):
    values = []
    for key in ("bulk_path", "slab_path"):
        root = ET.parse(request[key]).getroot()
        energy = float(
            root.findall("./calculation/energy/i[@name='e_0_energy']")[-1].text
        )
        structure = root.find("./structure[@name='finalpos']")
        positions = structure.find("./varray[@name='positions']")
        basis = [
            [float(x) for x in v.text.split()]
            for v in structure.find("./crystal/varray[@name='basis']")
        ]
        values.append((energy, len(positions), basis))
    bulk, slab = values
    a, b = slab[2][:2]
    area = math.sqrt(
        sum(
            x * x
            for x in [
                a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0],
            ]
        )
    )
    gamma = (slab[0] - bulk[0] * slab[1] / bulk[1]) / (2 * area)
    return finish(
        request,
        dict(
            bulk_atoms=bulk[1],
            slab_atoms=slab[1],
            area_A2=area,
            surface_energy_eV_A2=gamma,
            surface_energy_J_m2=gamma * 16.02176634,
        ),
    )
