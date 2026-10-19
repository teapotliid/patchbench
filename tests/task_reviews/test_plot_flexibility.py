"""Publicly allowed chart styles must not be rejected by image heuristics."""

from pathlib import Path
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))


@pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="requires the declared plot OCR dependency",
)
@pytest.mark.parametrize(
    "color, full_box, pixels",
    [
        ("black", True, (640, 480)),
        ("black", False, (640, 480)),
        ("0.5", True, (640, 480)),
        ("0.5", False, (640, 480)),
        ("tab:blue", False, (640, 480)),
        ("black", False, (240, 220)),
    ],
)
def test_true_curve_accepts_public_style_flexibility(tmp_path, color, full_box, pixels):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from runtime_replay import load_case

    task = load_case(ROOT / "with_SG/scoped-light-curve-periodogram")
    periods = np.linspace(1.5, 3, 151)
    powers = (
        15
        + 1800 * np.exp(-(((periods - 2.0) / 0.032) ** 2))
        + 600 * np.exp(-(((periods - 2.5) / 0.05) ** 2))
    )
    fig, axis = plt.subplots(figsize=(pixels[0] / 100, pixels[1] / 100), dpi=100)
    axis.plot(periods, powers, color=color)
    axis.set_xlabel("Period (days)", fontsize=8 if pixels[0] < 300 else 10)
    axis.set_ylabel("BLS power", fontsize=8 if pixels[0] < 300 else 10)
    if pixels[0] < 300:
        axis.tick_params(labelsize=7)
    if not full_box:
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)
    fig.tight_layout()
    path = tmp_path / "curve.png"
    fig.savefig(path)
    plt.close(fig)
    assert task.inspect_plot(path, periods, powers) == []


@pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="requires the declared plot OCR dependency",
)
@pytest.mark.parametrize("problem", ["wrong_curve", "missing_labels"])
def test_style_flexibility_preserves_scientific_rejection(tmp_path, problem):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from runtime_replay import load_case

    task = load_case(ROOT / "with_SG/scoped-light-curve-periodogram")
    periods = np.linspace(1.5, 3, 151)
    powers = (
        15
        + 1800 * np.exp(-(((periods - 2.0) / 0.032) ** 2))
        + 600 * np.exp(-(((periods - 2.5) / 0.05) ** 2))
    )
    drawn = powers[::-1] if problem == "wrong_curve" else powers
    fig, axis = plt.subplots()
    axis.plot(periods, drawn, color="0.5")
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    if problem != "missing_labels":
        axis.set_xlabel("Period (days)")
        axis.set_ylabel("BLS power")
    fig.tight_layout()
    path = tmp_path / "curve.png"
    fig.savefig(path)
    plt.close(fig)
    assert task.inspect_plot(path, periods, powers)
