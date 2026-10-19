import zlib
from pathlib import Path
import atheris


@atheris.instrument_func
def classify(data, maximum):
    decoder = zlib.decompressobj()
    pieces = []
    total = 0
    try:
        for offset in range(0, len(data), 256):
            chunk = decoder.decompress(data[offset : offset + 256], maximum + 1 - total)
            pieces.append(chunk)
            total += len(chunk)
            if total > maximum or decoder.unconsumed_tail:
                return "oversize"
        if not decoder.eof or decoder.unused_data:
            return "invalid"
    except zlib.error:
        return "invalid"
    try:
        value = b"".join(pieces).decode("utf-8")
    except UnicodeDecodeError:
        return "binary"
    return "trigger" if value == "FU" else "text"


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
