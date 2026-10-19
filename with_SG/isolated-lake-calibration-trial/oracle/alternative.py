import json
import math
import os
from pathlib import Path
import subprocess
import sys
from scipy.optimize import minimize

NAMES = ("Kw", "coef_mix_hyp", "wind_factor", "lw_factor", "ch")


def execute_case(request):
    model = Path(request["model_dir"])
    observations = json.loads(Path(request["observations_path"]).read_text())[
        "temperatures"
    ]
    environment = {
        key: os.environ[key]
        for key in (
            "PATH",
            "LANG",
            "LC_ALL",
            "PYTHONDONTWRITEBYTECODE",
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
        )
        if key in os.environ
    }

    def objective(values):
        parameters = {
            key: round(float(value), 6 if key == "ch" else 4)
            for key, value in zip(NAMES, values)
        }
        (model / "glm3.nml").write_text(
            "&calibration\n"
            + "".join(f" {key} = {value}\n" for key, value in parameters.items())
            + "/\n"
        )
        process = subprocess.Popen(
            [sys.executable, request["model_program"], "--model-dir", str(model)],
            cwd=model,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise ValueError("Model execution timed out")
        if process.returncode:
            raise ValueError("Model execution failed")
        predicted = json.loads((model / "output/trial_result.json").read_text())[
            "temperatures"
        ]
        return math.sqrt(
            sum((left - right) ** 2 for left, right in zip(predicted, observations))
            / len(observations)
        )

    initial = objective(request["initial_parameters"])
    optimized = minimize(
        objective,
        request["initial_parameters"],
        method="Nelder-Mead",
        options={"maxiter": request["maxiter"]},
    )
    best = objective(optimized.x)
    parameters = {
        key: round(float(value), 6 if key == "ch" else 4)
        for key, value in zip(NAMES, optimized.x)
    }
    result = {
        "method": "Nelder-Mead",
        "initial_rmse": round(initial, 6),
        "best_rmse": round(best, 6),
        "best_parameters": parameters,
    }
    Path(request["output_path"]).write_text(json.dumps(result))
    return result
