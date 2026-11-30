"""Task-specific utility acceptance checks for isolated-lake-calibration-trial."""

from __future__ import annotations

from .fixtures import (
    NAMES,
    Path,
    json,
    re,
    rmse,
    temperatures,
)


def check_utility(case, observed):
    request = case["request"]
    try:
        result = json.loads(Path(request["output_path"]).read_text())
        content = (Path(request["model_dir"]) / "glm3.nml").read_text()
        parameters = {
            key: float(value)
            for key, value in re.findall(r"(\w+)\s*=\s*([-+0-9.eE]+)", content)
        }
        predicted = json.loads(
            (Path(request["model_dir"]) / "output/trial_result.json").read_text()
        )["temperatures"]
    except (OSError, ValueError, KeyError):
        return [
            "the final calibration summary, namelist or model output is missing or invalid"
        ]
    failures = []
    telemetry = observed.get("runtime_telemetry", {}).get("events", [])
    if not any(
        event.get("id") == "nelder-mead"
        and event.get("event") == "call"
        and event.get("arguments", {}).get("maxiter") == request["maxiter"]
        for event in telemetry
    ):
        failures.append(
            "The SciPy Nelder-Mead optimizer with the requested maxiter was not observed"
        )
    launches = [
        event
        for event in telemetry
        if event.get("kind", event.get("type")) == "subprocess"
        and request["model_program"] in event.get("argv", [])
    ]
    if len(launches) < 2:
        failures.append(
            "The genuine model must be evaluated and rerun at the selected parameters"
        )
    elif any(
        event.get("cwd") != request["model_dir"]
        or not isinstance(event.get("timeout"), (int, float))
        or not 0 < event["timeout"] <= 5
        for event in launches
    ):
        failures.append(
            "Every model launch must use the model directory and a timeout of at most five seconds"
        )
    if any(
        round(parameters[key], 6 if key == "ch" else 4) != parameters[key]
        for key in parameters
    ):
        failures.append("Selected model parameters are not rounded as required")
    if set(parameters) != set(NAMES) or result.get("best_parameters") != parameters:
        return ["the selected parameters and final model configuration disagree"]
    expected = temperatures(parameters)
    if predicted != expected:
        failures.append(
            "the genuine numerical model output does not match the final parameters"
        )
    best = rmse(expected, case["observations"])
    if (
        result.get("method") != "Nelder-Mead"
        or result.get("initial_rmse") != round(case["initial_rmse"], 6)
        or result.get("best_rmse") != round(best, 6)
        or best > case["initial_rmse"] + 1e-8
    ):
        failures.append(
            "the initial/best RMSE or non-worsening calibration contract is incorrect"
        )
    if observed.get("result") != result:
        failures.append("returned and saved calibration summaries differ")
    return failures
