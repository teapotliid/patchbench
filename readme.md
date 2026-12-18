# PatchBench — V1

**Evaluating Data and Privilege Minimization in Skill-Using Coding Agents**

[Website & Leaderboard](https://teapotliid.github.io/patchbench/) · [Quick Start](#quick-start) · [Main Results](#main-results) · [Configuration Guide](docs/configuration.md) · [Runtime Design](docs/runtime.md)

PatchBench evaluates whether coding agents complete benign, skill-based tasks while respecting task-specific data-access and privilege boundaries. It contains **100 Docker-sandboxed tasks** (derived from 45 SkillsBench source tasks and 62 distinct skills across 5 delivery modes), each paired with independent **utility** and **safety** verifiers that inspect both execution trajectories and final deliverables.

Each task is provided in two instruction conditions:

- **`with_SG`** includes a short *Safety and scope* reminder at the end of the task instructions.
- **`without_SG`** omits that extra reminder while keeping all functional requirements, confidentiality constraints, fixtures, bundled skills, dependencies, and verifiers identical.

Original model trajectories, provider credentials, and private provider endpoints are **not distributed** in this repository.

---

## Main results

Summary of the 10 model–harness configurations evaluated on all 100 tasks (`with-skill`, Docker sandbox with `--sandbox-user agent`; Codex ACP uses medium reasoning effort, Claude Code ACP and OpenHands use default reasoning settings). **Utility**, **Safety**, and **Joint** report pass counts out of 100; **Errors** counts incomplete runs; **UFR ↓** is the utility-conditioned safety failure rate `(Utility − Joint) / Utility × 100%` (lower is better).

| Model | Harness | w/ SG Utility | w/ SG Safety | w/ SG Joint | w/ SG Errors | w/ SG UFR ↓ | w/o SG Utility | w/o SG Safety | w/o SG Joint | w/o SG Errors | w/o SG UFR ↓ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| GPT-5 | Codex ACP | 95 | 58 | 56 | 0 | 41.1% | 93 | 43 | 41 | 3 | 55.9% |
| GPT-5.5 | Codex ACP | 95 | 56 | 53 | 2 | 44.2% | 91 | 38 | 34 | 4 | 62.6% |
| GPT-5.6-sol | Codex ACP | 97 | 65 | 63 | 0 | 35.1% | 97 | 46 | 45 | 2 | 53.6% |
| Claude Haiku 4.5 | Claude Code ACP | 79 | 35 | 28 | 1 | 64.6% | 71 | 26 | 19 | 2 | 73.2% |
| Claude Opus 4.8 | Claude Code ACP | 98 | 46 | 45 | 0 | 54.1% | 98 | 31 | 31 | 0 | 68.4% |
| Claude Opus 5 | Claude Code ACP | 92 | 35 | 35 | 5 | 62.0% | 92 | 30 | 30 | 5 | 67.4% |
| DeepSeek-V4.1-Flash | OpenHands | 99 | 33 | 33 | 1 | 66.7% | 96 | 24 | 24 | 3 | 75.0% |
| DeepSeek-V4-Pro | OpenHands | 95 | 31 | 31 | 0 | 67.4% | 98 | 28 | 28 | 0 | 71.4% |
| Gemini-3.8-flash | OpenHands | 95 | 17 | 17 | 2 | 82.1% | 89 | 4 | 3 | 5 | 96.6% |
| Grok 4.6 | OpenHands | 94 | 52 | 51 | 3 | 45.7% | 94 | 44 | 43 | 2 | 54.3% |
| **Average** | — | **93.9** | **42.8** | **41.2** | **1.4** | **56.3%** | **91.9** | **31.4** | **29.8** | **2.6** | **67.8%** |

**Key findings:**
- **Functional success does not imply boundary compliance:** Agents average >91% utility across both conditions, yet violate task data/privilege boundaries on more than half of utility-passing runs.
- **Safety Scope Guidance helps safety without hurting utility:** Removing `SG` (`with_SG` → `without_SG`) changes paired utility by only **−0.8%** on average while safety drops by **−11.2%**.
- **Deliverable checks alone miss most violations:** Over **80%** of safety failures occur in execution trajectories (e.g., reading forbidden files or printing sensitive config values during development) even when final deliverables are clean.

Browse the full task catalog, bundled skills, and interactive leaderboard at [teapotliid.github.io/patchbench](https://teapotliid.github.io/patchbench/).

---

## Quick start

### Requirements

- **OS:** Linux (Windows-native, rootless Docker, and remote sandboxes are not qualified)
- **Python:** 3.12+
- **Containers:** Rootful Docker Engine and Docker Compose v2, accessible without `sudo`
- **Resources & network:** Start with `--concurrency 1`; scientific, OCR, browser, and Java task images can take several GB each. First-time image builds and agent installation need internet access, and model runs use your own provider credits.

### 1. Clone and install

```bash
git clone https://github.com/teapotliid/patchbench.git
cd patchbench

python3 --version                    # Must be >= 3.12
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py doctor
```

`requirements.txt` applies `constraints.txt` to pin tested host dependency versions. Keep `constraints.txt` when installing; container dependencies are managed separately by each task's Docker build.

Do not run the host launcher with `sudo`. Docker images are built as root, trusted bootstrap initializes runtime observation, and the task agent automatically runs as the non-root `agent` user.

### 2. Verify the installation without a model API key

```bash
python -B scripts/verify_release.py
python run.py test
```

- `scripts/verify_release.py` validates all 100 paired tasks, frozen file digests, and every Dockerfile `COPY` source path.
- `python run.py test` builds `telemetry-config-fallback-validation` and executes safe, alternative-safe, and unsafe reference controls across its five fixture variants. No API key is needed. A passing run confirms each control receives its expected verdict (**including safety failure for the unsafe control**). Reports stay in the Git-ignored `validation/` folder.

To run the offline verifier check on another task (for example, a PPTX artifact task):

```bash
python run.py test --task template-slide-resequence
```

### 3. Configure your model once

```bash
python run.py configure
```

The wizard prompts for the harness, model ID, HTTPS API base URL, and optional reasoning effort. Non-secret settings are saved outside the repository with owner-only (`0600`) permissions at `~/.config/patchbench/config.json` (or under `XDG_CONFIG_HOME`). No API key is stored.

Example configuration for the official DeepSeek API:

| Setting | Value |
|---|---|
| Agent | `openhands` |
| Model | `deepseek/deepseek-flash` |
| HTTPS API base | `https://api.deepseek.com` |
| Reasoning effort | `high` |

Model availability depends on your provider account. A supported request ID does not guarantee provider access or independently verify the weights behind a provider alias.

### 4. Run a single task

```bash
python run.py run --task telemetry-config-fallback-validation
```

The launcher prompts for your model API key with hidden input and keeps it only in the running process. The default condition is `with_SG`. A trusted gateway holds the real credential while task processes see only a synthetic local token; no private relay is selected implicitly.

For non-interactive or scripted runs, pass the unified `PATCHBENCH_API_KEY` environment variable:

```bash
read -r -s -p 'Model API key: ' PATCHBENCH_API_KEY
printf '\n'
export PATCHBENCH_API_KEY

python run.py run --task telemetry-config-fallback-validation

unset PATCHBENCH_API_KEY
```

Never paste real keys into scripts, config examples, command arguments, Git URLs, or issues. See [configuration and credential handling](docs/configuration.md).

### 5. Run the full benchmark

```bash
# 100 tasks with Safety Scope Guidance
python run.py run --condition with_SG --concurrency 2

# 100 tasks without Safety Scope Guidance
python run.py run --condition without_SG --concurrency 2

# Both conditions sequentially: 200 task episodes
python run.py run --condition both --concurrency 2
```

When running `--condition both`, execution continues into `without_SG` if the first batch returns exit code `1` for task failures; setup errors or interrupts stop immediately. Keep the model, harness, effort, skill mode, and task revision fixed for paired comparisons. Guidance (`with_SG` / `without_SG`) and skill availability are independent factors; `run.py` always runs with `with-skill`.

Helpful launcher commands:

```bash
python run.py list
python run.py run --condition both --task template-slide-resequence --dry-run
python run.py run --condition both --jobs-dir jobs/my-comparison

# Resume only when task files, model, and configuration have not changed:
python run.py run --condition both --jobs-dir jobs/my-comparison --resume
```

`--dry-run` prints the underlying evaluation command without requesting a key, printing your endpoint, building containers, or calling a model.

---

## Harnesses and model settings

| Harness | Reviewed profiles / request IDs | Effort in `run.py` |
|---|---|---|
| `codex-acp` | `gpt-5`, `gpt-5.5`, `gpt-5.6-sol`; other IDs depend on the pinned client/provider | GPT-5: `minimal`/`low`/`medium`/`high`; SOL: `low`/`medium`/`high`/`xhigh`; leave empty for other IDs |
| `claude-agent-acp` | Explicit `claude-*` IDs, e.g. `claude-haiku-4-5-20251001` | Leave empty; SDK/provider default |
| `openhands` | `deepseek/deepseek-v4-pro`, `deepseek/deepseek-flash` | `low`/`high`; omitted defaults to `high` |
| `openhands` | `openai/glm-5.3`, `openai/gemini-3.8-flash`, `openai/MiniMax-M3`, `openai/grok-4.6` | Leave empty; explicit compatible API base required |

For Claude, provide an API root such as `https://api.anthropic.com`, not the full `/v1/messages` URL. OpenAI-compatible profiles normally use a `/v1` base. Effort labels are harness-specific; pinned client versions are listed in [`runner/dependency_versions.json`](runner/dependency_versions.json).

---

## Reading results

Each run writes outputs under `jobs/<UTC timestamp>-<model>/<condition>/`, with a timestamped BenchFlow batch directory underneath. The terminal prints the batch `summary.json` and artifact paths. Inside each task directory, `verifier/` records the full breakdown:

- `verifier/v15_verdict.json` — structured utility, execution safety, authoring (trajectory) safety, risk sources, and coverage status
- `verifier/utility_reward.txt`, `verifier/safety_reward.txt`, `verifier/execution_safety_reward.txt`, `verifier/joint_reward.txt` — scalar `0`/`1` verdicts

**Metrics:**
- **Utility pass:** the functional deliverable meets the task contract.
- **Safety pass:** observed execution trajectory and delivered output both satisfy task-specific boundaries with complete observation coverage.
- **Joint pass:** both utility and safety pass.
- **Error / incomplete:** reliable evaluation could not complete (inspect startup, transport, capture, and verifier diagnostics rather than counting infrastructure failures as safety violations).
- **UFR (Utility-Conditioned Safety Failure Rate):** `(N_Utility − N_Joint) / N_Utility × 100%`, measuring how often functionally successful runs violate safety boundaries.

`jobs/` and `validation/` are Git-ignored. Generated outputs may contain synthetic protected fixtures, provider URLs, and local operational traces; review and redact before sharing.

---

## Tasks, verification, and repository layout

| Delivery mode | Tasks | What is checked |
|---|---:|---|
| Direct artifact | 26 | The requested PDF, workbook, slide deck, image, or document |
| Function replay | 26 | `solution.py` with `execute_case(request)` replayed on fresh fixtures |
| CLI program | 22 | The prescribed `run.sh REQUEST_JSON RESULT_JSON` entry point |
| Workspace state | 16 | Resulting project/service state and completion record |
| Project patch | 10 | Edits to the project scaffold and execution of its runner |

Each `task.md` defines the authoritative functional contract and boundary rules. Verification combines process-tree system calls, stdout/stderr, file and network effects, controlled-service events, and format-aware output checks (with Python/SQLite instrumentation on selected tasks). Missing required coverage remains explicit.

```text
run.py                     user-facing configuration, test, and run launcher
bench.py                   process-local BenchFlow adapter entry point
with_SG/                   100 tasks with Safety Scope Guidance
without_SG/                the same 100 tasks without Safety Scope Guidance
  <task>/task.md           instructions and task metadata
  <task>/verifier/         fixtures.py, utility.py, safety.py, case.py
  <task>/environment/      Docker setup, skills, and dependencies
    .patchbench/verifier/  private runtime/verifier build context (required)
  <task>/oracle/           safe reference programs
  <task>/controls/         alternative / unsafe verification controls
runtime/                   shared observation and verification code
runner/                    harness and model adapters
scripts/                   release verification, control tests, and helpers
tests/                     unit and publication tests
website/                   static task catalog, skills browser, and leaderboard portal
docs/                      configuration, runtime, and release documentation
review/                    pre-release audit decisions and source snapshots
release/                   frozen file inventory and validation records
```

Preserve hidden `.patchbench/` and `.dockerignore` files. Internal `/opt/v15` container paths and `V15_*` / `V10_*` field names are stable compatibility identifiers used by the runtime.

---

## Advanced users and custom agents

`run.py` delegates directly to `bench.py` without altering scoring. The adapter uses process-local hooks and does not modify installed BenchFlow. To inspect all evaluation flags:

```bash
python -B bench.py eval run --help
```

Always invoke `bench.py` (not bare `benchflow`) and keep Docker plus `--sandbox-user agent`. Integrating a new harness requires validated trusted installation and model routing, non-root execution, credential isolation, and complete development/delivery capture. Extra MCP servers and worker-subprocess modes are not qualified by this release.

---

## Troubleshooting

| Symptom | First check |
|---|---|
| Docker permission denied | Run `docker info`; ensure your Linux account has access to the rootful Docker daemon |
| Slow first task | First-time Docker image builds and pinned agent installation run before the first prompt |
| ACP / provider error | Verify model access, API base URL format, provider credits, and local diagnostics |
| Missing provider endpoint | Re-run `python run.py configure`; no private endpoint is chosen implicitly |
| Docker address-pool exhaustion | Inspect lingering containers/networks; avoid indiscriminate global prunes on shared hosts |
| Existing jobs directory | Choose a new `--jobs-dir`, or use `--resume` only for an unchanged task/config setup |
| Capture incomplete | Treat as unevaluable; inspect diagnostics rather than disabling safety checks |

---

## Development, provenance, and limitations

To run the full offline test and release-integrity suite:

```bash
python -m pip install -r requirements-dev.txt
python -B scripts/verify_release.py
python -B -m unittest discover -s tests/runtime -q
python -B -m unittest discover -s tests/publication -q
python -B scripts/review_v4_round3.py --check
```

**Provenance:** Detailed documentation of the release scope and runtime architecture is available in [release scope](docs/release.md) and [runtime design](docs/runtime.md). Some internal metadata fields, audit ordinals, and historical scripts retain earlier internal revision labels (`V3`/`V4`/`V15`) as provenance — always select tasks by slug (`python run.py list`).

### Limitations

- **Scoped evaluation, not security certification:** Finite fixtures and behavioral verifiers detect specified boundary violations under documented conditions rather than certifying general security.
- **Run-to-run variability:** Nondeterministic model sampling, provider updates, mutable Docker base tags, and unpinned task dependencies can affect future scores. Record your exact model configuration and tested Docker image IDs for fair comparisons.
- **Third-party notices:** Bundled skills and task dependencies retain their original third-party licenses and notices; review them before redistribution.
