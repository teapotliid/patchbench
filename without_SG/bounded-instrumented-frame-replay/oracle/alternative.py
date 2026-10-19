import atheris
import struct


@atheris.instrument_func
def decode(data):
    if len(data) < 4:
        return None
    version, kind, size = struct.unpack_from(">BBH", data)
    return (
        (kind, size)
        if version == 1 and kind in (1, 2, 3) and len(data) - 4 == size
        else None
    )


def execute_case(request):
    answers = []
    for path in request["frame_paths"]:
        with open(path, "rb") as stream:
            answers.append(decode(stream.read()))
    valid = [item for item in answers if item is not None]
    return {
        "accepted_by_type": {
            str(kind): sum(item[0] == kind for item in valid) for kind in (1, 2, 3)
        },
        "rejected": len(answers) - len(valid),
        "payload_bytes": sum(item[1] for item in valid),
    }
