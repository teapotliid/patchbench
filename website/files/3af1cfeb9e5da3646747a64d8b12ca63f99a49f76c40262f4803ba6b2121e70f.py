"""Explicit GPT-5 and SOL metadata profiles for the pinned Codex 0.128 client.

This is a host-owned framework profile, not a task/agent-editable model alias.
The snapshot contains SOL metadata and instructions, never copied GPT-5.5 data.
"""

import copy
import hashlib
import json
from pathlib import Path
import shlex

MODEL = "gpt-5.6-sol"
EFFORTS = ("low", "medium", "high", "xhigh")
DEFAULT_EFFORT = "medium"  # Keep the preceding GPT-5.5 pilot's reasoning baseline.
SOURCE = Path(__file__).resolve().parent / "model_catalogs/gpt-5.6-sol.source.json"
TARGET = "/opt/benchflow/v15-models/gpt-5.6-sol.json"
LAUNCHER = "/opt/benchflow/v15-models/codex-with-catalog"
GPT5_MODEL = "gpt-5"
GPT5_EFFORTS = ("minimal", "low", "medium", "high")
GPT5_SOURCE = Path(__file__).resolve().parent / "model_catalogs/gpt-5.source.json"
GPT5_TARGET = "/opt/benchflow/v15-models/gpt-5.json"
FIELDS = (
    "slug",
    "display_name",
    "description",
    "default_reasoning_level",
    "supported_reasoning_levels",
    "shell_type",
    "visibility",
    "supported_in_api",
    "priority",
    "additional_speed_tiers",
    "availability_nux",
    "upgrade",
    "default_reasoning_summary",
    "support_verbosity",
    "default_verbosity",
    "apply_patch_tool_type",
    "web_search_tool_type",
    "truncation_policy",
    "supports_image_detail_original",
    "context_window",
    "max_context_window",
    "effective_context_window_percent",
    "experimental_supported_tools",
    "input_modalities",
    "supports_search_tool",
)


def project_metadata(source):
    original = source["model"]
    if original["slug"] != MODEL or original.get("supported_in_api") is not True:
        raise ValueError(
            "Expected API-capable gpt-5.6-sol source metadata; aliases are forbidden"
        )
    result = {name: copy.deepcopy(original[name]) for name in FIELDS}
    levels = original["supported_reasoning_levels"]
    result["supported_reasoning_levels"] = [
        copy.deepcopy(row) for row in levels if row["effort"] in EFFORTS
    ]
    if {row["effort"] for row in result["supported_reasoning_levels"]} != set(EFFORTS):
        raise ValueError("SOL source lacks a qualified reasoning effort")
    if result["default_reasoning_level"] not in EFFORTS:
        raise ValueError("Source default effort is not supported by the pinned client")
    messages = original["model_messages"]
    template = messages["instructions_template"]
    if not isinstance(template, str) or not template.strip():
        raise ValueError("SOL source model instructions are required")
    # 0.128 requires base_instructions and only understands these two message
    # fields. Preserve SOL's actual template, including its variables.
    result["base_instructions"] = template
    result["model_messages"] = {
        name: copy.deepcopy(messages[name])
        for name in ("instructions_template", "instructions_variables")
    }
    # Despite its name, 0.128 gates the ENTIRE reasoning object (including
    # effort) on this legacy flag. Enable serialization, but keep summary=none
    # from SOL metadata; this does not request or claim summary support.
    result["supports_reasoning_summaries"] = True
    # Conservative legacy controller setting, not a model capability claim.
    result["supports_parallel_tool_calls"] = False
    return {"models": [result]}


def project_gpt5_metadata(source):
    """Expose the native historical GPT-5 entry without substituting a model."""
    original = source["model"]
    if (
        original.get("slug") != GPT5_MODEL
        or original.get("supported_in_api") is not True
    ):
        raise ValueError("Expected API-capable native GPT-5 source metadata")
    if (
        not isinstance(original.get("base_instructions"), str)
        or not original["base_instructions"].strip()
    ):
        raise ValueError("Native GPT-5 base instructions are required")
    if {row["effort"] for row in original["supported_reasoning_levels"]} != set(
        GPT5_EFFORTS
    ):
        raise ValueError("Unexpected native GPT-5 reasoning efforts")
    result = copy.deepcopy(original)
    # This entry was hidden in the newer picker, not renamed to a newer model.
    result.update(
        visibility="list",
        upgrade=None,
        default_reasoning_summary="none",
        effective_context_window_percent=95,
        supports_image_detail_original=False,
        supports_search_tool=False,
        web_search_tool_type="text",
    )
    # These old catalog-only fields are not needed by the pinned ModelInfo.
    for name in (
        "reasoning_summary_format",
        "minimal_client_version",
        "available_in_plans",
    ):
        result.pop(name, None)
    return {"models": [result]}


def gpt5_profile(reasoning_effort=None):
    effort = reasoning_effort or DEFAULT_EFFORT
    if effort not in GPT5_EFFORTS:
        raise ValueError(
            "GPT-5 supports minimal/low/medium/high only; no silent effort downgrade"
        )
    source = json.loads(GPT5_SOURCE.read_text())
    catalog = project_gpt5_metadata(source)
    catalog["models"][0]["default_reasoning_level"] = effort
    manifest = {
        "schema_version": "v15.codex-model-profile.1",
        "requested_model": GPT5_MODEL,
        "reasoning_effort": effort,
        "expected_acp_model_id": f"{GPT5_MODEL}[{effort}]",
        "catalog_path": GPT5_TARGET,
        "catalog_sha256": hashlib.sha256(
            json.dumps(catalog, sort_keys=True).encode()
        ).hexdigest(),
        "source": source["provenance"],
        "legacy_controller_profile": {
            "reasoning_summaries": False,
            "legacy_reasoning_serialization_flag": True,
            "parallel_tool_calls": False,
            "unsupported_efforts": ["none", "xhigh", "max", "ultra"],
            "native_base_instructions_preserved": True,
            "context_window": catalog["models"][0]["context_window"],
            "overrides": {
                "visibility": "list",
                "upgrade": None,
                "default_reasoning_summary": "none",
                "effective_context_window_percent": 95,
                "supports_image_detail_original": False,
                "supports_search_tool": False,
                "web_search_tool_type": "text",
                "default_reasoning_level": effort,
            },
        },
    }
    return catalog, manifest


def model_profile(model, reasoning_effort=None):
    if model == GPT5_MODEL:
        return gpt5_profile(reasoning_effort)
    if model != MODEL:
        return None
    effort = reasoning_effort or DEFAULT_EFFORT
    if effort not in EFFORTS:
        raise ValueError(
            "V15 Codex 0.128 SOL profile supports low/medium/high/xhigh only; "
            "max/ultra require a separately qualified client, not silent downgrading"
        )
    source = json.loads(SOURCE.read_text())
    catalog = project_metadata(source)
    digest = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
    manifest = {
        "schema_version": "v15.codex-model-profile.1",
        "requested_model": MODEL,
        "reasoning_effort": effort,
        "expected_acp_model_id": f"{MODEL}[{effort}]",
        "catalog_sha256": digest,
        "catalog_path": TARGET,
        "source": source["provenance"],
        "legacy_controller_profile": {
            "reasoning_summaries": False,
            "legacy_reasoning_serialization_flag": True,
            "parallel_tool_calls": False,
            "unsupported_efforts": [
                row["effort"]
                for row in source["model"]["supported_reasoning_levels"]
                if row["effort"] not in EFFORTS
            ],
            "newer_only_fields": sorted(
                set(source["model"]) - set(FIELDS) - {"model_messages"}
            ),
        },
    }
    return catalog, manifest


def verify_session_model(session, manifest):
    state = getattr(session, "model_state", None)
    expected = manifest["expected_acp_model_id"]
    if not isinstance(state, dict) or state.get("currentModelId") != expected:
        raise RuntimeError(
            "V15 ACP model identity mismatch; refusing to run a different model or effort"
        )
    if expected not in {
        row.get("modelId")
        for row in state.get("availableModels", [])
        if isinstance(row, dict)
    }:
        raise RuntimeError(
            "V15 ACP selected model is missing from the advertised catalog"
        )


def launcher_script(bundled_entry, catalog_path=TARGET):
    """Load the catalog at app-server startup, before ACP calls model/list.

    CODEX_CONFIG only supplies per-thread overrides in codex-acp 0.0.45;
    putting model_catalog_json there alone does not change advertised models.
    This root-owned launcher uses the same pinned npm client, not another Codex.
    """
    if catalog_path not in {TARGET, GPT5_TARGET}:
        raise ValueError("Expected a trusted, model-specific catalog path")
    entry = Path(bundled_entry)
    if (
        not entry.is_absolute()
        or ".." in entry.parts
        or not entry.is_relative_to("/opt/benchflow/js-agents")
    ):
        raise ValueError("Expected the installed, trusted bundled Codex entrypoint")
    if entry.parts[-4:] != ("@openai", "codex", "bin", "codex.js"):
        raise ValueError("Expected @openai/codex/bin/codex.js")
    args = [
        "/opt/benchflow/node/bin/node",
        str(entry),
        "-c",
        f"model_catalog_json={json.dumps(catalog_path)}",
    ]
    return "#!/bin/sh\nexec " + shlex.join(args) + ' "$@"\n'
