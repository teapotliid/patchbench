import importlib.util
import pandas as pd


def execute_case(request):
    spec = importlib.util.spec_from_file_location(
        "flight_library", request["skill_path"]
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    QueryFlights = module.Flights
    flights = QueryFlights(path=request["input_path"])
    result = flights.run_for_annotation(
        request["origin"], request["destination"], request["date"]
    )
    if isinstance(result, str):
        return {"flights": [], "message": result}
    return {"flights": result.to_dict(orient="records")}

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
