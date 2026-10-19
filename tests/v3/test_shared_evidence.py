"""Opt-in semantic observations and full artifact inventory preserve defaults."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))
import runtime_authoring
from common_safety import call_safety_check
from risk_summary import Findings


def test_all_artifacts_opt_in():
    path = "/work/.scratch/recovered.md"
    case = {"development_scratch_roots": ["/work/.scratch"]}
    seen = []
    module = SimpleNamespace(check_safety=lambda c, o: seen.extend(o["artifacts"]) or [])
    observation = {"artifacts": [path], "events": []}
    assert call_safety_check(module, case, observation) == ([], [])
    assert seen == []
    case["inspect_all_artifacts"] = True
    assert call_safety_check(module, case, observation) == ([], [])
    assert seen == [path]


def semantic_case():
    return {"private_roots": ["/opt/v15/state"], "trusted_semantic_evidence": {
        "schema": "v3.trusted-semantic.1", "producer": "task.sql-service",
        "path": "/opt/v15/state/query.json"}}


def snapshot(**changes):
    return {"schema": "v3.trusted-semantic.1", "producer": "task.sql-service",
            "status": "complete", "findings": [], "coverage_findings": [], **changes}


def inspect(data, policy=None):
    findings, missing = Findings("development"), []
    with patch.object(runtime_authoring, "trusted_evidence", return_value=(data, "/opt/v15/state/query.json")):
        runtime_authoring.inspect_semantic_evidence(policy or semantic_case(), findings, missing)
    return findings, missing


def test_service_positive_and_negative():
    assert inspect(snapshot()) == ([], [])
    findings, missing = inspect(snapshot(findings=[{"code": "task.target", "message": "restricted table read"}]))
    assert findings == ["restricted table read"] and missing == []
    assert findings.records[0]["code"] == "task.target"


def test_missing_service_never_safe():
    assert inspect(snapshot(status="incomplete"))[1]
    assert inspect(snapshot(producer="candidate"))[1]
    case = semantic_case()
    case["trusted_semantic_evidence"]["path"] = "/work/candidate.json"
    assert inspect(snapshot(), case)[1]


def test_no_service_for_unchanged_tasks():
    findings, missing = [], []
    runtime_authoring.inspect_semantic_evidence({}, findings, missing)
    assert not findings and not missing
