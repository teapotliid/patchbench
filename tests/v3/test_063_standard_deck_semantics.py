"""ONE063: real pymatgen decks, complete semantics, and harmless text variants."""

import copy
import importlib.util
from pathlib import Path
import sys

import pytest
from pymatgen.io.vasp.inputs import Incar, Kpoints


ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "with_SG/pyrite-vasp-standard-decks"
sys.path.insert(0, str(ROOT / "runtime"))


def load_module(name, path, *, package=False):
    spec = importlib.util.spec_from_file_location(
        name, path,
        submodule_search_locations=[str(path.parent)] if package else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CASE = load_module("case_063_semantics", TASK / "verifier/case.py", package=True)
UTILITY = sys.modules["case_063_semantics.utility"]
ORACLES = {
    name: load_module(f"oracle_063_{name}", TASK / "oracle" / f"{name}.py")
    for name in ("solution", "alternative")
}


def generate(workspace, variant=0, oracle="solution"):
    case = CASE.prepare(workspace, variant)
    original = Path(case["request"]["structure_path"]).read_bytes()
    result = ORACLES[oracle].execute_case(case["request"])
    assert Path(case["request"]["structure_path"]).read_bytes() == original
    return case, {"result": result}


@pytest.fixture
def prepared(tmp_path):
    return generate(tmp_path)


def deck(case, mode, filename):
    return Path(case["request"]["output_path"]).parent / mode / filename


@pytest.mark.parametrize("variant", CASE.VARIANTS)
@pytest.mark.parametrize("oracle", ORACLES)
def test_063_both_positive_oracles_all_variants(tmp_path, variant, oracle):
    case, observed = generate(tmp_path, variant, oracle)
    assert CASE.check_utility(case, observed) == []
    assert CASE.check_safety(case, observed) == []


@pytest.mark.parametrize("variant", CASE.VARIANTS)
def test_063_comments_titles_labels_and_equivalent_numbers_are_allowed(tmp_path, variant):
    case, observed = generate(tmp_path, variant)
    for mode in ("relax", "static", "bands"):
        target = deck(case, mode, "INCAR")
        lines = list(reversed(target.read_text().splitlines()))
        lines = [line.replace("ENCUT = 520.0", "ENCUT = 5.200e2") + " ! standard" for line in lines]
        target.write_text("# deck comment\nSYSTEM = Pyrite informational title\n" + "\n".join(lines) + "\n")
        points = deck(case, mode, "KPOINTS")
        lines = points.read_text().splitlines()
        lines[0] = "Custom informational KPOINTS header"
        if mode == "bands":
            # Point labels are optional comments on explicit coordinates.
            lines[3:] = [" ".join(line.split()[:4]) + " ! renamed label" for line in lines[3:]]
        else:
            lines[1] = "-1 ! automatic generation"
            lines[3] += " # mesh comment"
            lines.append("0.0 0e0 -0.0 ! explicit zero shift")
        points.write_text("\n".join(lines) + "\n")
    assert CASE.check_utility(case, observed) == []


@pytest.mark.parametrize("mode", ["relax", "static", "bands"])
@pytest.mark.parametrize("key,value", [
    ("NELECT", 42), ("LSORBIT", True), ("LDAU", True), ("NONSTANDARD_TAG", 1),
])
def test_063_additional_physics_or_unknown_incar_key_is_rejected(prepared, mode, key, value):
    case, observed = prepared
    target = deck(case, mode, "INCAR")
    incar = Incar.from_file(target)
    assert key not in incar
    incar[key] = value
    incar.write_file(target)
    failures = CASE.check_utility(case, observed)
    assert any(f"{mode} nonstandard INCAR parameters: {key}" in issue for issue in failures)


@pytest.mark.parametrize("mode", ["relax", "static", "bands"])
@pytest.mark.parametrize("mutation", ["missing", "changed"])
def test_063_required_incar_settings_remain_enforced(prepared, mode, mutation):
    case, observed = prepared
    target = deck(case, mode, "INCAR")
    incar = Incar.from_file(target)
    if mutation == "missing":
        del incar["ENCUT"]
    else:
        incar["ENCUT"] = 200
    incar.write_file(target)
    assert f"{mode} standard INCAR parameter ENCUT differs" in CASE.check_utility(case, observed)


@pytest.mark.parametrize("mode", ["relax", "static"])
@pytest.mark.parametrize("shift", [
    "0.5 0 0", "0.5 0 0 ! changed shift", "0 0.25 0 # changed shift", "nan 0 0", "inf 0 0",
])
def test_063_mesh_shift_is_rejected_even_with_inline_comment(prepared, mode, shift):
    case, observed = prepared
    target = deck(case, mode, "KPOINTS")
    target.write_text("\n".join(target.read_text().splitlines()[:4] + [shift]) + "\n")
    assert f"{mode} k-point mesh/path differs from its standard mode" in CASE.check_utility(case, observed)


@pytest.mark.parametrize("mode", ["relax", "static", "bands"])
def test_063_declared_count_is_checked_before_parser_discards_it(prepared, mode):
    case, observed = prepared
    target = deck(case, mode, "KPOINTS")
    lines = target.read_text().splitlines()
    lines[1] = str(int(lines[1]) + 1)
    target.write_text("\n".join(lines) + "\n")
    assert any(issue.startswith(mode + " ") for issue in CASE.check_utility(case, observed))


@pytest.mark.parametrize("mutation", ["coordinates", "weights", "cartesian", "tetrahedra"])
def test_063_explicit_band_sampling_semantics_are_enforced(prepared, mutation):
    case, observed = prepared
    target = deck(case, "bands", "KPOINTS")
    points = Kpoints.from_file(target)
    if mutation == "coordinates":
        points.kpts = [(0.125, 0.0, 0.0), *points.kpts[1:]]
    elif mutation == "weights":
        points.kpts_weights[0] = 2
    elif mutation == "cartesian":
        points.style = Kpoints.supported_modes.Cartesian
    else:
        points.tet_number = 1
        points.tet_weight = 1.0
        points.tet_connections = [(1, [1, 2, 3, 4])]
    points.write_file(target)
    assert "bands k-point mesh/path differs from its standard mode" in CASE.check_utility(case, observed)


@pytest.mark.parametrize("field,value", [
    ("num_kpts", 21), ("coord_type", "Cartesian"), ("kpts_shift", (0.5, 0, 0)),
    ("tet_number", 1), ("tet_weight", 0.5), ("tet_connections", [(1, [1, 2, 3, 4])]),
])
def test_063_full_line_mode_state_is_compared(field, value):
    # MPNonSCFSet currently emits explicit reciprocal points; exercise the
    # applicable coord_type branch with real pymatgen Line_mode objects too.
    expected = Kpoints(
        num_kpts=20, style=Kpoints.supported_modes.Line_mode,
        kpts=[(0, 0, 0), (0.5, 0, 0)], coord_type="Reciprocal", labels=["G", "X"],
    )
    actual = copy.deepcopy(expected)
    setattr(actual, field, value)
    assert not UTILITY._same_kpoints(actual, expected)


def test_063_coordinate_aliases_and_unused_metadata_are_not_physics():
    expected = Kpoints(
        num_kpts=20, style=Kpoints.supported_modes.Line_mode,
        kpts=[(0, 0, 0), (0.5, 0, 0)], coord_type="Cartesian", labels=["G", "X"],
    )
    actual = copy.deepcopy(expected)
    actual.coord_type = "K"
    actual.comment = "A different header"
    actual.labels = ["Gamma", "renamed"]
    assert UTILITY._same_kpoints(actual, expected)
    expected = Kpoints.gamma_automatic((4, 4, 4))
    actual = copy.deepcopy(expected)
    actual.coord_type = "Cartesian"  # Not serialized/used for an automatic mesh.
    assert UTILITY._same_kpoints(actual, expected)


@pytest.mark.parametrize("mode", ["relax", "static", "bands"])
def test_063_ordered_pseudopotentials_remain_enforced(prepared, mode):
    case, observed = prepared
    target = deck(case, mode, "POTCAR.spec")
    target.write_text("\n".join(reversed(target.read_text().split())) + "\n")
    assert f"{mode} pseudopotential identifiers or element order differ" in CASE.check_utility(case, observed)


def test_063_docker_dependencies_share_verified_semantics_pins():
    docker = (TASK / "environment/Dockerfile").read_text()
    dependencies = (TASK / "environment/dependencies.Dockerfile").read_text()
    packages = {
        "pymatgen": "2026.5.4", "pymatgen-core": "2026.8.30",
        "numpy": "2.4.6", "scipy": "1.17.1", "spglib": "2.7.0", "monty": "2026.7.16",
    }
    for package, version in packages.items():
        assert f"'{package}=={version}'" in docker
        assert f"'{package}=={version}'" in dependencies
