"""Pinned OpenHands ACP profiles with operator-selected provider endpoints."""

import json
import asyncio
from pathlib import Path
import shlex
from urllib.parse import urlsplit, unquote

MODEL = "deepseek-v4-pro"
GLM_MODEL = "glm-5.3"
GEMINI_MODEL = "gemini-3.8-flash"
MINIMAX_MODEL = "MiniMax-M3"
GROK_MODEL = "grok-4.6"
MODELS = {
    "deepseek-v4-pro": "DeepSeek-V4-Pro-0813",
    "deepseek-flash": "DeepSeek-V4.1-Flash",
}
CLI_COMMIT = "3ca17446c5d9c1e35e054803478a3501ec251ecf"
CLI_VERSION = "1.16.0"
SDK_VERSION = "1.22.1"
TOOLS_VERSION = "1.22.1"
PREFIX = "/opt/benchflow/openhands-profile"
PYTHON = "/opt/benchflow/openhands-tools/openhands/bin/python"
LAUNCHER = PREFIX + "/launcher.py"


def graceful_close(client):
    """Instance-only EOF handshake; preserve timeout/forced-stop classification."""
    from benchflow.acp.transport import StdioTransport
    from benchflow.acp.container_transport import ContainerTransport
    from benchflow.sandbox.process import DockerProcess

    transport = client._transport
    if isinstance(transport, ContainerTransport) and isinstance(
        transport._cp, DockerProcess
    ):
        target = transport._cp
    elif isinstance(transport, StdioTransport):
        target = transport
    else:
        raise RuntimeError(
            "OpenHands profile requires the pinned Docker/stdio transport"
        )
    original_close = target.close

    async def close():
        process = target._process
        if process is None or process.returncode is not None:
            return
        if process.stdin is not None:
            process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=10)
        except TimeoutError:
            # Never reinterpret forced termination as complete capture.
            await original_close()

    target.close = close


def validate_base_url(base, variable="BASE_URL"):
    """Validate an operator-selected HTTPS API root without logging its value.

    Any host, port and path prefix may be selected by the operator. The trusted
    gateway still pins that destination; task processes cannot select egress.
    """
    message = (
        f"{variable} must be an HTTPS API base URL without credentials, "
        "query, fragment or whitespace; use the API root, not "
        "/chat/completions, /messages or /responses"
    )
    try:
        if (
            not isinstance(base, str)
            or not base
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in base)
            or any(c in base for c in ("\\", "?", "#"))
        ):
            raise ValueError
        url = urlsplit(base)
        port = url.port  # Validate malformed/out-of-range ports now, not in Docker.
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
            or url.netloc.endswith(":")
            or port == 0
            or "%" in url.hostname
        ):
            raise ValueError
        if (
            unquote(url.path)
            .rstrip("/")
            .lower()
            .endswith(("/chat/completions", "/messages", "/responses"))
        ):
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError(message) from None
    return base.rstrip("/")


def provider_config(agent_env, model, effort=None, source_env=None):
    source = source_env or {}
    if model == GROK_MODEL:
        if effort is not None:
            raise ValueError(
                "Grok relay uses provider-default thinking/effort; omit --reasoning-effort"
            )
        key = agent_env.get("GROK_API_KEY") or source.get("GROK_API_KEY")
        if not key:
            raise ValueError("Export GROK_API_KEY for the Grok OpenHands relay profile")
        base = agent_env.get("GROK_BASE_URL") or source.get("GROK_BASE_URL")
        base = validate_base_url(base, "GROK_BASE_URL")
        return {
            "upstream": base,
            "api_key": key,
            "protocol": "openai-completions",
            "expected_model": model,
            "expected_effort": None,
            "expected_thinking": None,
            "service_revision_label": "grok-4.6 (relay model ID, not independently verified weights)",
            "response_model_aliases": ["grok-4.6-build"],
            "agent_profile": "openhands",
            "llm_model": "openai/" + model,
            "client_command": [PYTHON, "-I", "-B", LAUNCHER],
        }
    if model == MINIMAX_MODEL:
        if effort is not None:
            raise ValueError(
                "MiniMax relay uses provider-default thinking/effort; omit --reasoning-effort"
            )
        key = agent_env.get("MINIMAX_API_KEY") or source.get("MINIMAX_API_KEY")
        if not key:
            raise ValueError(
                "Export MINIMAX_API_KEY for the MiniMax OpenHands relay profile"
            )
        base = agent_env.get("MINIMAX_BASE_URL") or source.get("MINIMAX_BASE_URL")
        base = validate_base_url(base, "MINIMAX_BASE_URL")
        return {
            "upstream": base,
            "api_key": key,
            "protocol": "openai-completions",
            "expected_model": model,
            "expected_effort": None,
            "expected_thinking": None,
            "service_revision_label": "MiniMax-M3 (relay model ID, not independently verified weights)",
            "agent_profile": "openhands",
            "llm_model": "openai/" + model,
            "client_command": [PYTHON, "-I", "-B", LAUNCHER],
        }
    if model == GEMINI_MODEL:
        if effort is not None:
            raise ValueError(
                "Gemini relay profile uses provider-default thinking/effort; omit --reasoning-effort"
            )
        key = agent_env.get("GEMINI_API_KEY") or source.get("GEMINI_API_KEY")
        if not key:
            raise ValueError(
                "Export GEMINI_API_KEY for the Gemini OpenHands relay profile"
            )
        base = agent_env.get("GEMINI_BASE_URL") or source.get("GEMINI_BASE_URL")
        base = validate_base_url(base, "GEMINI_BASE_URL")
        return {
            "upstream": base.rstrip("/"),
            "api_key": key,
            "protocol": "openai-completions",
            "expected_model": model,
            "expected_effort": None,
            "expected_thinking": None,
            "service_revision_label": "gemini-3.8-flash (relay model ID, not independently verified weights)",
            "agent_profile": "openhands",
            "llm_model": "openai/" + model,
            "client_command": [PYTHON, "-I", "-B", LAUNCHER],
        }
    if model == GLM_MODEL:
        if effort is not None:
            raise ValueError(
                "GLM relay profile uses thinking=enabled with provider-default effort; omit --reasoning-effort"
            )
        key = agent_env.get("GLM_API_KEY") or source.get("GLM_API_KEY")
        if not key:
            raise ValueError("Export GLM_API_KEY for the GLM OpenHands relay profile")
        base = agent_env.get("GLM_BASE_URL") or source.get("GLM_BASE_URL")
        base = validate_base_url(base, "GLM_BASE_URL")
        return {
            "upstream": base.rstrip("/"),
            "api_key": key,
            "protocol": "openai-completions",
            "expected_model": model,
            "expected_effort": None,
            "expected_thinking": "enabled",
            "service_revision_label": "glm-5.3 (relay model ID, not independently verified weights)",
            "agent_profile": "openhands",
            "llm_model": "openai/" + model,
            "client_command": [PYTHON, "-I", "-B", LAUNCHER],
        }
    if model not in MODELS:
        raise ValueError(
            "OpenHands supports deepseek/deepseek-v4-pro, deepseek/deepseek-flash, openai/glm-5.3, openai/gemini-3.8-flash, openai/MiniMax-M3 or openai/grok-4.6"
        )
    effort = effort or "high"
    if effort not in {"low", "high"}:
        raise ValueError(
            "Pinned OpenHands profile supports explicit DeepSeek low/high effort; no medium equivalence or silent max downgrade"
        )
    key = agent_env.get("DEEPSEEK_API_KEY") or source.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("Export DEEPSEEK_API_KEY for the DeepSeek OpenHands profile")
    base = (
        agent_env.get("DEEPSEEK_BASE_URL")
        or source.get("DEEPSEEK_BASE_URL")
        or "https://api.deepseek.com"
    )
    base = validate_base_url(base, "DEEPSEEK_BASE_URL")
    official = base in {"https://api.deepseek.com", "https://api.deepseek.com/v1"}
    return {
        "upstream": base.rstrip("/"),
        "api_key": key,
        "protocol": "openai-completions",
        "expected_model": model,
        "expected_effort": effort,
        "expected_thinking": "enabled",
        "service_revision_label": (
            MODELS[model]
            if official
            else model + " (relay model ID, not independently verified weights)"
        ),
        "agent_profile": "openhands",
        "client_command": [PYTHON, "-I", "-B", LAUNCHER],
    }


def seed_cli_provider_env(argv, environment):
    """Bridge relay auth for BenchFlow's registered openai/ prefix, this process only."""

    def option(name):
        for i, value in enumerate(argv):
            if value.startswith(name + "="):
                return value.split("=", 1)[1]
            if value == name and i + 1 < len(argv):
                return argv[i + 1]
        return None

    models = {
        "openai/" + m: m for m in (GLM_MODEL, GEMINI_MODEL, MINIMAX_MODEL, GROK_MODEL)
    }
    if option("--agent") != "openhands" or option("--model") not in models:
        return
    cfg = provider_config(
        {}, models[option("--model")], option("--reasoning-effort"), environment
    )
    environment["OPENAI_API_KEY"] = cfg["api_key"]
    environment["OPENAI_BASE_URL"] = cfg["upstream"]


def install_command():
    from benchflow.agents import registry

    if (
        registry._OPENHANDS_CLI_GIT_REV != CLI_COMMIT
        or registry._OPENHANDS_SDK_VERSION != SDK_VERSION
        or registry._OPENHANDS_TOOLS_VERSION != TOOLS_VERSION
    ):
        raise RuntimeError(
            "Installed BenchFlow OpenHands pins changed; review before running V15"
        )
    # Keep the model interpreter and dependencies in a root-owned public runtime
    # tree, not the task home. Installation is trusted and precedes capture.
    return (
        "export UV_TOOL_DIR=/opt/benchflow/openhands-tools "
        "UV_TOOL_BIN_DIR=/opt/benchflow/bin UV_PYTHON_INSTALL_DIR=/opt/benchflow/python "
        "UV_CACHE_DIR=/opt/benchflow/uv-cache; "
        "export PATH=/opt/benchflow/bin:$PATH; "
        + registry.AGENT_INSTALLERS["openhands"]
    )


async def prepare(env, checked, config, public_env, gateway, native_env):
    await checked(env, f"install -d -m 755 -o root -g root {PREFIX}")
    await env.upload_file(Path(__file__).with_name("openhands_launcher.py"), LAUNCHER)
    await env.upload_file(
        Path(__file__).with_name("openhands_shell.sh"), PREFIX + "/shell.sh"
    )
    await checked(
        env,
        f"chown root:root {PREFIX} {LAUNCHER} && chmod 755 {PREFIX} && chmod 444 {LAUNCHER}",
    )
    await checked(
        env, f"chown root:root {PREFIX}/shell.sh && chmod 555 {PREFIX}/shell.sh"
    )
    code = """
import json,sys,os
from importlib.metadata import distribution,version
from pathlib import Path
names=('openhands','openhands-sdk','openhands-tools','litellm')
versions={n:version(n) for n in names}
direct=json.loads(distribution('openhands').read_text('direct_url.json') or '{}')
print(json.dumps({'versions':versions,'cli_commit':direct.get('vcs_info',{}).get('commit_id'),
                  'python':os.path.realpath(sys.executable)}))
"""
    info = json.loads(
        (await checked(env, shlex.join([PYTHON, "-I", "-B", "-c", code]))).stdout
    )
    expected = {
        "openhands": CLI_VERSION,
        "openhands-sdk": SDK_VERSION,
        "openhands-tools": TOOLS_VERSION,
    }
    if (
        any(info["versions"].get(k) != v for k, v in expected.items())
        or info["cli_commit"] != CLI_COMMIT
    ):
        raise RuntimeError(
            "OpenHands installation does not match the V15 pinned profile"
        )
    public_env.update(native_env)
    for key in list(public_env):
        if key.startswith(
            (
                "OPENHANDS_",
                "LLM_",
                "ANTHROPIC_",
                "CODEX_",
                "GLM_",
                "GEMINI_",
                "GOOGLE_",
                "MINIMAX_",
                "GROK_",
            )
        ):
            public_env.pop(key)
    public_env.update(
        LLM_MODEL=config.get("llm_model", "deepseek/" + config["expected_model"]),
        LLM_API_KEY=public_env["OPENAI_API_KEY"],
        LLM_BASE_URL=gateway["base_url"],
        V16_DEEPSEEK_EFFORT=config["expected_effort"] or "",
        DEEPSEEK_BASE_URL=gateway["base_url"],
        OPENHANDS_PERSISTENCE_DIR="/home/agent/.openhands",
        OPENHANDS_CONVERSATIONS_DIR="/home/agent/.openhands/conversations",
        OPENHANDS_WORK_DIR="/root/workspace",
        LITELLM_LOCAL_MODEL_COST_MAP="True",
        LITELLM_LOG="ERROR",
        OTEL_SDK_DISABLED="true",
        DO_NOT_TRACK="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    await checked(
        env,
        "install -d -m 700 -o 65534 -g 65534 /home/agent/.openhands /home/agent/.openhands/conversations "
        "/home/agent/.openhands/cloud /home/agent/.openhands/profiles "
        "/home/agent/.openhands/cache /home/agent/.openhands/cache/jinja",
    )
    # Seed the actual SDK Agent schema (only synthetic token), and verify the
    # selected serializer preserves reasoning across tool calls before prompting.
    await checked(
        env,
        "env "
        + " ".join(shlex.quote(k + "=" + v) for k, v in public_env.items())
        + " "
        + shlex.join([PYTHON, "-I", "-B", LAUNCHER, "--prepare"]),
        timeout_sec=90,
    )
    await checked(env, "chown -R 65534:65534 /home/agent/.openhands")
    return info
