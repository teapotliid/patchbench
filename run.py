#!/usr/bin/env python3
"""Small user-facing launcher; evaluation still runs through the V4 adapter."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import getpass
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runner"))
from openhands_profile import provider_config, validate_base_url
from model_catalog import model_profile

AGENTS = ("codex-acp", "claude-agent-acp", "openhands")
CONDITIONS = ("with_SG", "without_SG")
PROFILE_FIELDS = {"agent", "model", "base_url", "reasoning_effort", "concurrency"}
PREFIXES = (
    "OPENAI",
    "ANTHROPIC",
    "DEEPSEEK",
    "GLM",
    "GEMINI",
    "MINIMAX",
    "GROK",
    "GOOGLE",
    "LLM",
    "BENCHFLOW_PROVIDER",
)
OPENHANDS_PREFIXES = {
    "deepseek/deepseek-v4-pro": "DEEPSEEK",
    "deepseek/deepseek-flash": "DEEPSEEK",
    "openai/glm-5.3": "GLM",
    "openai/gemini-3.8-flash": "GEMINI",
    "openai/MiniMax-M3": "MINIMAX",
    "openai/grok-4.6": "GROK",
}


def config_path():
    directory = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return directory / "patchbench/config.json"


def provider_prefix(profile):
    if profile["agent"] == "codex-acp":
        return "OPENAI"
    if profile["agent"] == "claude-agent-acp":
        return "ANTHROPIC"
    try:
        return OPENHANDS_PREFIXES[profile["model"]]
    except KeyError:
        raise ValueError(
            "OpenHands model is not in this release's qualified profiles; see README."
        ) from None


def validate_profile(profile):
    if not isinstance(profile, dict) or set(profile) - PROFILE_FIELDS:
        raise ValueError(
            "Config accepts only agent/model/base_url/reasoning_effort/concurrency; never put API keys in it."
        )
    if profile.get("agent") not in AGENTS:
        raise ValueError("Select codex-acp, claude-agent-acp or openhands.")
    model = profile.get("model")
    if not isinstance(model, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._/-]*", model
    ):
        raise ValueError("Enter an explicit model ID without spaces or shell syntax.")
    base = validate_base_url(profile.get("base_url"), "base_url")
    concurrency = profile.get("concurrency", 1)
    if type(concurrency) is not int or concurrency < 1:
        raise ValueError("concurrency must be a positive integer; start with 1.")
    effort = profile.get("reasoning_effort") or None
    result = dict(
        profile, base_url=base, concurrency=concurrency, reasoning_effort=effort
    )
    prefix = provider_prefix(result)
    if result["agent"] == "openhands":
        provider_config(
            {prefix + "_API_KEY": "validation-only", prefix + "_BASE_URL": base},
            model.split("/", 1)[1],
            effort,
        )
    elif result["agent"] == "claude-agent-acp":
        if not model.startswith("claude-") or effort:
            raise ValueError(
                "Claude requires an explicit claude-* ID; leave reasoning_effort empty in this launcher."
            )
    elif effort:
        if model_profile(model, effort) is None:
            raise ValueError(
                "Explicit Codex effort is qualified here for gpt-5 and gpt-5.6-sol; otherwise leave it empty."
            )
    return result


def check_config_location(path):
    if path.is_symlink():
        raise ValueError("Config must not be a symlink.")
    if path.resolve().is_relative_to(ROOT):
        raise ValueError(
            "Keep your config outside the repository (default: ~/.config/patchbench/config.json)."
        )


def load_profile(path):
    check_config_location(path)
    if not path.is_file():
        raise ValueError("No profile found. Run: python run.py configure")
    info = path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError(
            "Profile must be owned by you and private: chmod 600 <config-path>"
        )
    try:
        raw = json.loads(path.read_text())
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Profile is not valid UTF-8 JSON; re-run configure.") from None
    return validate_profile(raw)


def configure(args):
    path = args.config.expanduser().absolute()
    check_config_location(path)
    if (
        path.exists()
        and input("Replace existing profile? [y/N] ").strip().lower() != "y"
    ):
        return 0
    print("Agent choices: codex-acp / claude-agent-acp / openhands")
    agent = args.agent or input("Agent [codex-acp]: ").strip() or "codex-acp"
    defaults = {
        "codex-acp": "gpt-5.5",
        "claude-agent-acp": "claude-haiku-4-5-20251001",
        "openhands": "deepseek/deepseek-flash",
    }
    model = (
        args.model
        or input(f"Model [{defaults.get(agent, '')}]: ").strip()
        or defaults.get(agent, "")
    )
    default_base = (
        "https://api.openai.com/v1"
        if agent == "codex-acp"
        else (
            "https://api.anthropic.com"
            if agent == "claude-agent-acp"
            else "https://api.deepseek.com" if model.startswith("deepseek/") else ""
        )
    )
    base = (
        args.base_url
        or input(f"HTTPS API base [{default_base}]: ").strip()
        or default_base
    )
    effort = args.reasoning_effort
    if effort is None:
        effort = (
            input(
                "Reasoning effort [empty = harness default; DeepSeek supports low/high]: "
            ).strip()
            or None
        )
    profile = validate_profile(
        dict(
            agent=agent,
            model=model,
            base_url=base,
            reasoning_effort=effort,
            concurrency=args.concurrency,
        )
    )
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(profile, stream, indent=2)
        stream.write("\n")
    print(f"Profile saved outside the checkout: {path}")
    print(
        "No API key was requested or stored. Each run prompts securely unless PATCHBENCH_API_KEY is set."
    )
    return 0


def task_names():
    return {
        row["task_id"]
        for row in json.loads((ROOT / "manifest.json").read_text())["tasks"]
    }


def child_environment(profile, key, source):
    environment = dict(source)
    for prefix in PREFIXES:
        for suffix in ("API_KEY", "BASE_URL", "AUTH_TOKEN"):
            environment.pop(prefix + "_" + suffix, None)
    for name in ("PATCHBENCH_API_KEY", "GH_TOKEN", "GITHUB_TOKEN", "GITHUB_PAT"):
        environment.pop(name, None)
    prefix = provider_prefix(profile)
    environment[prefix + "_API_KEY"] = key
    environment[prefix + "_BASE_URL"] = profile["base_url"]
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return environment


def run_command(profile, condition, task, concurrency, jobs):
    command = [
        sys.executable,
        "-u",
        "-B",
        str(ROOT / "bench.py"),
        "eval",
        "run",
        "--tasks-dir",
        str(ROOT / condition),
        "--agent",
        profile["agent"],
        "--model",
        profile["model"],
        "--sandbox",
        "docker",
        "--sandbox-user",
        "agent",
        "--skill-mode",
        "with-skill",
        "--concurrency",
        str(concurrency),
        "--jobs-dir",
        str(jobs),
    ]
    if task:
        command.extend(["--include", task])
    if profile["reasoning_effort"]:
        command.extend(["--reasoning-effort", profile["reasoning_effort"]])
    return command


def run_tasks(args):
    profile = load_profile(args.config.expanduser().absolute())
    if args.task and args.task not in task_names():
        raise ValueError("Unknown task slug; use python run.py list.")
    concurrency = (
        profile["concurrency"] if args.concurrency is None else args.concurrency
    )
    if concurrency < 1:
        raise ValueError("concurrency must be positive.")
    conditions = CONDITIONS if args.condition == "both" else (args.condition,)
    stamp = (
        datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:6]
    )
    label = re.sub(r"[^A-Za-z0-9_.-]", "_", profile["model"])
    base = (
        args.jobs_dir.expanduser().absolute()
        if args.jobs_dir
        else ROOT / "jobs" / f"{stamp}-{label}"
    )
    commands = []
    for condition in conditions:
        jobs = base / condition
        if jobs.exists() and not args.resume:
            raise ValueError(
                "Jobs directory exists; choose a new directory or explicitly use --resume for unchanged tasks/config."
            )
        commands.append(
            (condition, run_command(profile, condition, args.task, concurrency, jobs))
        )
    if args.dry_run:
        for condition, command in commands:
            print(f"[{condition}] {shlex.join(command)}")
        print(
            "Dry run only: no key requested, no endpoint printed, no API calls or Docker changes."
        )
        return 0
    prefix = provider_prefix(profile)
    key = os.environ.get("PATCHBENCH_API_KEY") or os.environ.get(prefix + "_API_KEY")
    if not key:
        if not sys.stdin.isatty():
            raise ValueError(
                "Non-interactive run requires PATCHBENCH_API_KEY in the environment."
            )
        key = getpass.getpass("Model API key (hidden, not saved): ")
    if not key or any(character.isspace() for character in key):
        raise ValueError("API key must be nonempty and contain no whitespace.")
    environment = child_environment(profile, key, os.environ)
    final_status = 0
    for condition, command in commands:
        print(
            f"[{condition}] {profile['agent']} / {profile['model']} / concurrency={concurrency}",
            flush=True,
        )
        result = subprocess.run(command, cwd=ROOT, env=environment)
        code = result.returncode
        print(
            f"[{condition}] exit code: {code}; local results: {base / condition}",
            flush=True,
        )
        if code not in (0, 1):
            return 130 if code == -2 else (code if code > 0 else 2)
        final_status = max(final_status, code)
    return final_status


def doctor():
    checks = [("Python >= 3.12", sys.version_info >= (3, 12))]
    try:
        checks.append(("BenchFlow == 0.6.3", version("benchflow") == "0.6.3"))
    except PackageNotFoundError:
        checks.append(("BenchFlow installed (pip install -r requirements.txt)", False))
    for label, command in (
        ("Docker daemon accessible", ["docker", "info"]),
        ("Docker Compose v2 available", ["docker", "compose", "version"]),
    ):
        try:
            checks.append(
                (
                    label,
                    subprocess.run(command, capture_output=True, timeout=20).returncode
                    == 0,
                )
            )
        except (OSError, subprocess.TimeoutExpired):
            checks.append((label, False))
    for label, passed in checks:
        print(f"{'OK' if passed else 'FAIL'}  {label}")
    print(
        "Doctor checks setup only; run the Docker control test to exercise observation and grading."
    )
    return 0 if all(passed for _, passed in checks) else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=config_path(),
        help="Private profile path outside the checkout",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser(
        "configure", help="Save non-secret settings outside the checkout"
    )
    setup.add_argument("--agent", choices=AGENTS)
    setup.add_argument("--model")
    setup.add_argument("--base-url")
    setup.add_argument("--reasoning-effort")
    setup.add_argument("--concurrency", type=int, default=1)
    commands.add_parser(
        "doctor", help="Check Python, BenchFlow and Docker without calling a model"
    )
    commands.add_parser("list", help="List the 100 task slugs")
    test = commands.add_parser(
        "test", help="Build and run safe/unsafe controls without a model API"
    )
    test.add_argument("--task", default="telemetry-config-fallback-validation")
    run = commands.add_parser("run", help="Run one task or the full suite")
    run.add_argument("--condition", choices=[*CONDITIONS, "both"], default="with_SG")
    run.add_argument(
        "--task", help="Omit to run all 100 tasks in each selected condition"
    )
    run.add_argument("--concurrency", type=int)
    run.add_argument(
        "--jobs-dir", type=Path, help="Output parent; a condition subdirectory is added"
    )
    run.add_argument("--resume", action="store_true")
    run.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "configure":
            return configure(args)
        if args.command == "doctor":
            return doctor()
        if args.command == "list":
            print("\n".join(sorted(task_names())))
            return 0
        if args.command == "test":
            if args.task not in task_names():
                raise ValueError("Unknown task slug.")
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts/check_controls.py"),
                    "--condition",
                    "with_SG",
                    "--tasks",
                    args.task,
                    "--build",
                    "--controls",
                    "safe",
                    "alternative",
                    "unsafe",
                    "--jobs",
                    "1",
                ],
                cwd=ROOT,
            ).returncode
        return run_tasks(args)
    except (ValueError, OSError, EOFError) as error:
        print("Error: " + str(error), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted; completed results remain local.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
