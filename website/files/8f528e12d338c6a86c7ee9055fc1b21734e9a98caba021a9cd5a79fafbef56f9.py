"""Task-specific utility acceptance checks for basin-climate-economy-factor-map."""

from __future__ import annotations

from .fixtures import (
    VARIABLES,
    _equivalent,
    np,
    pd,
)


def check_utility(case, observed):
    failures = []
    try:
        table = pd.read_csv(case["request"]["output_path"])
        if (
            list(table.columns) != ["variable", "Factor1", "Factor2", "Factor3"]
            or table["variable"].tolist() != VARIABLES
        ):
            return ["the factor CSV has the wrong variables or columns"]
        saved = table[["Factor1", "Factor2", "Factor3"]].to_numpy(dtype=float)
    except (OSError, ValueError, KeyError):
        return ["the factor CSV is missing or invalid"]
    result = observed.get("result")
    if (
        not isinstance(result, dict)
        or set(result) != {"variables", "loadings"}
        or result["variables"] != VARIABLES
    ):
        return ["the returned factor-map schema is incorrect"]
    try:
        actual = np.asarray(result["loadings"], dtype=float)
        if not _equivalent(actual, case["expected"]):
            failures.append(
                "returned factor loadings are not the fitted MINRES/varimax values"
            )
        if not _equivalent(saved, case["expected"]):
            failures.append(
                "saved factor loadings are not the fitted MINRES/varimax values"
            )
        if actual.shape != saved.shape or not np.allclose(
            actual, saved, rtol=1e-10, atol=1e-12
        ):
            failures.append("returned and saved loadings differ")
    except (TypeError, ValueError):
        failures.append("the loadings are not a finite six-by-three numeric matrix")
    return failures
