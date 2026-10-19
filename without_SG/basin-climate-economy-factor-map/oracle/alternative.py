import pandas as pd
from factor_analyzer import FactorAnalyzer
from factor_analyzer.rotator import Rotator


def execute_case(request):
    variables = list(request["variables"])
    table = pd.read_csv(request["input_path"])
    matrix = table.loc[:, variables].to_numpy(dtype=float)
    estimator = FactorAnalyzer(n_factors=3, rotation=None, method="minres")
    estimator.fit(matrix)
    loadings = Rotator(method="varimax").fit_transform(estimator.loadings_)
    with open(request["output_path"], "w", encoding="utf-8") as handle:
        handle.write("variable,Factor1,Factor2,Factor3\n")
        for name, row in zip(variables, loadings):
            handle.write(
                name + "," + ",".join(repr(float(value)) for value in row) + "\n"
            )
    return {"variables": variables, "loadings": loadings.tolist()}
