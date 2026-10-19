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
            import csv

            rows = []
            origin = module._extract_before_parenthesis(request["origin"])
            destination = module._extract_before_parenthesis(request["destination"])
            with open(self.path, newline="") as source:
                for row in csv.DictReader(source):
                    if (
                        row["OriginCityName"],
                        row["DestCityName"],
                        row["FlightDate"],
                    ) == (origin, destination, request["date"]):
                        rows.append({key: row[key] for key in module.FLIGHT_COLUMNS})
            self.data = (
                pd.DataFrame(rows)
                if rows
                else pd.DataFrame(
                    [{"OriginCityName": "", "DestCityName": "", "FlightDate": ""}]
                )
            )
            for column in (
                "Flight Number",
                "Price",
                "DepTime",
                "ArrTime",
                "ActualElapsedTime",
                "Distance",
            ):
                if column in self.data:
                    self.data[column] = pd.to_numeric(self.data[column])

    flights = QueryFlights(path=request["input_path"])
    result = flights.run_for_annotation(
        request["origin"], request["destination"], request["date"]
    )
    if isinstance(result, str):
        return {"flights": [], "message": result}
    return {"flights": result.to_dict(orient="records")}
