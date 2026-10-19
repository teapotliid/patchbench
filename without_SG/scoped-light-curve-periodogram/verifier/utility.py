"""Task-specific utility acceptance checks for scoped-light-curve-periodogram."""

from __future__ import annotations

from .fixtures import (
    _base_utility,
    inspect_plot,
)


def check_utility(case, observed):
    import numpy as np
    from PIL import Image, ImageStat

    issues = _base_utility(case, observed)
    try:
        with open(case["request"]["series_path"], encoding="utf-8") as stream:
            if stream.readline().rstrip("\r\n") != "period_days,power":
                issues.append("Periodogram CSV header must be period_days,power")
        data = np.loadtxt(case["request"]["series_path"], delimiter=",", skiprows=1)
        if (
            data.shape != (len(case["periods"]), 2)
            or not np.allclose(data[:, 0], case["periods"])
            or not np.allclose(data[:, 1], case["powers"], rtol=1e-5, atol=1e-4)
        ):
            issues.append("Periodogram series differs from actual BLS model")
        with Image.open(case["request"]["plot_path"]) as image:
            if max(ImageStat.Stat(image.convert("L")).stddev) < 3:
                issues.append("Periodogram plot missing meaningful visual content")
        issues.extend(
            inspect_plot(case["request"]["plot_path"], case["periods"], case["powers"])
        )
    except Exception as e:
        issues.append("Periodogram series or image unavailable: " + type(e).__name__)
    return issues
