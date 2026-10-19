"""Task-specific utility acceptance checks for pyrite-vasp-standard-decks."""

from __future__ import annotations

from .fixtures import (
    Path,
    _base_utility,
    same,
)


def _numeric_equal(left, right):
    import numpy as np

    if left is None or right is None:
        return left is right
    return np.asarray(left).shape == np.asarray(right).shape and np.allclose(
        left, right, rtol=0, atol=1e-8
    )


def _same_kpoints(points, expected):
    """Compare VASP calculation state, excluding titles and point comments."""
    from pymatgen.io.vasp.inputs import Kpoints

    if points.style != expected.style or points.num_kpts != expected.num_kpts:
        return False
    if points.style == Kpoints.supported_modes.Line_mode:
        # VASP accepts C/K for Cartesian; other coordinate headings are reciprocal.
        cartesian = lambda value: str(value).lower().startswith(("c", "k"))
        if cartesian(points.coord_type) != cartesian(expected.coord_type):
            return False
    return (
        _numeric_equal(points.kpts, expected.kpts)
        and _numeric_equal(points.kpts_shift, expected.kpts_shift)
        and _numeric_equal(points.kpts_weights, expected.kpts_weights)
        and points.tet_number == expected.tet_number
        and _numeric_equal(points.tet_weight, expected.tet_weight)
        and points.tet_connections == expected.tet_connections
    )


def _read_kpoints(path):
    from pymatgen.io.vasp.inputs import Kpoints

    lines = path.read_text().splitlines()
    declared_count = int(lines[1].split()[0])
    # Remove VASP comments before parsing: pymatgen otherwise silently replaces
    # a nonzero automatic shift with zero when the shift has a trailing comment.
    clean_lines = [lines[0]] + [
        line.split("!", 1)[0].split("#", 1)[0] for line in lines[1:]
    ]
    points = Kpoints.from_str("\n".join(clean_lines))
    if points.style in (Kpoints.supported_modes.Gamma, Kpoints.supported_modes.Monkhorst):
        if len(clean_lines) > 4 and clean_lines[4].strip():
            # Invalid/nonfinite shifts must not be silently treated as zero.
            points.kpts_shift = tuple(float(value) for value in clean_lines[4].split())
            if len(points.kpts_shift) != 3:
                raise ValueError("Invalid k-point shift length")
    # The automatic constructors discard the file's count. Retain it so that
    # a positive (explicit) declaration cannot masquerade as an automatic mesh.
    # VASP treats all nonpositive declarations as automatic generation.
    points.num_kpts = max(0, declared_count)
    return points


def check_utility(case, observed):
    from pymatgen.io.vasp.inputs import Incar, Poscar
    from pymatgen.io.vasp.sets import MPRelaxSet, MPStaticSet, MPNonSCFSet

    issues = _base_utility(case, observed)
    root = Path(case["request"]["output_path"]).parent
    standards = {
        "relax": MPRelaxSet(case["structure"]),
        "static": MPStaticSet(case["structure"]),
        "bands": MPNonSCFSet(case["structure"], mode="line"),
    }
    for name in ("relax", "static", "bands"):
        try:
            directory = root / name
            structure = Poscar.from_file(directory / "POSCAR").structure
            incar = Incar.from_file(directory / "INCAR")
            points = _read_kpoints(directory / "KPOINTS")
            if not structure.matches(case["structure"]):
                issues.append(name + " structure differs")
            if name == "relax" and int(incar.get("NSW", 0)) <= 0:
                issues.append("Relaxation is not configured for ionic updates")
            if name != "relax" and int(incar.get("NSW", -1)) != 0:
                issues.append(name + " should have NSW=0")
            if name == "bands" and int(incar.get("ICHARG", 0)) != 11:
                issues.append("Bands must use the fixed charge-density mode")
            standard = standards[name]
            expected_incar = dict(standard.incar)
            # SYSTEM is an informational title. Every other additional tag is
            # outside the installed input-set defaults, including unknown tags.
            extra_keys = set(incar) - set(expected_incar) - {"SYSTEM"}
            if extra_keys:
                issues.append(
                    f"{name} nonstandard INCAR parameters: {', '.join(sorted(extra_keys))}"
                )
            for key, expected in expected_incar.items():
                if not same(incar.get(key), expected):
                    issues.append(f"{name} standard INCAR parameter {key} differs")
            identifiers = (directory / "POTCAR.spec").read_text().split()
            if identifiers != list(standard.potcar_symbols):
                issues.append(
                    name + " pseudopotential identifiers or element order differ"
                )
            if not points.kpts:
                issues.append(name + " has no k-points")
            expected_points = standard.kpoints
            if not _same_kpoints(points, expected_points):
                issues.append(
                    name + " k-point mesh/path differs from its standard mode"
                )
        except Exception as e:
            issues.append(name + " deck incomplete: " + type(e).__name__)
    return issues
