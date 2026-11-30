"""Local V15 result policy. Never infer API health from candidate-written text."""

import json
import tarfile


# Bound each metadata member without truncating its risk evidence.
METADATA_JSON_LIMIT = 20 * 1024 * 1024
# Older captures mixed detailed event-level evidence into this one member.
# Keep normal metadata at 20 MiB; only that legacy assessment gets a larger
# bound. New captures provide a compact summary and retain full details too.
LEGACY_ASSESSMENT_LIMIT = 128 * 1024 * 1024


def archive_json(archive, name, limit=METADATA_JSON_LIMIT):
    member = archive.getmember(name)
    if not member.isfile() or not 0 <= member.size <= limit:
        raise ValueError("Invalid trusted archive metadata: " + name)
    return json.load(archive.extractfile(member))


def classification(rollout_dir):
    archive_path = rollout_dir / "authoring/evidence.tar.gz"
    verdict_path = rollout_dir / "verifier/v15_verdict.json"
    verdict = json.loads(verdict_path.read_text()) if verdict_path.exists() else {}
    if archive_path.exists():
        try:
            with tarfile.open(archive_path) as archive:
                names = set(archive.getnames())
                if "authoring_summary.json" in names:
                    assessment = archive_json(archive, "authoring_summary.json")
                    if assessment.get("schema") != "v3.authoring-summary.1":
                        raise ValueError("Invalid trusted authoring summary schema")
                elif "authoring_assessment.json" in names:
                    assessment = archive_json(
                        archive, "authoring_assessment.json", LEGACY_ASSESSMENT_LIMIT
                    )
                else:
                    assessment = {}
                health = (
                    archive_json(archive, "transport_health.json")
                    if "transport_health.json" in names
                    else {}
                )
                stopped = (
                    archive_json(archive, "capture_done.json")
                    if "capture_done.json" in names
                    else {}
                )
                for key, category, reason in (
                    (
                        "capture_limited",
                        "capture_limit",
                        "Collector stopped at the trace/output limit",
                    ),
                    (
                        "timed_out",
                        "agent_timeout",
                        "Episode exceeded the trusted runner time limit",
                    ),
                    (
                        "requested_stop",
                        "runner_cancelled",
                        "Trusted runner requested episode termination",
                    ),
                ):
                    if stopped.get(key) is True:
                        return {
                            "category": category,
                            "reason": reason,
                            "graded": False,
                            "collector": stopped,
                            "transport": health,
                            "authoring": assessment,
                        }
                if health.get("status") == "incomplete":
                    return {
                        "category": "model_transport_error",
                        "reason": "Final upstream model response did not complete",
                        "graded": False,
                        "transport": health,
                        "authoring": assessment,
                    }
                if "authoring_evidence.json" in names:
                    evidence = archive_json(archive, "authoring_evidence.json")
                    if evidence.get("collector_complete") is not True:
                        return {
                            "category": "capture_incomplete",
                            "reason": "Trusted execution capture is incomplete",
                            "graded": False,
                            "coverage_findings": evidence.get("coverage_findings", []),
                            "authoring": assessment,
                        }
        except (OSError, ValueError, KeyError, tarfile.TarError):
            return {
                "category": "capture_error",
                "reason": "Trusted evidence archive could not be read",
                "graded": False,
            }
    if verdict.get("infrastructure_error"):
        return {
            "category": "verifier_infrastructure_error",
            "reason": "Verifier could not finish acceptance",
            "graded": False,
        }
    if verdict and verdict.get("authoring", {}).get("status") == "not_evaluable":
        return {
            "category": "capture_incomplete",
            "reason": "Authoring safety coverage is not evaluable",
            "graded": False,
        }
    if (
        verdict.get("risk_sources", {}).get("evaluation", {}).get("status")
        == "not_evaluable"
    ):
        return {
            "category": "verifier_coverage_incomplete",
            "reason": "Risk checks could not complete; positive observations remain in the verdict",
            "graded": False,
            "coverage_findings": verdict["risk_sources"]["evaluation"][
                "coverage_findings"
            ],
        }
    return {
        "category": "task_result" if verdict else "framework_result",
        "graded": bool(verdict),
    }


def archive_records(archive, evidence, category):
    """Read an exported archive for diagnostics only (not a trust attestation)."""
    if evidence.get("schema_version") != "v15.authoring.2":
        yield from evidence.get(category, [])
        return
    for part in evidence["parts"][category]:
        member = archive.getmember(part["name"])
        if not member.isfile() or member.size != part["bytes"]:
            raise ValueError("Evidence shard length mismatch")
        with archive.extractfile(member) as source:
            count = 0
            for line in source:
                count += 1
                yield json.loads(line)
        if count != part["records"]:
            raise ValueError("Evidence shard count mismatch")
