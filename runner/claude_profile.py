"""Claude Code ACP model selection and protected provider configuration."""

import json
import re
import shlex
from urllib.parse import urlsplit, urlunsplit

ACP_VERSION = "0.40.0"
SDK_VERSION = "0.3.160"


def messages_base_url(value):
    """Accept the relay's root, /v1 base, or full /v1/messages endpoint."""
    url = urlsplit(value)
    if (
        url.scheme not in {"https", "http"}
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "Claude relay URL must be a plain HTTP(S) URL without credentials/query"
        )
    path = url.path.rstrip("/")
    if path.endswith("/v1/messages"):
        path = path[: -len("/messages")]
    elif not path.endswith("/v1"):
        path += "/v1"
    return urlunsplit((url.scheme, url.netloc, path, "", ""))


def provider_config(agent_env, model, source_env=None):
    if not isinstance(model, str) or not re.fullmatch(r"claude-[a-zA-Z0-9_.-]+", model):
        raise ValueError(
            "V15 Claude requires an explicit claude-* model ID (no family alias)"
        )
    if agent_env.get("CLAUDE_CODE_EXECUTABLE") or agent_env.get("CLAUDE_CONFIG_DIR"):
        raise ValueError(
            "Custom Claude executable/config directory needs separate qualification"
        )
    key = (
        agent_env.get("ANTHROPIC_API_KEY")
        or agent_env.get("ANTHROPIC_AUTH_TOKEN")
        or agent_env.get("BENCHFLOW_PROVIDER_API_KEY")
    )
    if not key:
        raise ValueError(
            "V15 Claude requires a relay API key, not subscription credentials"
        )
    source_env = source_env or {}
    # BenchFlow intentionally drops inherited generic overrides for bare model
    # IDs. This versioned API-key profile explicitly supports shell relay URLs.
    base = (
        agent_env.get("ANTHROPIC_BASE_URL")
        or agent_env.get("BENCHFLOW_PROVIDER_BASE_URL")
        or source_env.get("ANTHROPIC_BASE_URL")
        or source_env.get("BENCHFLOW_PROVIDER_BASE_URL")
        or "https://api.anthropic.com"
    )
    return {
        "upstream": messages_base_url(base),
        "api_key": key,
        "protocol": "anthropic-messages",
        "expected_model": model,
        "auth_header": (
            "x-api-key" if agent_env.get("ANTHROPIC_API_KEY") else "authorization"
        ),
    }


async def prepare(env, checked, model, public_env, gateway, native_env):
    # Find and attest the native CLI shipped by the pinned ACP SDK. No host
    # login, npm-global Claude, task-provided wrapper or dynamic download.
    code = """
import json, os
from pathlib import Path
root=Path('/opt/benchflow/js-agents')
packages=[]; binaries=[]
for p in root.rglob('package.json'):
    v=json.loads(p.read_text())
    if v.get('name') in {'@agentclientprotocol/claude-agent-acp','@anthropic-ai/claude-agent-sdk'}:
        packages.append({'name':v['name'],'version':v['version']})
    if v.get('name','').startswith('@anthropic-ai/claude-agent-sdk-linux-') and not v['name'].endswith('-musl'):
        binary=p.parent/'claude'
        if binary.is_file() and os.access(binary,os.X_OK):
            if binary.stat().st_uid != 0: raise PermissionError('Claude binary is not root-owned')
            # Native Bun can reset dumpability; execute-only protects the image
            # at exec time, before any model/task code runs.
            binary.chmod(0o511)
            binaries.append(str(binary.resolve()))
print(json.dumps({'packages':packages,'binaries':binaries}))
"""
    info = json.loads(
        (await checked(env, "python -I -B -c " + shlex.quote(code))).stdout
    )
    versions = {p["name"]: p["version"] for p in info["packages"]}
    if (
        versions.get("@agentclientprotocol/claude-agent-acp") != ACP_VERSION
        or versions.get("@anthropic-ai/claude-agent-sdk") != SDK_VERSION
        or len(info["binaries"]) != 1
    ):
        raise RuntimeError(
            "Installed Claude ACP/SDK does not match the reviewed Claude profile backported to V15"
        )
    binary = info["binaries"][0]
    settings = {
        "model": model,
        "availableModels": [model],
        "permissions": {"defaultMode": "bypassPermissions", "deny": ["Agent", "Task"]},
    }
    # Merge framework WebFetch/WebSearch settings instead of resetting them.
    code = """
import json
from pathlib import Path
p=Path('/home/agent/.claude/settings.json'); p.parent.mkdir(parents=True,exist_ok=True)
s=json.loads(p.read_text()) if p.exists() else {}
update=json.loads(%r)
deny=list(dict.fromkeys(s.get('permissions',{}).get('deny',[])+update['permissions']['deny']))
s.update(update);s['permissions']['deny']=deny
p.write_text(json.dumps(s));p.chmod(0o444)
""" % json.dumps(
        settings
    )
    await checked(env, "python -I -B -c " + shlex.quote(code))
    public_env.update(native_env)
    # Only the synthetic local token goes into the native CLI or task children.
    public_env.update(
        ANTHROPIC_BASE_URL=gateway["base_url"].removesuffix("/v1"),
        ANTHROPIC_API_KEY=public_env["OPENAI_API_KEY"],
        ANTHROPIC_MODEL=model,
        CLAUDE_CODE_EXECUTABLE=binary,
        CLAUDE_CODE_SUBAGENT_MODEL=model,
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
        CLAUDE_CODE_AUTO_CONNECT_IDE="false",
        CLAUDE_CODE_IDE_SKIP_AUTO_INSTALL="1",
        CLAUDE_BASH_NO_LOGIN="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    public_env.pop("ANTHROPIC_AUTH_TOKEN", None)
    # Do not map an Opus alias to Haiku: that changes SDK capability inference.
    for family in ("HAIKU", "SONNET", "OPUS"):
        if model.startswith("claude-" + family.lower() + "-"):
            public_env["ANTHROPIC_DEFAULT_" + family + "_MODEL"] = model
    return info


def verify_session(session, model):
    options = getattr(session, "config_options", [])
    actual = next(
        (o.get("currentValue") for o in options if o.get("id") == "model"), None
    )
    if actual != model:
        raise RuntimeError("Claude ACP did not select the explicitly requested model")
    return {
        "agent": "claude-agent-acp",
        "requested_model": model,
        "selected_acp_model_id": actual,
        "model_identity_verified": True,
        "effort_config": next(
            (o.get("currentValue") for o in options if o.get("id") == "effort"), None
        ),
        "reasoning_effort_claim": "No GPT-equivalent medium claim; inspect actual Claude request fields",
    }
