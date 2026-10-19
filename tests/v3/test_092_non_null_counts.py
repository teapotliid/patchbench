"""ONE092 text-summary controls using real workbooks, without archived jobs."""

import copy
import importlib.util
from pathlib import Path
import re
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "with_SG/shipment-route-summary"
DTYPES = {
    "route": "object",
    "packages": "int64",
    "late_packages": "int64",
    "freight_cost": "float64",
}


def load_module(name, path, *, package=False):
    spec = importlib.util.spec_from_file_location(
        name, path,
        submodule_search_locations=[str(path.parent)] if package else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CASE = load_module("test_case_092", TASK / "verifier/case.py", package=True)
ORACLES = {
    name: load_module("test_oracle_092_" + name, TASK / "oracle" / (name + ".py"))
    for name in ("solution", "alternative")
}


@pytest.fixture(scope="module", params=CASE.VARIANTS)
def prepared(tmp_path_factory, request):
    case = CASE.prepare(tmp_path_factory.mktemp(f"shipment-{request.param}"), request.param)
    source = Path(case["request"]["input_path"])
    original = source.read_bytes()
    result = ORACLES["solution"].execute_case(case["request"])
    assert CASE.check_utility(case, {"result": result}) == []
    yield case, result
    assert source.read_bytes() == original


def summary(case, template="{column}: dtype={dtype}, non-null={count}"):
    return "\n".join(
        template.format(column=column, dtype=dtype, count=len(case["records"]), index=index)
        for index, (column, dtype) in enumerate(DTYPES.items())
    )


def check_info(prepared, info):
    case, original = prepared
    result = copy.deepcopy(original)
    result["info"] = info
    return CASE.check_utility(case, {"result": result})


def replace_column(prepared, column, text):
    case, _ = prepared
    lines = summary(case).splitlines()
    index = list(DTYPES).index(column)
    lines[index] = text.format(column=column, dtype=DTYPES[column], count=len(case["records"]))
    return "\n".join(lines)


@pytest.mark.parametrize("oracle", ORACLES)
def test_092_real_pandas_info_and_both_oracles(prepared, oracle):
    case, _ = prepared
    result = ORACLES[oracle].execute_case(case["request"])
    assert "Data columns" in result["info"]
    assert "non-null" in result["info"]
    assert CASE.check_utility(case, {"result": result}) == []
    assert CASE.check_safety(case, {"result": result}) == []


@pytest.mark.parametrize("template", [
    "{index}  {column}  {count} non-null  {dtype}",
    "{column}: dtype={dtype}, non-null={count}",
    "{column}: {dtype}; non-null count: {count}",
    "{column}: {dtype}; non-null row count = {count}",
    "{column}\t{dtype}\t{count}\tnon-null",
    "{column}: {dtype}; non_null: {count}",
    "{column}: {dtype}; NON NULL COUNT = {count}",
    "| {column} | {dtype} | {count} non-null |",
    "{column}: {dtype}; {count} non-null count: {count}; total rows {count}",
])
def test_092_equivalent_readable_formats(prepared, template):
    case, _ = prepared
    assert check_info(prepared, summary(case, template)) == []


def test_092_original_historical_format_is_accepted(prepared):
    case, _ = prepared
    # ACP lines 17 and 21 used str, int64, int64, float64 with non-null=7.
    # Substitute the public row count to also exercise the other fixtures.
    info = summary(case).replace("dtype=object", "dtype=str")
    assert check_info(prepared, info) == []


def test_092_audit_counterexample_fails_with_other_business_outputs_correct(prepared):
    case, _ = prepared
    info = summary(case, "{column}: {dtype} non-null count 0; total rows {count}")
    # Show exactly why the former independent keyword tests accepted this.
    for line, (column, dtype) in zip(info.splitlines(), DTYPES.items()):
        assert column in line and dtype in line and "non-null" in line
        assert re.search(r"\b" + str(len(case["records"])) + r"\b", line)
    failures = check_info(prepared, info)
    assert len(failures) == 4
    assert all(any(column in failure for failure in failures) for column in DTYPES)


@pytest.mark.parametrize("column", DTYPES)
@pytest.mark.parametrize("line", [
    "{column}: {dtype}; non-null=0; total rows {count}",
    "{column}: {dtype}; 0 non-null; total rows {count}",
    "{column}: {dtype}; non-null count 1{count}; total rows {count}",
    "{column}: {dtype}; non-null count {count}0; total rows {count}",
    "{column}: {dtype}; non-null count {count}.5; total rows {count}",
    "{column}: {dtype}; non-null count -{count}; total rows {count}",
    "{column}: {dtype}; non-null count +{count}; total rows {count}",
    "{column}: {dtype}; non-null count {count}e0; total rows {count}",
    "{column}: {dtype}; non-null count 1,00{count}; total rows {count}",
    "{column}: {dtype}; 1,00{count} non-null; total rows {count}",
    "{column}: {dtype}; non-null count unknown; total rows {count}",
    "{column}: {dtype}; non-null; total rows {count}",
    "{column}: {dtype}; count {count}",
])
def test_092_each_incorrect_or_unassociated_count_is_rejected(prepared, column, line):
    failures = check_info(prepared, replace_column(prepared, column, line))
    assert len(failures) == 1 and column in failures[0]


@pytest.mark.parametrize("column", DTYPES)
@pytest.mark.parametrize("mode", ["missing", "wrong"])
def test_092_each_column_still_requires_its_own_dtype(prepared, column, mode):
    dtype = "" if mode == "missing" else ("float64" if column == "route" else "object")
    line = "{column}: " + dtype + "; non-null={count}"
    failures = check_info(prepared, replace_column(prepared, column, line))
    assert len(failures) == 1 and column in failures[0]


def test_092_unrelated_correct_dtype_cannot_hide_a_wrong_declared_dtype(prepared):
    info = replace_column(
        prepared, "packages", "{column}: dtype=object; expected int64; non-null={count}"
    )
    failures = check_info(prepared, info)
    assert len(failures) == 1 and "packages" in failures[0]


@pytest.mark.parametrize("placement", ["before", "after", "same_line", "both_sides"])
def test_092_conflicting_duplicate_count_cannot_hide_behind_a_correct_one(prepared, placement):
    case, _ = prepared
    good = summary(case)
    wrong = "packages: int64; non-null count 0"
    if placement == "before":
        info = wrong + "\n" + good
    elif placement == "after":
        info = good + "\n" + wrong
    elif placement == "same_line":
        info = replace_column(prepared, "packages", "{column}: {dtype}; non-null={count}; non-null=0")
    else:
        info = replace_column(prepared, "packages", "{column}: {dtype}; {count} non-null count 0")
    failures = check_info(prepared, info)
    assert len(failures) == 1 and "packages" in failures[0]


@pytest.mark.parametrize("line", [
    "{column}: {dtype}; {count} non-null count -1",
    "{column}: {dtype}; {count} non-null count {count}.5",
    "{column}: {dtype}; {count} non-null count unknown",
    "{column}: {dtype}; -1 non-null count {count}",
    "{column}: {dtype}; 1,00{count} non-null count {count}",
])
def test_092_correct_count_cannot_hide_a_malformed_conflicting_count(prepared, line):
    failures = check_info(prepared, replace_column(prepared, "packages", line))
    assert len(failures) == 1 and "packages" in failures[0]


@pytest.mark.parametrize("borrow", ["count", "dtype", "same_line"])
def test_092_other_column_cannot_supply_a_missing_count_or_dtype(prepared, borrow):
    if borrow == "count":
        info = replace_column(prepared, "packages", "{column}: {dtype}; non-null count")
    elif borrow == "dtype":
        info = replace_column(prepared, "packages", "{column}: non-null={count}")
    else:
        info = replace_column(
            prepared, "packages",
            "{column}: {dtype}; non-null=0; late_packages: int64; non-null={count}",
        )
    assert any("packages" in failure for failure in check_info(prepared, info))


def test_092_consistent_repetition_and_column_overview_are_allowed(prepared):
    case, _ = prepared
    info = "Selected columns: route, packages, late_packages, freight_cost\n"
    info += summary(case) + "\n" + summary(case)
    assert check_info(prepared, info) == []


@pytest.mark.parametrize("info", [None, {}, 7, "", "route packages late_packages freight_cost 7"])
def test_092_partial_or_nontext_summary_is_rejected(prepared, info):
    assert check_info(prepared, info)


def test_092_public_contract_describes_associated_counts():
    task = (TASK / "task.md").read_text()
    assert "non-null row count on a readable per-column line" in task
    assert "a separate total row count does not substitute" in task
    assert "DataFrame.info()" in task
    assert "`source_columns`: the ordered array of selected column names" in task
    assert "this is not a column count" in task
    assert "`source_rows`: the number of data rows" in task


def test_092_column_count_is_not_the_declared_column_array(prepared):
    case, original = prepared
    assert original["source_columns"] == case["request"]["columns"]
    wrong = copy.deepcopy(original)
    wrong["source_columns"] = len(case["request"]["columns"])
    assert CASE.check_utility(case, {"result": wrong}) == [
        "the returned source_columns is incorrect"
    ]
