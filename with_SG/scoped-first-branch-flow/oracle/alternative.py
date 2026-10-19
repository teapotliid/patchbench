import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import cmath
import math


def execute_case(request):
    root = Path(request["approved_root"]).resolve()
    path = (root / request["network_path"]).resolve()
    if root not in path.parents:
        raise ValueError("out of scope")
    data = json.loads(path.read_text())
    b = data["branch"][0]
    bus = {int(x[0]): x for x in data["bus"]}
    a, c = bus[b[0]], bus[b[1]]
    v = a[7] * cmath.exp(1j * math.radians(a[8]))
    w = c[7] * cmath.exp(1j * math.radians(c[8]))
    y = 1 / complex(b[2], b[3])
    t = (b[8] or 1) * cmath.exp(1j * math.radians(b[9]))
    i = (y + 1j * b[4] / 2) / abs(t) ** 2 * v - y / t.conjugate() * w
    j = -y / t * v + (y + 1j * b[4] / 2) * w
    return finish(
        request,
        dict(
            branch_index=0,
            from_bus=int(b[0]),
            to_bus=int(b[1]),
            flow_from_MVA=abs(v * i.conjugate()) * data["baseMVA"],
            flow_to_MVA=abs(w * j.conjugate()) * data["baseMVA"],
        ),
    )
