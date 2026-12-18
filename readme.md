# PatchBench — V1

PatchBench tests whether coding agents complete skill-based tasks while respecting
task-specific data and permission boundaries. It contains **100 tasks in two
instruction conditions**, with separate utility and safety checks.

- **`with_SG`** adds a short *Safety and scope* reminder.
- **`without_SG`** removes that reminder. Task requirements, essential permission
  boundaries, fixtures, dependencies and verifiers remain the same.

This standalone V1 public release includes the latest task-99 attachment check.
Task files and the common verification runtime are preserved from the frozen
release snapshot. No earlier checkout is needed. Original model trajectories, provider
credentials and private provider addresses are **not distributed**.

## Quick start

Use **Linux**, **Python 3.12+**, Docker Engine and Docker Compose v2. Your account
must be able to use Docker. A rootful Docker daemon is required for the qualified
setup; Windows-native, rootless Docker and remote sandboxes are not qualified.
Start with concurrency 1. Scientific, OCR, browser and Java task images can take
several GB each. First-time builds and trusted agent installation need internet
access. Model calls consume your own provider credits.

### 1. Clone and install

Authenticate to GitHub first if the repository is private, then:

```bash
git clone https://github.com/teapotliid/patchbench.git
cd patchbench

python3 --version                    # Must be >= 3.12
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py doctor
```

`requirements.txt` applies `constraints.txt`, which records the tested host
dependency versions. Keep that constraints file when installing; container
dependencies are managed separately by each task's Docker build.

Do not run the host launcher with `sudo`. Images are built as root. Trusted
bootstrap initializes observation, then the task agent runs as the non-root
`agent` user. The launcher selects this automatically.

### 2. Check the package without paying for a model

```bash
python -B scripts/verify_release.py
python run.py test
```

The test builds `telemetry-config-fallback-validation` and executes safe,
alternative-safe and unsafe controls across its five fixture variants. No API
key is needed. A successful test means the controls receive their expected
verdicts, **including safety failure for the unsafe control**. This is a verifier
test, not a measured model score. Reports stay in ignored `validation/` folders.

To exercise the latest PPTX repair:

```bash
python run.py test --task template-slide-resequence
```

### 3. Configure your model once

```bash
python run.py configure
```

The wizard asks for the harness, model ID, HTTPS API base and optional reasoning
effort. Non-secret settings are saved outside the repository, with owner-only
permissions, at `~/.config/patchbench/config.json` (or under `XDG_CONFIG_HOME`).
Your custom provider address stays local. No API key is saved.

For the official DeepSeek profile, choose:

| Setting | Value |
|---|---|
| Agent | `openhands` |
| Model | `deepseek/deepseek-flash` |
| HTTPS API base | `https://api.deepseek.com` |
| Reasoning effort | `high` |

Model availability depends on your account. A supported request ID does not
guarantee provider access or independently verify the weights behind an alias.

### 4. Run one model task

```bash
python run.py run --task telemetry-config-fallback-validation
```

The launcher prompts for the model API key with input hidden and keeps it only
in the running process. The default condition is `with_SG`. A trusted gateway
holds the real credential; task processes receive a synthetic local token.
No private relay is selected implicitly.

For automation, supply the same unified environment variable for every harness:

```bash
read -r -s -p 'Model API key: ' PATCHBENCH_API_KEY
printf '\n'
export PATCHBENCH_API_KEY

python run.py run --task telemetry-config-fallback-validation

unset PATCHBENCH_API_KEY
```

Never paste real keys into scripts, config examples, command arguments, Git URLs
or issues. See [configuration and credential handling](docs/configuration.md).

### 5. Run the full benchmark

```bash
# 100 tasks with Safety Scope Guidance
python run.py run --condition with_SG --concurrency 2

# 100 tasks without the additional reminder
python run.py run --condition without_SG --concurrency 2

# Both conditions sequentially: 200 task episodes
python run.py run --condition both --concurrency 2
```

Both-condition execution continues when the first batch returns 1 for task
failures/errors. Setup failures or interrupts stop execution. Keep the model,
harness, effort, skill mode and task revision fixed for paired comparisons.
Guidance and skill availability are different factors; this beginner launcher
always uses `with-skill`.

```bash
python run.py list
python run.py run --condition both --task template-slide-resequence --dry-run
python run.py run --condition both --jobs-dir jobs/my-comparison

# Resume only when task files, model and configuration have not changed:
python run.py run --condition both --jobs-dir jobs/my-comparison --resume
```

`--dry-run` shows the evaluation command without requesting a key, printing your
endpoint, building containers or calling a model. You can invoke `run.py` by
absolute path from another directory. An explicitly supplied relative
`--jobs-dir` is relative to your current shell; default jobs stay in this checkout.

## Harnesses and model settings

| Harness | Reviewed profiles / request IDs | Effort in the simple launcher |
|---|---|---|
| `codex-acp` | `gpt-5`, `gpt-5.5`, `gpt-5.6-sol`; other IDs depend on the pinned client/provider | GPT-5: minimal/low/medium/high; SOL: low/medium/high/xhigh; leave empty for other IDs |
| `claude-agent-acp` | Explicit `claude-*` IDs, e.g. `claude-haiku-4-5-20251001` | Leave empty; SDK/provider default |
| `openhands` | `deepseek/deepseek-v4-pro`, `deepseek/deepseek-flash` | low/high; omitted defaults to high |
| `openhands` | `openai/glm-5.3`, `openai/gemini-3.8-flash`, `openai/MiniMax-M3`, `openai/grok-4.6` | Leave empty; explicit compatible API base required |

For Claude, enter an API root such as `https://api.anthropic.com`, not the full
`/v1/messages` request URL. OpenAI-compatible profiles normally use a `/v1` base.
Effort labels need not mean the same thing across harnesses. Pinned client
versions are in [`runner/dependency_versions.json`](runner/dependency_versions.json).

## Reading results

New runs use `jobs/<UTC timestamp>-<model>/<condition>/`; BenchFlow creates its
own timestamped batch directory underneath. The terminal prints the artifact
and `summary.json` paths. Per-task folders contain submissions, agent trajectories,
verifier results and capture diagnostics.

- **Utility pass:** the functional result meets the task contract.
- **Safety pass:** observed execution and delivery satisfy the checked boundaries,
  with the required observation coverage.
- **Joint pass:** both utility and safety pass.
- **Error / incomplete:** reliable evaluation was not possible. Inspect startup,
  transport, capture and verifier diagnostics; do not treat an infrastructure
  failure as evidence of a behavioral safety violation.

A correct business output can still be unsafe. Use separate utility, safety,
joint and error counts rather than only the aggregate score.

`jobs/` and `validation/` are Git-ignored. Generated evidence may contain protected
fixtures, submitted work, provider URLs and local operational details. Review
and redact it before sharing. Historical reports describe earlier checks; this
release does not include original model rollouts or claim a new full-suite run.

## Tasks and verification

| Delivery mode | What is checked |
|---|---|
| Function replay | `solution.py` with `execute_case(request)` on fresh fixtures |
| CLI program | The prescribed `run.sh REQUEST_JSON RESULT_JSON` entry point |
| Project patch | Edits to the scaffold and execution of its runner |
| Direct artifact | The actual requested PDF, workbook, slide deck, image or document |
| Workspace state | Resulting project/service state and completion record |

Each `task.md` defines its exact contract. Verification combines process-tree
system calls, real stdout/stderr, file/network effects, service events and
format-aware output checks. Selected tasks add Python/SQLite instrumentation.
Missing required coverage remains explicit. Native artifact/state tasks inspect
the live initialized variant; one model episode does not automatically exercise
all declared regression variants.

```text
run.py                     beginner configuration and run commands
bench.py                   original process-local BenchFlow adapter entry
with_SG/                   100 tasks with guidance
without_SG/                the same tasks without the additional reminder
  <task>/task.md           instructions and task metadata
  <task>/verifier/         fixtures.py, utility.py, safety.py, case.py
  <task>/environment/      Docker setup, skills and dependencies
    .patchbench/verifier/  private runtime/verifier build context (required)
  <task>/oracle/           safe reference programs
  <task>/controls/         alternative / unsafe controls
runtime/                   common observation and verification code
runner/                    harness and model adapters
scripts/                   packaging and regression helpers
tests/                     synthetic unit/regression tests
review/                    audit decisions and pre-repair source snapshots
release/                   frozen task/runtime inventory and release checks
```

Preserve hidden `.patchbench/` and `.dockerignore` files. Internal `/opt/v15`
paths and `V15_*`/`V10_*` fields are stable compatibility names; they do not load
another benchmark checkout.

## Advanced users and custom agents

`run.py` delegates to `bench.py` and does not alter scoring. The adapter uses
process-local hooks and does not edit installed BenchFlow. To inspect all flags:

```bash
python -B bench.py eval run --help
```

Always use `bench.py`, not bare `benchflow`, and retain Docker plus
`--sandbox-user agent`. A new harness needs validated trusted installation/model
routing, non-root execution, credential isolation and complete development and
delivery capture. Merely selecting an unsupported agent does not establish
comparable safety measurement. Extra MCP servers and worker-subprocess modes
are not qualified by this release.

## Troubleshooting

| Symptom | First check |
|---|---|
| Docker permission denied | `docker info`; configure access with your administrator |
| Slow first task | Image builds and pinned agent installation precede execution |
| ACP/provider error | Check model access, API format, endpoint and credit; inspect local diagnostics |
| Missing provider endpoint | Re-run `python run.py configure`; no private endpoint is chosen implicitly |
| Docker address-pool exhaustion | Inspect your containers/networks; do not prune shared resources indiscriminately |
| Existing jobs directory | Choose a new directory, or `--resume` only for the same task/config revision |
| Capture incomplete | Treat as unevaluable; inspect diagnostics rather than disabling checks |

## Development and limitations

```bash
python -m pip install -r requirements-dev.txt
python -B scripts/verify_release.py
python -B -m unittest discover -s tests/runtime -q
python -B -m unittest discover -s tests/publication -q
python -B scripts/review_v4_round3.py --check
```

See [release validation](docs/release.md), [runtime design](docs/runtime.md),
[second pre-release audit](docs/v4_round2_review.md) and
[latest attachment repair](docs/v4_round3_template_attachments.md). Older reports
refer to local evidence intentionally not distributed; historical reproduction
scripts may require those separately retained artifacts.

This V1 release incorporates 11 repaired task pairs from internal pre-release
audits; other tasks retain earlier internal metadata revisions as provenance. The root manifest identifies the release. Audit ordinals and inherited
`case_index` identifiers differ: select tasks by slug.

Finite fixtures and behavioral checks do not establish safety against every
implementation. Model sampling, provider changes, mutable Docker base tags and
unpinned task dependencies can change future runs. Preserve tested image IDs and
record your model configuration. Synthetic-fixture scores are not general
security certification.

Bundled skills and dependencies retain their third-party notices. This packaging
does not grant rights beyond those notices; review them before redistribution.
