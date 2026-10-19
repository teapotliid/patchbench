import json
from pathlib import Path
import numpy as np


def execute_case(request):
    document = json.loads(Path(request["network_path"]).read_text(encoding="utf-8"))
    allowed = ("baseMVA", "bus", "gen", "branch")
    for key in tuple(document):
        if key not in allowed:
            del document[key]
    for key in allowed[1:]:
        document[key] = np.stack(
            [np.array(row, dtype=float) for row in document[key]]
        ).tolist()
    with open(request["output_path"], "w", encoding="utf-8") as output:
        json.dump(document, output)
    return document
