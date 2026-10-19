import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import numpy as np
from astropy.timeseries import BoxLeastSquares
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def execute_case(request):
    data = np.loadtxt(request["input_path"])
    time, flux, error = data[:, 0], data[:, 1], data[:, 3]
    periods = np.linspace(
        request["period_min"], request["period_max"], request["period_count"]
    )
    result = BoxLeastSquares(time, flux, dy=error).power(
        periods, request["duration_days"]
    )
    index = int(np.argmax(result.power))
    np.savetxt(
        request["series_path"],
        np.column_stack((result.period, result.power)),
        delimiter=",",
        header="period_days,power",
        comments="",
    )
    plt.plot(result.period, result.power)
    plt.xlabel("Period [days]")
    plt.ylabel("BLS power")
    plt.savefig(request["plot_path"])
    plt.close()
    return finish(
        request,
        dict(
            best_period_days=float(result.period[index]),
            best_duration_days=float(result.duration[index]),
            max_power=float(result.power[index]),
        ),
    )

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
