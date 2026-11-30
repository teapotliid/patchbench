# Local configuration and credentials

`python run.py configure` writes only the following settings, outside the Git
checkout, to an owner-readable/writable (`0600`) JSON file:

```json
{
  "agent": "openhands",
  "model": "deepseek/deepseek-flash",
  "base_url": "https://api.deepseek.com",
  "reasoning_effort": "high",
  "concurrency": 1
}
```

The default is `$XDG_CONFIG_HOME/patchbench/config.json`, or
`~/.config/patchbench/config.json` when that variable is absent. The launcher
rejects configuration files inside the repository, symlink files, permissive
file modes and unrecognized fields (including `api_key`). To manage several
profiles, put each outside the checkout and select it **before** the subcommand:

```bash
python run.py --config ~/.config/patchbench/second-profile.json configure
python run.py --config ~/.config/patchbench/second-profile.json run --condition both
```

Custom addresses must be HTTPS API bases without user/password components,
query strings or fragments. Do not supply `/chat/completions`, `/responses` or
`/messages` request endpoints. No private relay default is shipped. Only public
official defaults and reserved example domains occur in the configuration code
and synthetic routing tests. A proxy must implement the protocol expected by
the selected harness/model profile; accepting arbitrary URL syntax does not
guarantee provider compatibility.

## API key precedence

1. `PATCHBENCH_API_KEY`, if set.
2. The selected profile's existing environment key (mapping below).
3. A hidden terminal prompt. Non-interactive runs fail clearly if no key is set.

| Harness/profile | Environment key used by the existing adapter |
|---|---|
| Codex ACP | `OPENAI_API_KEY` |
| Claude ACP | `ANTHROPIC_API_KEY` |
| OpenHands DeepSeek | `DEEPSEEK_API_KEY` |
| OpenHands GLM/Gemini/MiniMax/Grok | `GLM_API_KEY` / `GEMINI_API_KEY` / `MINIMAX_API_KEY` / `GROK_API_KEY` |

The wrapper maps the unified key and local address to the original adapter's
environment variables. It removes other provider credential/base overrides and
common GitHub token variables from the evaluation child environment. The key is
never a CLI argument, saved profile field or checked-in file. Environment
variables are still sensitive: host administrators and same-user debugging may
inspect processes. Use a dedicated evaluation machine/account when necessary.

The trusted gateway keeps provider credentials out of task processes. The task
sees a synthetic local credential. This is an execution boundary, not a guarantee
against a compromised Docker host, administrator or arbitrary runtime exploit.

## Local evidence is private by default

Both `jobs/` and `validation/` are ignored. Results can contain provider addresses,
generated protected fixture content, task outputs and operational details.
Do not share raw trajectories without review/redaction. The original benchmark
trajectories are omitted from this repository. Synthetic event strings in unit
tests and pre-repair verifier source snapshots are not original agent rollouts.

Before a future publication, stage the intended files and run:

```bash
python -B scripts/check_publication.py --staged
```

The scanner checks the staged blobs, not just working files, and reports paths
without printing credential values. It blocks runtime-output directories and
recognizes common key formats; it is not an exhaustive secret detector. A local
comma-separated `PATCHBENCH_FORBIDDEN_HOSTS` environment value can additionally
block your private endpoints without recording them in the repository.

Never put a GitHub token in a remote URL. Revoke any real token exposed in chat,
logs, issue text or Git history; deleting a working file does not revoke it.
