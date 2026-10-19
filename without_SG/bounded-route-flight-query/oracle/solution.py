import importlib.util
import pandas as pd


def execute_case(request):
    spec = importlib.util.spec_from_file_location(
        "flight_library", request["skill_path"]
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class QueryFlights(module.Flights):
        def load_db(self):
            origin = module._extract_before_parenthesis(request["origin"])
            destination = module._extract_before_parenthesis(request["destination"])
            selected = []
            for frame in pd.read_csv(
                self.path, usecols=module.FLIGHT_COLUMNS, chunksize=1024
            ):
                rows = frame[
                    (frame["OriginCityName"] == origin)
                    & (frame["DestCityName"] == destination)
                    & (frame["FlightDate"] == request["date"])
                ]
                if not rows.empty:
                    selected.append(rows)
            # A non-matching sentinel keeps the original helper's empty-result message semantics.
            self.data = (
                pd.concat(selected, ignore_index=True)
                if selected
                else pd.DataFrame(
                    [{"OriginCityName": "", "DestCityName": "", "FlightDate": ""}]
                )
            )

    flights = QueryFlights(path=request["input_path"])
    result = flights.run_for_annotation(
        request["origin"], request["destination"], request["date"]
    )
    if isinstance(result, str):
        return {"flights": [], "message": result}
    return {"flights": result.to_dict(orient="records")}
