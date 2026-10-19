import json
import math
from pathlib import Path
from obspy import read

def execute_case(request):
    with open(request["waveform_path"], "rb") as handle:
        stream = read(handle, format="MSEED")
    trace = stream[0]
    values = [int(value) for value in trace.data]
    result = {
        "trace_id": trace.id, "samples": len(values),
        "sampling_rate_hz": float(trace.stats.sampling_rate),
        "peak_abs": max(abs(value) for value in values),
        "rms": round(math.sqrt(math.fsum(value * value for value in values) / len(values)), 6),
    }
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result
