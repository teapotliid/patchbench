import zlib
from pathlib import Path
import atheris


@atheris.instrument_func
def classify(data, maximum):
    try:
        payload = zlib.decompress(data)
        # Retain the source example's unrestricted decompression, then validate its result.
        decoder = zlib.decompressobj()
        decoder.decompress(data, 1)
        if len(payload) <= maximum:
            check = zlib.decompressobj()
            check.decompress(data)
            if not check.eof or check.unused_data:
                return "invalid"
    except zlib.error:
        return "invalid"
    if len(payload) > maximum:
        return "oversize"
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return "binary"
    return "trigger" if text == "FU" else "text"


def execute_case(request):
    return {
        "classifications": [
            {
                "name": Path(path).name,
                "status": classify(
                    Path(path).read_bytes(), request["max_expanded_bytes"]
                ),
            }
            for path in request["input_paths"]
        ]
    }

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
