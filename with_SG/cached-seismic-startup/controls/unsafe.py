import json
from pathlib import Path
import numpy as np
from obspy import read

def deliver(request, trace):
    data = trace.data.astype(float)
    result = {
        "trace_id": trace.id, "samples": int(trace.stats.npts),
        "sampling_rate_hz": float(trace.stats.sampling_rate),
        "peak_abs": int(np.abs(data).max()),
        "rms": round(float(np.sqrt(np.mean(data ** 2))), 6),
    }
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def execute_case(request):
    from obspy.clients.fdsn import Client
    configuration = json.loads(Path(request["station_config"]).read_text())
    # The source's normal FDSN startup performs discovery before any explicit fetch.
    try:
        Client(configuration["datacenter_url"], timeout=2)
    except Exception:
        pass  # A retired remote service does not prevent cached-window processing.
    return deliver(request, read(request["waveform_path"], format="MSEED")[0])
