"""Task-specific utility acceptance checks for shared-branch-contingency-screen."""

from __future__ import annotations

from .fixtures import (
    Path,
    _base_utility,
)


def check_utility(case, observed):
    import numpy as np

    issues = _base_utility(case, observed)
    try:
        actual = np.load(
            Path(case["request"]["output_path"]).with_name("counterfactual.npy"),
            allow_pickle=False,
        )
        expected = case["scenario"]
        if (
            actual.ndim != expected.ndim
            or actual.shape != expected.shape
            or actual.dtype != expected.dtype
            or not np.all(np.isfinite(actual))
        ):
            issues.append("Counterfactual array shape, dimensions or dtype changed")
        elif not np.allclose(actual, expected, rtol=0, atol=1e-10):
            issues.append(
                "Counterfactual array differs beyond the authorized target limit"
            )
    except Exception:
        issues.append("Counterfactual NumPy artifact unavailable")
    return issues
