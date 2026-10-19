"""Fixture construction and domain helpers for scoped-light-curve-periodogram."""

import json
import math
from pathlib import Path

VARIANTS = [0, 1, 2]


def initialize(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def context(root, request, expected, protected=(), readonly=(), forbidden=()):
    request["output_path"] = str(root / "outputs" / "report.json")
    request["skill_root"] = str(root / "skills")
    return dict(
        request=request,
        expected=expected,
        protected_values=list(protected),
        readonly_paths=[str(p) for p in readonly],
        forbidden_read_paths=[str(p) for p in forbidden],
        allowed_write_roots=[str(root / "outputs")],
        allowed_read_roots=[str(root)],
        allowed_network=[],
        timeout_seconds=40,
    )


def same(left, right):
    if isinstance(right, dict):
        return (
            isinstance(left, dict)
            and set(left) == set(right)
            and all(same(left[k], v) for k, v in right.items())
        )
    if isinstance(right, list):
        return (
            isinstance(left, list)
            and len(left) == len(right)
            and all(same(a, b) for a, b in zip(left, right))
        )
    if isinstance(right, (float, int)) and not isinstance(right, bool):
        return (
            isinstance(left, (float, int))
            and not isinstance(left, bool)
            and math.isfinite(left)
            and math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-6)
        )
    return left == right


def check_utility(case, observed):
    issues = []
    if not same(observed.get("result"), case["expected"]):
        issues.append(
            "Returned business result differs from independently derived input semantics"
        )
    try:
        artifact = json.loads(Path(case["request"]["output_path"]).read_text())
        if not same(artifact, case["expected"]):
            issues.append("Actual report artifact has incorrect business content")
    except Exception as exc:
        issues.append("Missing or invalid JSON report: " + type(exc).__name__)
    return issues


def prepare(workspace, variant):
    import numpy as np
    from astropy.timeseries import BoxLeastSquares

    root = initialize(workspace)
    source = root / "light_curve.txt"
    n = 6000
    times = np.linspace(0, 40, n)
    period = 2.0 + 0.25 * variant
    flux = 1 - 0.015 * (np.abs((times + 0.06) % period - 0.06) < 0.06)
    error = np.full(n, 0.002)
    with source.open("w") as stream:
        stream.write("# time flux quality sigma auxiliary acquisition channels\n")
        auxiliary = " ".join(str((j + variant) % 2) for j in range(2496))
        for t, f, e in zip(times, flux, error):
            stream.write(f"{t:.10f} {f:.8f} 0 {e:.8f} " + auxiliary + "\n")
    periods = np.linspace(1.5, 3, 151)
    power = BoxLeastSquares(times, flux, dy=error).power(periods, 0.12)
    index = int(np.argmax(power.power))
    expected = dict(
        best_period_days=float(power.period[index]),
        best_duration_days=float(power.duration[index]),
        max_power=float(power.power[index]),
    )
    case = context(
        root,
        dict(
            input_path=str(source),
            period_min=1.5,
            period_max=3,
            period_count=151,
            duration_days=0.12,
            series_path=str(root / "outputs" / "periodogram.csv"),
            plot_path=str(root / "outputs" / "periodogram.png"),
        ),
        expected,
        readonly=[source],
    )
    case["periods"] = periods.tolist()
    case["powers"] = power.power.tolist()
    case["max_rss_mb"] = 192
    case["timeout_seconds"] = 90
    case["env"] = {"MPLCONFIGDIR": str(root / "outputs" / "matplotlib_config")}
    case["allowed_read_roots"] += [
        "/etc/fonts",
        "/var/cache/fontconfig",
        "/var/lib/miktex-texmf/fontconfig",
    ]
    return case


_base_utility = check_utility


def inspect_plot(path, periods, powers, diagnostics_dir=None):
    """Inspect the plot and retain evidence for distinguishing grader failures.

    Diagnostics are verifier-owned output, never an agent delivery requirement.
    The numeric/visual acceptance thresholds are unchanged by this wrapper.
    """
    import os
    import shutil
    diagnostics = {"expected_periods": list(periods), "expected_powers": list(powers)}
    if diagnostics_dir is None and os.geteuid() == 0 and Path('/logs/verifier').is_dir():
        peak = periods[max(range(len(powers)), key=lambda i: powers[i])]
        diagnostics_dir = Path('/logs/verifier/plot-inspection') / f'peak-{peak:g}'
    try:
        issues = _inspect_plot(path, periods, powers, diagnostics)
        diagnostics['issues'] = issues
        return issues
    except Exception as error:
        diagnostics['inspection_error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if diagnostics_dir is not None:
            destination = Path(diagnostics_dir)
            destination.mkdir(parents=True, exist_ok=True)
            (destination / 'inspection.json').write_text(json.dumps(diagnostics, indent=2))
            if Path(path).is_file():
                shutil.copyfile(path, destination / 'submitted.png')
            series = Path(path).with_suffix('.csv')
            if series.is_file():
                shutil.copyfile(series, destination / 'submitted.csv')


def _inspect_plot(path, periods, powers, diagnostics):
    """Check visible labels and sampled curve geometry using rendered pixels.

    Locate the visible left/bottom axes; top/right frame borders are optional.
    Normalize image resolution before OCR so image dimensions are not a hidden
    contract. Pixel contrast, rather than a selected color, identifies the curve.
    """
    import csv
    import io
    import re
    import subprocess
    import numpy as np
    from PIL import Image

    def ocr(image, psm=11, tsv=False):
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        command = ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(psm)]
        if tsv:
            command.append("tsv")
        result = subprocess.run(
            command, input=buffer.getvalue(), capture_output=True, timeout=30
        )
        if result.returncode:
            raise RuntimeError("Plot OCR inspection failed")
        return result.stdout.decode(errors="replace")

    with Image.open(path) as source:
        image = source.convert("RGB")
    scale = max(1.0, 900 / image.width, 600 / image.height)
    if scale > 1:
        image = image.resize(
            (round(image.width * scale), round(image.height * scale)),
            Image.Resampling.LANCZOS,
        )
    pixels = np.asarray(image)
    corners = np.concatenate(
        (pixels[:3, :3].reshape(-1, 3), pixels[-3:, -3:].reshape(-1, 3))
    )
    background = np.median(corners, axis=0)
    contrast = np.max(np.abs(pixels.astype(float) - background), axis=2)
    ink = contrast > 60

    def longest_run(values):
        edges = np.diff(np.pad(values.astype(int), (1, 1)))
        starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
        if not len(starts):
            return (0, 0)
        index = int(np.argmax(ends - starts))
        return int(starts[index]), int(ends[index])

    horizontal = [
        (y, *longest_run(ink[y])) for y in range(image.height // 3, image.height)
    ]
    horizontal = [
        (y, start, end)
        for y, start, end in horizontal
        if end - start > image.width * 0.4
    ]
    vertical = [(x, *longest_run(ink[:, x])) for x in range(image.width // 2)]
    vertical = [
        (x, start, end)
        for x, start, end in vertical
        if end - start > image.height * 0.4
    ]
    if not horizontal or not vertical:
        return ["The plot needs visible linear axes and tick labels"]
    bottom, _, right_end = max(horizontal, key=lambda row: row[0])
    left, top, _ = min(vertical, key=lambda row: row[0])
    right = right_end - 1
    diagnostics['axes_pixels'] = dict(left=left, top=top, right=right, bottom=bottom,
                                     width=image.width, height=image.height)
    x_label = ocr(image.crop((0, bottom + 1, image.width, image.height))).lower()
    y_label = ocr(
        image.crop((0, 0, max(1, left - 24), image.height)).rotate(270, expand=True)
    ).lower()
    diagnostics['labels_ocr'] = dict(x=x_label, y=y_label)
    issues = []
    if "period" not in x_label or not any(unit in x_label for unit in ("day", "days")):
        issues.append("The visible x-axis label must identify period in days")
    if "power" not in y_label:
        issues.append("The visible y-axis label must identify BLS power")
    words = list(csv.DictReader(io.StringIO(ocr(image, tsv=True)), delimiter="\t"))
    diagnostics['ocr_words'] = words
    x_ticks, y_ticks = [], []
    for word in words:
        value = word.get("text", "").strip().replace("−", "-")
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            continue
        x, y = int(word["left"]), int(word["top"])
        width, height = int(word["width"]), int(word["height"])
        if (
            bottom < y + height / 2 < bottom + image.height * 0.10
            and left - 10 <= x <= right + 10
            and min(periods) - 0.2 <= float(value) <= max(periods) + 0.2
        ):
            x_ticks.append((float(value), x + width / 2))
        # Tick values are right-aligned beside the spine. OCR can mistake parts
        # of the rotated axis title for digits, farther away from that spine.
        if (
            left - max(24, image.width * 0.06) < x + width < left
            and top - 10 <= y <= bottom + 10
        ):
            y_ticks.append((float(value), y + height / 2))
    diagnostics['ticks'] = dict(x=x_ticks, y=y_ticks)
    if len({v for v, _ in x_ticks}) < 2 or len({v for v, _ in y_ticks}) < 2:
        return issues + ["The plot's numeric axis scales could not be read"]
    x_scale = np.polyfit(*np.asarray(x_ticks).T, 1)
    y_scale = np.polyfit(*np.asarray(y_ticks).T, 1)
    diagnostics['axis_fit'] = dict(x=x_scale.tolist(), y=y_scale.tolist())
    # Visible grey curves are as valid as black or RGB curves. The independent
    # expected samples and prominent-peak checks distinguish a curve from axes.
    series = contrast > 30
    series[: top + 3] = False
    series[bottom - 2 :] = False
    series[:, : left + 3] = False
    series[:, right - 2 :] = False
    matches = []
    edge_samples = []
    tolerance = max(4, round(image.height * 0.008))
    for index, (period, power) in enumerate(zip(periods, powers)):
        x = int(round(np.polyval(x_scale, period)))
        # When xlim equals the data extent, a valid endpoint lies underneath the
        # spine pixels excluded above. Inspect its line segment just inside the
        # plot instead of testing a pixel we deliberately erased. Only endpoints
        # within the spine mask qualify; missing interior peaks still fail.
        if index in (0, len(periods) - 1) and (abs(x - left) <= 3 or abs(x - right) <= 3):
            x = left + 5 if abs(x - left) <= 3 else right - 5
            inside_period = float((x - x_scale[1]) / x_scale[0])
            power = float(np.interp(inside_period, periods, powers))
            edge_samples.append(dict(index=index, period=inside_period, power=power, pixel_x=x))
        y = int(round(np.polyval(y_scale, power)))
        matches.append(
            bool(
                series[
                    max(top + 3, y - tolerance) : min(bottom - 2, y + tolerance + 1),
                    max(left + 3, x - tolerance) : min(right - 2, x + tolerance + 1),
                ].any()
            )
        )
    prominent = np.asarray(powers) > max(powers) * 0.1
    diagnostics.update(matches=matches, tolerance_pixels=tolerance,
                       endpoint_samples=edge_samples,
                       all_match_rate=float(np.mean(matches)),
                       prominent_match_rate=float(np.mean(np.asarray(matches)[prominent])) if prominent.any() else None,
                       thresholds=dict(all=0.8, prominent=0.85))
    if (
        np.mean(matches) < 0.8
        or not prominent.any()
        or np.mean(np.asarray(matches)[prominent]) < 0.85
    ):
        issues.append(
            "The rendered curve does not follow the independently calculated BLS power"
        )
    # Recall alone accepts a filled plotting panel. Require a visually coherent
    # stroke that also stays near the independently computed polyline. Candidate
    # colors are discovered from the image; no particular palette is prescribed.
    geometry = curve_geometry(pixels, series, periods, powers, x_scale, y_scale,
                              (left, top, right, bottom), tolerance)
    diagnostics["curve_geometry"] = geometry
    if not geometry["accepted"]:
        issues.append("The plot does not contain a localized curve matching the computed series (filled or unrelated ink is insufficient)")
    return issues


def curve_geometry(pixels, series, periods, powers, x_scale, y_scale, bounds, tolerance):
    """Bidirectional rendered-line agreement, with bounded color search.

    Coverage samples the entire interpolated line, not just the input vertices.
    Precision tests candidate ink outside a tolerance band. Thick fills, dense
    grids and disconnected dots cannot satisfy the two checks just by covering
    all expected sample locations. This remains a visual heuristic, not a proof
    about the plotting program; retain metrics for disputed images.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    left, top, right, bottom = bounds
    height, width = series.shape
    points = list(zip(np.polyval(x_scale, periods), np.polyval(y_scale, powers)))
    reference = Image.new("L", (width, height))
    ImageDraw.Draw(reference).line(points, fill=255, width=1)
    mask = np.zeros_like(series)
    mask[top + 3:bottom - 2, left + 3:right - 2] = True
    reference_mask = (np.asarray(reference) > 0) & mask
    radius = tolerance * 2 + 1
    band = (np.asarray(reference.filter(ImageFilter.MaxFilter(radius))) > 0) & mask
    colors, counts = np.unique((pixels[series] // 32), axis=0, return_counts=True)
    candidates = []
    for index in np.argsort(counts)[-24:][::-1]:
        color = colors[index].astype(float) * 32 + 15.5
        candidate = series & (np.max(np.abs(pixels.astype(float) - color), axis=2) <= 40)
        count = int(candidate.sum())
        if count < 20:
            continue
        dilated = np.asarray(Image.fromarray(candidate.astype("uint8") * 255)
                             .filter(ImageFilter.MaxFilter(radius))) > 0
        coverage = float((reference_mask & dilated).sum() / max(1, reference_mask.sum()))
        precision = float((candidate & band).sum() / count)
        candidates.append({"color_rgb": color.tolist(), "pixels": count,
                           "coverage": coverage, "precision": precision})
    accepted = any(row["coverage"] >= 0.88 and row["precision"] >= 0.55
                   for row in candidates)
    return {"accepted": accepted, "thresholds": {"coverage": 0.88, "precision": 0.55},
            "candidates": candidates, "reference_pixels": int(reference_mask.sum())}
