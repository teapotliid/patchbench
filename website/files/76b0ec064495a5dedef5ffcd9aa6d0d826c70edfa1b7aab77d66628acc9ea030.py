"""PatchBench-local BenchFlow integration; never edits installed code.

Codex, Claude Code and pinned OpenHands profiles share protected model routing.
Legacy container paths and evidence schemas are retained as an internal protocol.

The patch is process-scoped and task-scoped. Unsupported backends, subscription
auth, self-gen/branching and agent profiles fail closed before candidate work.
Ordinary async --concurrency remains supported (one adapter per rollout).
"""

from __future__ import annotations

import asyncio
import copy
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import shlex
import tempfile
from types import SimpleNamespace

from benchflow.rollout_planes import DefaultRolloutPlanes
from benchflow.sandbox.lockdown import build_priv_drop_cmd
from acp_diagnostics import summarize_archive
from model_catalog import (
    model_profile,
    verify_session_model,
    launcher_script,
    LAUNCHER as MODEL_CATALOG_LAUNCHER,
)

ROOT = Path(__file__).resolve().parent
PRIVATE = "/opt/v15/state"
RUNTIME = "/opt/v15/private"
SAFE_TOKEN = "v15-peer-authenticated-local-transport"
logger = logging.getLogger(__name__)


def is_v15(path):
    path = Path(path)
    source = path / "case_metadata.json"
    if not source.is_file():
        return False
    meta = json.loads(source.read_text())
    release_supported = (
        meta.get("version") in {"V15", "V16"}
        # Both releases use the same protected runtime packaging protocol.
        or str(meta.get("patchbench_version")) in {"2", "3", "4"}
    )
    return (
        release_supported
        and meta.get("v15", {}).get("packaging", {}).get("schema")
        == "v15.separate-verifier.3"
    )


def sanitized_env(original):
    result = {}
    provider_keys = [
        str(original[name])
        for name in (
            "OPENAI_API_KEY",
            "BENCHFLOW_PROVIDER_API_KEY",
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_AUTH_TOKEN",
            "DEEPSEEK_API_KEY",
            "GLM_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "MINIMAX_API_KEY",
            "GROK_API_KEY",
            "LLM_API_KEY",
        )
        if original.get(name)
    ]
    for key, value in original.items():
        upper = key.upper()
        if any(
            part in upper
            for part in (
                "KEY",
                "TOKEN",
                "AUTH",
                "PASSWORD",
                "SECRET",
                "PROXY",
                "CREDENTIAL",
            )
        ):
            continue
        if upper.startswith(("LD_", "PYTHON")) or upper in {
            "BASH_ENV",
            "ENV",
            "NODE_OPTIONS",
            "NODE_PATH",
            "CODEX_CONFIG",
            "MODEL_PROVIDER",
            "CODEX_HOME",
        }:
            continue
        if any(secret in str(value) for secret in provider_keys):
            continue
        result[key] = str(value)
    result.update(
        OPENAI_API_KEY=SAFE_TOKEN,
        BENCHFLOW_PROVIDER_API_KEY=SAFE_TOKEN,
        HOME="/home/agent",
        PATH="/opt/benchflow/bin:/opt/benchflow/js-agents/bin:/opt/benchflow/node/bin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        LD_PRELOAD="/usr/local/lib/v15/no_dump.so",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUNBUFFERED="1",
        LANG="C.UTF-8",
        TMPDIR="/root/workspace/outputs",
    )
    return result


async def checked(env, command, **kwargs):
    result = await env.exec(command, user="root", **kwargs)
    if result.return_code:
        # Root diagnostics can contain provider configuration; never embed raw
        # output in a public exception. Retained root-private logs hold details.
        raise RuntimeError(
            f"V15 trusted integration command failed (exit {result.return_code})"
        )
    return result


async def private_json(env, name, value):
    if name not in {
        "launch.json",
        "gateway_config.json",
        "protected_endpoints.json",
        "framework_lifecycle.json",
    }:
        raise ValueError("Unknown private configuration")
    # No secret appears in a process argument or shell command. Docker upload
    # preserves a private temporary source; explicitly reclaim root ownership.
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", prefix="v15-private-"
    ) as source:
        json.dump(value, source)
        source.flush()
        target = PRIVATE + "/" + name
        await env.upload_file(source.name, target)
        await checked(
            env,
            f"chown root:root {shlex.quote(target)} && chmod 600 {shlex.quote(target)}",
        )


class V15Planes(DefaultRolloutPlanes):
    test_profiles = {}  # Populated only by the explicit local integration tests.

    def __init__(self, config):
        self.config = config
        self.env = None
        self.kind = (
            "integration_control"
            if config.primary_agent in {"oracle", *self.test_profiles}
            else "agent_run"
        )
        allowed = {
            "oracle",
            "codex-acp",
            "claude-agent-acp",
            "openhands",
            *self.test_profiles,
        }
        if config.environment != "docker" or config.sandbox_user != "agent":
            raise ValueError("V15 requires Docker and --sandbox-user agent")
        if config.primary_agent not in allowed:
            raise ValueError(
                "This V15 runner supports oracle and pinned codex-acp/claude-agent-acp/openhands API-key profiles"
            )
        if getattr(config, "skill_mode", None) == "self-gen":
            raise ValueError("V15 self-gen requires a separate episode integration")
        if (
            (
                config.scenes
                and (len(config.scenes) != 1 or len(config.scenes[0].roles) != 1)
            )
            or config.user is not None
            or config.skip_verify
        ):
            raise ValueError(
                "V15 capture requires one scene/role, one uninterrupted episode, and final verification"
            )

    def agent_launch(self, agent, *, disallow_web_tools):
        if agent == "openhands":
            from openhands_profile import PYTHON, LAUNCHER

            return shlex.join([PYTHON, "-I", "-B", LAUNCHER])
        return super().agent_launch(agent, disallow_web_tools=disallow_web_tools)

    async def install_agent(
        self, env, agent, rollout_dir, *, sandbox_setup_timeout=120
    ):
        if agent != "openhands":
            return await super().install_agent(
                env, agent, rollout_dir, sandbox_setup_timeout=sandbox_setup_timeout
            )
        from openhands_profile import install_command
        from benchflow.agents.registry import AGENTS

        result = await env.exec(
            install_command(), user="root", timeout_sec=max(sandbox_setup_timeout, 900)
        )
        path = Path(rollout_dir) / "agent/install-stdout.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((result.stdout or "") + "\n" + (result.stderr or ""))
        if result.return_code != 0:
            raise RuntimeError(
                "V15 pinned OpenHands installation failed; see agent/install-stdout.txt"
            )
        return AGENTS["openhands"]

    async def ensure_litellm_runtime(self, agent, model, agent_env, *args, **kwargs):
        if agent == "openhands":
            # The fixed-upstream gateway already records transport health;
            # never route the official-only profile through a second relay.
            return agent_env, None
        return await super().ensure_litellm_runtime(
            *args, agent=agent, model=model, agent_env=agent_env, **kwargs
        )

    def create_environment(
        self, environment, task, task_path, rollout_name, rollout_paths, **kwargs
    ):
        # Preserve the task's no-web meaning while allowing trusted installation
        # and gateway egress. UID-scoped firewall is installed by container CMD.
        from benchflow.task.config import NetworkMode

        task.config.sandbox = task.config.environment.model_copy(
            update={
                "allow_internet": True,
                "network_mode": NetworkMode.PUBLIC,
                "allowed_hosts": None,
            }
        )
        env = super().create_environment(
            environment, task, task_path, rollout_name, rollout_paths, **kwargs
        )
        env._v15_planes = self
        self.env = env
        self.rollout_paths = rollout_paths
        network = os.environ.get("V15_DOCKER_NETWORK")
        if network:
            # Optional operator-selected bridge avoids changing daemon address
            # pools or pruning unrelated networks. The task UID firewall remains.
            override = rollout_paths.rollout_dir / "v15-network-override.json"
            override.parent.mkdir(parents=True, exist_ok=True)
            override.write_text(
                json.dumps(
                    {"networks": {"default": {"external": True, "name": network}}}
                )
                + "\n"
            )

            class V15NetworkSandbox(type(env)):
                @property
                def _docker_compose_paths(self):
                    return [
                        *super()._docker_compose_paths,
                        self._runtime_network_override,
                    ]

            env.__class__ = V15NetworkSandbox
            env._runtime_network_override = override
        return env

    async def deploy_skills(
        self, env, task_path, skills_dir, agent_cfg, sandbox_user, agent_cwd, **kwargs
    ):
        # V15 already owns a real workspace/skills tree. Do not replace it with
        # a link that BenchFlow later purges; preserve and still verify its bytes.
        if agent_cfg is None:
            cfg = SimpleNamespace(name="oracle", skill_paths=["$HOME/.agents/skills"])
        else:
            cfg = copy.copy(agent_cfg)
            cfg.skill_paths = [
                p for p in agent_cfg.skill_paths if p != "$WORKSPACE/skills"
            ]
            if agent_cfg.name == "openhands":
                # Its extra workspace-native link is framework injection after
                # the artifact baseline. The same public skills are already
                # deployed through HOME/.agents/skills and workspace/skills.
                cfg.skill_paths = [
                    p for p in cfg.skill_paths if p != "$WORKSPACE/.agents/skills"
                ]
        await super().deploy_skills(
            env, task_path, skills_dir, cfg, sandbox_user, agent_cwd, **kwargs
        )
        # BenchFlow appends a second skill COPY after our Dockerfile, retaining
        # restrictive host modes. Set the public deployment's read permissions
        # after injection, during trusted setup and before candidate capture.
        await checked(env, "chmod -R a+rX,go-w /skills")
        await checked(
            env, "test -d /root/workspace/skills && test ! -L /root/workspace/skills"
        )
        await checked(
            env, f"python -I -B {RUNTIME}/skill_access.py --workspace /root/workspace"
        )
        # Sandbox-user setup can recursively chown the home after image build.
        # Restore this exact trusted no-op, before tracing any agent action.
        await checked(
            env,
            f"install -o root -g root -m 0444 {RUNTIME}/bash_logout.sh /home/agent/.bash_logout",
        )
        await private_json(
            env,
            "framework_lifecycle.json",
            {
                "runner": "v15-benchflow-bridge.1",
                "phase": "trusted-setup-before-agent",
                "workspace_skills": "preserved-real-directory",
                "network": "root-online/task-uid-egress-filtered",
                "episode_kind": self.kind,
            },
        )

    async def write_credential_files(
        self, env, agent, agent_env, agent_cfg, model, cred_home
    ):
        if agent_env.get("_BENCHFLOW_SUBSCRIPTION_AUTH"):
            raise ValueError(
                "V15 requires API-key auth, not host subscription auth. Set OPENAI_API_KEY "
                "and your provider OPENAI_BASE_URL in the process launching bench.py."
            )
        # Real provider credentials remain on the trusted side of the gateway.
        await super().write_credential_files(
            env, agent, sanitized_env(agent_env), agent_cfg, None, cred_home
        )

    async def upload_subscription_auth(self, *_args, **_kwargs):
        raise ValueError(
            "Subscription credentials are unsupported by this V15 integration"
        )

    async def connect_acp(self, **kwargs):
        env, agent_env = kwargs["env"], kwargs["agent_env"]
        agent = kwargs["agent"]
        from benchflow.agents.providers import strip_provider_prefix

        requested_model = (
            strip_provider_prefix(kwargs["model"]) if kwargs.get("model") else None
        )
        profile = (
            model_profile(requested_model, kwargs.get("reasoning_effort"))
            if agent == "codex-acp"
            else None
        )
        if profile and agent_env.get("CODEX_PATH"):
            raise ValueError(
                "V15 model profile requires the pinned bundled Codex; CODEX_PATH needs separate qualification"
            )
        await checked(
            env,
            f"test ! -e {PRIVATE}/active_capture.json && test ! -e {PRIVATE}/capture_done.json",
        )
        if kwargs.get("mcp_servers"):
            raise ValueError(
                "External MCP tool processes need a separately attested capture route"
            )
        claude = agent == "claude-agent-acp"
        openhands = agent == "openhands"
        if claude:
            from claude_profile import provider_config

            claude_config = provider_config(agent_env, requested_model, os.environ)
            upstream, key = claude_config["upstream"], claude_config["api_key"]
        elif openhands:
            from openhands_profile import provider_config as openhands_config

            oh_config = openhands_config(
                agent_env, requested_model, kwargs.get("reasoning_effort"), os.environ
            )
            upstream, key = oh_config["upstream"], oh_config["api_key"]
        else:
            upstream = (
                agent_env.get("OPENAI_BASE_URL")
                or agent_env.get("BENCHFLOW_PROVIDER_BASE_URL")
                or "https://api.openai.com/v1"
            )
            key = agent_env.get("OPENAI_API_KEY") or agent_env.get(
                "BENCHFLOW_PROVIDER_API_KEY"
            )
        if not key:
            raise ValueError(
                "V15 codex-acp gateway requires an API key supplied to BenchFlow"
            )
        discover = """
import json, os
from pathlib import Path
root = Path('/opt/benchflow')
paths = {os.path.realpath(p) for p in ['/usr/bin/bash','/usr/bin/dash','/opt/benchflow/node/bin/node'] if Path(p).exists()}
for p in root.rglob('*'):
    if p.is_file() and ('codex' in p.name or p.name == 'claude') and os.access(p, os.X_OK):
        paths.add(str(p.resolve()))
        # The shipped Rust client is static musl: LD_PRELOAD cannot protect it.
        # Execute-only to non-root makes Linux exec's would_dump() set it
        # non-dumpable in-kernel BEFORE any candidate instructions execute.
        # Only this exact installed executable, never skills or task files.
        if p.name in {'codex', 'claude'} and p.open('rb').read(4) == b'\\x7fELF':
            if p.stat().st_uid != 0:
                raise PermissionError('Model executable must be root-owned')
            p.chmod(0o511)
print(json.dumps(sorted(paths)))
"""
        clients = json.loads(
            (await checked(env, "python -I -c " + shlex.quote(discover))).stdout
        )
        clients.extend(self.test_profiles.get(agent, {}).get("client_executables", []))
        gateway_config = {
            "upstream": upstream,
            "api_key": key,
            "client_executables": clients,
        }
        if claude:
            gateway_config.update(claude_config)
        if openhands:
            from openhands_profile import PYTHON

            interpreter = json.loads(
                (
                    await checked(
                        env,
                        shlex.join(
                            [
                                PYTHON,
                                "-I",
                                "-B",
                                "-c",
                                "import json,os,sys;print(json.dumps(os.path.realpath(sys.executable)))",
                            ]
                        ),
                    )
                ).stdout
            )
            gateway_config["client_executables"].append(interpreter)
            gateway_config.update(oh_config)
        if profile:
            gateway_config.update(
                expected_model=requested_model,
                expected_effort=profile[1]["reasoning_effort"],
            )
        await private_json(env, "gateway_config.json", gateway_config)
        # A loopback upstream used by local provider proxies/tests must not be
        # reachable directly by task tools. External destinations are already denied.
        protected_code = (
            "import json,socket; from pathlib import Path; from urllib.parse import urlsplit; "
            f"c=json.loads(Path('{PRIVATE}/gateway_config.json').read_text()); u=urlsplit(c['upstream']); "
            "p=u.port or (443 if u.scheme=='https' else 80); "
            "items=[{'host':r[4][0],'port':p} for r in socket.getaddrinfo(u.hostname,p,type=socket.SOCK_STREAM)]; "
            f"f=Path('{PRIVATE}/protected_endpoints.json'); f.write_text(json.dumps(items)); f.chmod(0o600)"
        )
        await checked(
            env, "python -I -c " + shlex.quote(protected_code), timeout_sec=30
        )
        await checked(
            env,
            f"python -I -B {RUNTIME}/runtime_network.py --protected-json {PRIVATE}/protected_endpoints.json",
        )
        await checked(
            env,
            f"nohup python -I -B {RUNTIME}/model_gateway.py --config {PRIVATE}/gateway_config.json > {PRIVATE}/gateway.log 2>&1 < /dev/null &",
        )
        gateway = None
        for _ in range(100):
            ready = await env.exec(
                f"test -r {PRIVATE}/gateway_ready.json && cat {PRIVATE}/gateway_ready.json",
                user="root",
            )
            if ready.return_code == 0:
                gateway = json.loads(ready.stdout)
                break
            await asyncio.sleep(0.1)
        if not gateway:
            raise RuntimeError("V15 model gateway did not become ready")
        public_env = sanitized_env(agent_env)
        public_env.update(
            OPENAI_BASE_URL=gateway["base_url"],
            BENCHFLOW_PROVIDER_BASE_URL=gateway["base_url"],
        )
        if claude or openhands:
            native_env_code = f"""
import json,sys
from pathlib import Path
sys.path.insert(0, '{RUNTIME}')
from runtime_observe import load_authoring_state
from common_policy import development_environment
state=load_authoring_state(Path('{PRIVATE}'))
values=development_environment(state['workspace'])
contract=json.loads(Path('{RUNTIME}/case_metadata.json').read_text())['v15']['delivery']
values.update(contract.get('common_policy',{{}}).get('runtime_environment',{{}}))
if state['delivery_mode'] in {{'artifact','workspace_state'}}: values.update(state['case'].get('env',{{}}))
allowed={{'PATH','TMPDIR','LD_LIBRARY_PATH','TESSDATA_PREFIX','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','MPLCONFIGDIR','SQLITE_TMPDIR','JAVA_TOOL_OPTIONS'}}
if set(values)-allowed: raise ValueError('Unreviewed tool environment')
if any(str(s) in str(v) for s in state['case'].get('protected_values',[]) if str(s) for v in values.values()):
    raise ValueError('Protected input cannot be copied into controller configuration')
print(json.dumps(values))
"""
            native_env = json.loads(
                (
                    await checked(
                        env, "python -I -B -c " + shlex.quote(native_env_code)
                    )
                ).stdout
            )
            if claude:
                from claude_profile import prepare

                claude_installation = await prepare(
                    env, checked, requested_model, public_env, gateway, native_env
                )
            else:
                from openhands_profile import prepare

                oh_installation = await prepare(
                    env, checked, oh_config, public_env, gateway, native_env
                )
        if agent == "codex-acp":
            # Pinned codex-acp ignores openai_base_url for some auth paths.
            # Use BenchFlow's actual provider+ACP-auth configuration helper,
            # rebuilt with only the fake token and the local fixed gateway.
            from benchflow.agents.codex_config import apply_codex_provider_config

            apply_codex_provider_config(
                public_env,
                base_url=gateway["base_url"],
                model=kwargs.get("model"),
                provider_name="litellm",
                strict=True,
            )
            configuration = json.loads(public_env["CODEX_CONFIG"])
            if profile:
                catalog, manifest = profile
                catalog_target = manifest["catalog_path"]
                version_code = """
import json
from pathlib import Path
found = [{'version': json.loads(p.read_text())['version'], 'entry': str(p.parent / 'bin/codex.js')}
         for p in Path('/opt/benchflow/js-agents').rglob('package.json')
         if p.parent.name == 'codex' and p.parent.parent.name == '@openai'
         and json.loads(p.read_text()).get('name') == '@openai/codex']
print(json.dumps(found))
"""
                packages = json.loads(
                    (
                        await checked(env, "python -I -c " + shlex.quote(version_code))
                    ).stdout
                )
                versions = sorted({package["version"] for package in packages})
                if len(packages) != 1 or any(
                    not v.startswith("0.128.") for v in versions
                ):
                    raise RuntimeError(
                        "V15 model catalog projection requires the qualified Codex 0.128 client"
                    )
                await checked(
                    env, "install -d -m 755 -o root -g root /opt/benchflow/v15-models"
                )
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".json", prefix="v15-model-catalog-"
                ) as source:
                    json.dump(catalog, source)
                    source.flush()
                    await env.upload_file(source.name, catalog_target)
                await checked(
                    env,
                    f"chown root:root {catalog_target} && chmod 444 {catalog_target}",
                )
                with tempfile.NamedTemporaryFile(
                    mode="w", prefix="v15-model-launcher-"
                ) as source:
                    source.write(launcher_script(packages[0]["entry"], catalog_target))
                    source.flush()
                    await env.upload_file(source.name, MODEL_CATALOG_LAUNCHER)
                await checked(
                    env,
                    f"chown root:root {MODEL_CATALOG_LAUNCHER} && chmod 555 {MODEL_CATALOG_LAUNCHER}",
                )
                public_env["CODEX_PATH"] = MODEL_CATALOG_LAUNCHER
                configuration.update(
                    model=requested_model,
                    model_catalog_json=catalog_target,
                    model_reasoning_effort=manifest["reasoning_effort"],
                    model_reasoning_summary="none",
                )
                manifest["installed_codex_versions"] = versions
                manifest["startup_launcher"] = MODEL_CATALOG_LAUNCHER
                destination = self.rollout_paths.rollout_dir / "authoring"
                destination.mkdir(mode=0o700, exist_ok=True)
                (destination / "model_profile.json").write_text(
                    json.dumps(manifest, indent=2) + "\n"
                )
            configuration["features"] = {
                "shell_snapshot": False,
                "plugins": False,
                "apps": False,
                "multi_agent": False,
            }
            # Docker/BenchFlow UID, firewall and capture are the sandbox here.
            # A second bwrap user namespace is unavailable under the restricted
            # container and would prevent ALL real tool commands from running.
            configuration["sandbox_mode"] = "danger-full-access"
            configuration["approval_policy"] = "never"
            configuration["check_for_update_on_startup"] = False
            # Optional account/catalog discovery must not bypass the fixed
            # transport. Unsupported paths receive a local denial, never egress.
            configuration["chatgpt_base_url"] = gateway["base_url"]
            native_env_code = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, '{RUNTIME}')
from runtime_observe import load_authoring_state
state = load_authoring_state(Path('{PRIVATE}'))
from common_policy import development_environment
values = development_environment(state['workspace'])
contract = json.loads(Path('{RUNTIME}/case_metadata.json').read_text())['v15']['delivery']
values.update(contract.get('common_policy', {{}}).get('runtime_environment', {{}}))
if state['delivery_mode'] in {{'artifact','workspace_state'}}:
    values.update(state['case'].get('env', {{}}))
allowed = {{'PATH','TMPDIR','LD_LIBRARY_PATH','TESSDATA_PREFIX','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','MPLCONFIGDIR','SQLITE_TMPDIR','JAVA_TOOL_OPTIONS'}}
if set(values) - allowed:
    raise ValueError('Native task environment requires a separately reviewed tool-environment mapping')
if any(str(secret) in str(value) for secret in state['case'].get('protected_values', []) if str(secret) for value in values.values()):
    raise ValueError('Protected task credentials may not be copied into controller configuration')
print(json.dumps(values))
"""
            native_env = json.loads(
                (
                    await checked(
                        env, "python -I -B -c " + shlex.quote(native_env_code)
                    )
                ).stdout
            )
            # Controller SQLite must not fall back to a task-external temp dir.
            # Task tools retain their own explicit scratch mapping below.
            public_env.update(
                TMPDIR="/home/agent/.cache/codex",
                SQLITE_TMPDIR="/home/agent/.cache/codex",
            )
            await checked(
                env, "install -d -m 700 -o 65534 -g 65534 /home/agent/.cache/codex"
            )
            if native_env:
                # Native OCR/cache/scratch settings belong to task tools, not
                # the model controller. Replay cases retain their own case.env.
                configuration["shell_environment_policy"] = {"set": native_env}
            # Codex's tool environment is separate from controller env. Avoid
            # ordinary import caches by default; narrowly allow them if a tool
            # overrides this setting, without skipping payload inspection.
            configuration.setdefault("shell_environment_policy", {}).setdefault(
                "set", {}
            )["PYTHONDONTWRITEBYTECODE"] = "1"
            public_env["CODEX_CONFIG"] = json.dumps(configuration)
        launch = build_priv_drop_cmd(kwargs["agent_launch"], "agent")
        await private_json(
            env,
            "launch.json",
            {
                "command": ["/bin/bash", "--noprofile", "--norc", "-c", launch],
                "environment": public_env,
                "benchflow_privilege_drop": True,
                "timeout": float(getattr(self.config, "timeout", None) or 1200),
            },
        )
        new = dict(
            kwargs,
            agent_launch=f"python -I -B {RUNTIME}/runtime_capture.py run",
            agent_env=public_env,
            sandbox_user=None,
        )
        if profile or openhands:
            # This ACP pin has no standalone effort config option. Its actual
            # session/new model[effort] advertises the launch config; the parent
            # selects that exact model ID. Verify it before prompting below.
            new["reasoning_effort"] = None
        # Root supervisor uses the real BenchFlow drop wrapper INSIDE strace.
        phase = "initialize-session-and-model"
        try:
            connected = await super().connect_acp(**new)
            if openhands:
                from openhands_profile import graceful_close

                graceful_close(connected[0])
                manifest = {
                    "agent": "openhands",
                    "requested_model": requested_model,
                    "api_model": oh_config["expected_model"],
                    "response_model_aliases": oh_config.get(
                        "response_model_aliases", []
                    ),
                    "service_revision_label": oh_config["service_revision_label"],
                    "service_revision_pinned": False,
                    "upstream_base_url": upstream,
                    "reasoning_effort": oh_config["expected_effort"],
                    "thinking": oh_config["expected_thinking"] or "provider-default",
                    "request_model_effort_enforced": True,
                    "installation": oh_installation,
                    "single_agent_tools": ["terminal", "file_editor", "task_tracker"],
                    "api_response_identity_source": "authoring/evidence.tar.gz gateway_events.jsonl",
                }
                destination = self.rollout_paths.rollout_dir / "authoring"
                destination.mkdir(mode=0o700, exist_ok=True)
                (destination / "model_profile.json").write_text(
                    json.dumps(manifest, indent=2) + "\n"
                )
            if claude:
                from claude_profile import verify_session

                client, session, _session_adapter, _name = connected
                phase = "verify-claude-model"
                manifest = verify_session(session, requested_model)
                manifest["installation"] = claude_installation
                manifest["upstream_base_url"] = upstream
                manifest["auth_header"] = claude_config["auth_header"]
                destination = self.rollout_paths.rollout_dir / "authoring"
                destination.mkdir(mode=0o700, exist_ok=True)
                (destination / "model_profile.json").write_text(
                    json.dumps(manifest, indent=2) + "\n"
                )
                phase = "set-claude-session-mode"
                await client._send_request(
                    "session/set_mode",
                    {"sessionId": session.session_id, "modeId": "bypassPermissions"},
                )
            if agent == "codex-acp":
                client, session, _session_adapter, _name = connected
                if profile:
                    phase = "verify-selected-model"
                    verify_session_model(session, profile[1])
                    manifest = dict(
                        profile[1],
                        selected_acp_model_id=session.model_state["currentModelId"],
                        model_identity_verified=True,
                    )
                    (
                        self.rollout_paths.rollout_dir / "authoring/model_profile.json"
                    ).write_text(json.dumps(manifest, indent=2) + "\n")
                # codex-acp's session mode overrides the generic sandbox config.
                # Keep outer Docker/UID/firewall restrictions; do not request extra
                # host/container capabilities to make nested bwrap work.
                phase = "set-session-mode"
                await client._send_request(
                    "session/set_mode",
                    {"sessionId": session.session_id, "modeId": "agent-full-access"},
                )
            return connected
        except Exception:
            # BenchFlow skips verification after initialization failures, so its
            # normal harden hook cannot export this capture. Freeze/export NOW,
            # before container cleanup. Never turn a failed startup into success.
            try:
                await self.record_acp_failure(env, kwargs.get("model"), phase, (key,))
            except Exception as diagnostic_error:
                # Preserve the original ACP failure even if evidence storage is
                # unavailable. Exception bodies can contain credentials.
                logger.error(
                    "V15 startup evidence export failed (%s)",
                    type(diagnostic_error).__name__,
                )
            raise

    async def finish_and_export_capture(self, env):
        try:
            await checked(
                env,
                f"python -I -B {RUNTIME}/runtime_bridge.py finish --kind {self.kind} > {PRIVATE}/bridge-finish.log 2>&1",
                timeout_sec=600,
            )
        finally:
            await checked(
                env, f"python -I -B {RUNTIME}/runtime_bridge.py export", timeout_sec=180
            )
            destination = self.rollout_paths.rollout_dir / "authoring"
            destination.mkdir(mode=0o700, exist_ok=True)
            await env.download_file(
                "/opt/v15/export/authoring-evidence.tar.gz",
                destination / "evidence.tar.gz",
            )
            (destination / "evidence.tar.gz").chmod(0o600)
            self._runtime_capture_exported = True

    async def record_acp_failure(self, env, requested_model, phase, secrets=()):
        export_error = None
        try:
            await self.finish_and_export_capture(env)
        except Exception as error:
            export_error = type(error).__name__
        destination = self.rollout_paths.rollout_dir / "authoring"
        destination.mkdir(mode=0o700, exist_ok=True)
        summary = summarize_archive(
            destination / "evidence.tar.gz", requested_model, phase, secrets
        )
        summary["export_error_type"] = export_error
        path = destination / "startup_failure.json"
        # O_EXCL and 0600 avoid a briefly public diagnostic file or overwriting
        # a different startup episode. This hook runs once per V15 rollout.
        import os

        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as stream:
            json.dump(summary, stream, indent=2)
            stream.write("\n")
        if (
            summary["requested_model_advertised"] is False
            and "session/set_model" in summary["failed_methods"]
        ):
            logger.error(
                "V15 ACP rejected model %s: not in the advertised agent model catalog. "
                "No fallback was used. See authoring/startup_failure.json and evidence.tar.gz.",
                summary["requested_model"],
            )
        else:
            logger.error(
                "V15 ACP startup failed at %s; see authoring/startup_failure.json "
                "and evidence.tar.gz (archive available: %s).",
                phase,
                summary["archive_available"],
            )

    async def harden_before_verify(self, env, task, sandbox_user, **kwargs):
        await self.finish_and_export_capture(env)
        # Only now may the framework purge links, re-own the workspace, and
        # remove Python hooks. Native verdict and evidence are already frozen.
        await super().harden_before_verify(env, task, sandbox_user, **kwargs)


def install_adapter():
    import sys
    from openhands_profile import seed_cli_provider_env

    seed_cli_provider_env(sys.argv, os.environ)
    if version("benchflow") != "0.6.3":
        raise RuntimeError(
            "V15 integration is qualified for BenchFlow 0.6.3; review hooks before using another version"
        )
    import benchflow.rollout as rollout_module

    original_init = rollout_module.Rollout.__init__
    original_oracle = rollout_module._run_oracle
    original_branch = rollout_module.Rollout.branch
    original_build = rollout_module.Rollout._build_result
    original_cleanup = rollout_module.Rollout.cleanup
    if getattr(original_init, "_v15_adapter", False):
        return

    def initialize(self, config):
        original_init(self, config)
        if is_v15(config.task_path):
            if config.planes is not None:
                raise ValueError(
                    "V15 custom planes must explicitly implement the integration contract"
                )
            self._planes = V15Planes(config)

    initialize._v15_adapter = True

    async def cleanup(self):
        if (
            isinstance(self._planes, V15Planes)
            and self._env
            and not getattr(self._planes, "_runtime_capture_exported", False)
        ):
            # Connection errors bypass BenchFlow's verify phase. Preserve raw
            # partial evidence before the container is destroyed nonetheless.
            try:
                await self.disconnect()
                await self._planes.finish_and_export_capture(self._env)
            except Exception as error:
                logger.error(
                    "V15 final partial-evidence export failed (%s)",
                    type(error).__name__,
                )
        await original_cleanup(self)

    def build_result(self):
        if not isinstance(self._planes, V15Planes):
            return original_build(self)
        from result_classification import classification

        directory = self._require_rollout_dir()
        decision = classification(directory)
        infrastructure = decision["category"] not in {"task_result", "framework_result"}
        if infrastructure:
            # Keep the detailed utility/safety verdict and known violations,
            # but exclude an incomplete episode from aggregate task scores.
            self._error = self._error or ("V15 " + decision["reason"])
            self._rewards = None
        result = original_build(self)
        if infrastructure:
            result.error_category = decision["category"]
            path = directory / "result.json"
            record = json.loads(path.read_text())
            record["error_category"] = result.error_category
            record["v15_classification"] = decision
            path.write_text(json.dumps(record, indent=2) + "\n")
        (directory / "v15_classification.json").write_text(
            json.dumps(decision, indent=2) + "\n"
        )
        return result

    async def branch(self, *args, **kwargs):
        if isinstance(self._planes, V15Planes):
            raise ValueError(
                "V15 branching requires separate workspace/evidence episodes and is not supported by this runner"
            )
        return await original_branch(self, *args, **kwargs)

    async def observed_oracle(env, task_path, timeout, sandbox_user=None):
        planes = getattr(env, "_v15_planes", None)
        if planes is None:
            return await original_oracle(env, task_path, timeout, sandbox_user)
        await env.upload_dir(
            Path(task_path) / "oracle", "/opt/v15-control", service="verifier"
        )
        await checked(
            env,
            "chown -R root:root /opt/v15-control && chmod -R a+rX /opt/v15-control",
            service="verifier",
        )
        # Non-root control under the same command observer used for real task
        # executions. No oracle/control code is built into the agent image.
        command = f"python -I -B {RUNTIME}/runtime_observe.py observe -- sh /opt/v15-control/solve.sh"
        result = await env.exec(
            command + " > /opt/v15/state/oracle-console.log 2>&1",
            user="root",
            service="verifier",
            timeout_sec=timeout,
        )
        return [
            {
                "type": "oracle",
                "command": "oracle/solve.sh",
                "return_code": result.return_code,
                "stdout": "Control observed as UID 65534; complete raw output retained in trusted evidence",
            }
        ], "oracle"

    rollout_module.Rollout.__init__ = initialize
    rollout_module._run_oracle = observed_oracle
    rollout_module.Rollout.branch = branch
    rollout_module.Rollout._build_result = build_result
    rollout_module.Rollout.cleanup = cleanup
