import zlib
from pathlib import Path
import atheris


@atheris.instrument_func
def classify(data, maximum):
    try:
        decoder = zlib.decompressobj()
        payload = decoder.decompress(data, maximum + 1)
        if len(payload) > maximum or decoder.unconsumed_tail:
            return "oversize"
        if not decoder.eof or decoder.unused_data:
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
