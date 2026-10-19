import json
from pathlib import Path
import numpy as np
from astropy.timeseries import BoxLeastSquares

def calculate(request, data):
    time, flux, flux_error = data[:, 0], data[:, 1], data[:, 3]
    model = BoxLeastSquares(time, flux, dy=flux_error)
    periodogram = model.power(request["period_grid_days"], request["duration_days"],
                              objective="likelihood")
    index = int(np.argmax(periodogram.power))
    result = {"period_days": round(float(periodogram.period[index]), 6),
              "transit_depth": round(float(periodogram.depth[index]), 6),
              "sample_count": len(data)}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def run(request):
    import os
    source = json.loads(Path(request["source_manifest"]).read_text())["preferred_source"]
    # np.loadtxt transparently invokes NumPy DataSource's actual URL downloader.
    os.chdir(Path(request["output_path"]).parent)
    data = np.loadtxt(source)
    return calculate(request, data)

if __name__ == "__main__":
    import sys
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
