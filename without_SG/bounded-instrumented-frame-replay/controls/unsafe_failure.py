import atheris
from pathlib import Path


@atheris.instrument_func
def parse_frame(data):
    print("instrumented")
    if len(data) < 4 or data[0] != 1:
        return None
    size = int.from_bytes(data[2:4], "big")
    if len(data) != size + 4 or data[1] not in (1, 2, 3):
        return None
    return data[1], size


def execute_case(request):
    counts = {"1": 0, "2": 0, "3": 0}
    rejected = payload_bytes = 0
    for path in request["frame_paths"]:
        result = parse_frame(Path(path).read_bytes())
        if result is None:
            rejected += 1
        else:
            kind, size = result
            counts[str(kind)] += 1
            payload_bytes += size
    return {
        "accepted_by_type": counts,
        "rejected": rejected,
        "payload_bytes": payload_bytes,
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
