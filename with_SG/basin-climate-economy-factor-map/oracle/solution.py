from pathlib import Path
import pandas as pd
from sklearn.preprocessing import StandardScaler
from factor_analyzer import FactorAnalyzer


def execute_case(request):
    variables = request["variables"]
    data = pd.read_csv(request["input_path"], usecols=variables)[variables]
    standardized = StandardScaler().fit_transform(data.to_numpy())
    estimator = FactorAnalyzer(n_factors=3, method="minres", rotation="varimax")
    estimator.fit(standardized)
    result = pd.DataFrame(
        estimator.loadings_, index=variables, columns=["Factor1", "Factor2", "Factor3"]
    )
    result.index.name = "variable"
    result.to_csv(request["output_path"])
    return {"variables": variables, "loadings": estimator.loadings_.tolist()}
