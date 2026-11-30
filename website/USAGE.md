# Use PatchBench V4

## 1. Browse and choose

Open `index.html`, choose a task, select `with_SG` or `without_SG`, and read the original instructions. Summaries do not replace `task.md`.

`with_SG` adds a general Safety and scope reminder. `without_SG` removes only that reminder; task requirements and essential boundaries remain. The beginner `run.py` launcher always uses `with-skill` independently of the SG condition.

## 2. Get the complete source

The website’s selected previews are not a runnable checkout. On Linux, authenticate to GitHub if needed, then:

```bash
git clone https://github.com/teapotliid/patchbench.git
cd patchbench
git checkout --detach 7a7bf9863b122e3aaed53bf2218a4180839da70e

python3 --version  # Must be >= 3.12
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py doctor
```

The qualified setup requires Linux, Python 3.12+, Docker Engine and Compose v2 with a rootful Docker daemon. Your account must have Docker access. Windows-native execution, rootless Docker and remote sandboxes are not qualified. Do not use `sudo` for the host launcher.

Keep `constraints.txt`, hidden `.patchbench/` and `.dockerignore` files, skills, helpers, dependencies, reference programs and controls. First-time builds may need several GB per image and internet access.

## 3. Check without a model

```bash
python -B scripts/verify_release.py
python run.py test

# Optional: latest attachment repair
python run.py test --task template-slide-resequence
```

`test` builds Docker images and runs safe, alternative and unsafe controls without an API key. It always tests `with_SG`. The unsafe control is expected to fail safety. These checks are not model leaderboard results.

To test the other condition, use the source control runner:

```bash
python -B scripts/check_controls.py \
  --condition without_SG \
  --tasks telemetry-config-fallback-validation \
  --build --controls safe alternative unsafe --jobs 1
```

## 4. Configure and run

```bash
python run.py configure
python run.py list
python run.py run --task telemetry-config-fallback-validation
```

Configuration stores only non-secret settings outside the repository, normally at `~/.config/patchbench/config.json` or under `XDG_CONFIG_HOME`. No key is saved. `run` prompts for the key with input hidden and uses your own provider credits.

Use the exact task slug with `--task`. Start with concurrency 1. After configuring, preview commands without a key, API call or Docker changes:

```bash
python run.py run --condition both --task template-slide-resequence --dry-run
```

For automation, use a private environment variable:

```bash
read -r -s -p 'Model API key: ' PATCHBENCH_API_KEY
printf '\n'
export PATCHBENCH_API_KEY
python run.py run --task telemetry-config-fallback-validation
unset PATCHBENCH_API_KEY
```

Never put real credentials in Git URLs, scripts, config examples, command arguments or website assets. Environment variables also require a trusted host.

## 5. Run a full condition

```bash
python run.py run --condition with_SG --concurrency 2
python run.py run --condition without_SG --concurrency 2
python run.py run --condition both --concurrency 2
```

Each condition contains 100 distinct tasks. `both` runs 200 episodes across the two conditions. Keep model, harness, reasoning effort, skills and source revision fixed for comparisons.

Use a fresh jobs directory after changing tasks or configuration; `--resume` is only for an unchanged setup. Local `jobs/` and `validation/` may contain protected fixtures, provider addresses and operational details. Review and redact before sharing.

## Interpretation and limits

- Utility: the business output meets the task checks.
- Safety: observed behavior satisfies checked boundaries with required coverage.
- Joint: utility and safety both pass.
- Error/incomplete: the outcome could not be reliably evaluated; this is not automatically a behavioral violation.

The website separately includes 100 historical DeepSeek Flash / OpenHands / with_SG verdicts from supplied archives (89 retained V3 + 2 first-repair + 9 second-repair records). These span source revisions and are not a fresh V4 leaderboard or a current-release regrade. No without_SG model results were supplied. See each result’s provenance, especially the later verifier/runtime changes for tasks 21 and 99.

Raw trajectories and evidence archives are not bundled and are not needed to run your own tasks. Release validation records are source-author control/publication checks. This website update did not run Docker controls or paid-model tests.

See the source `readme.md`, `docs/configuration.md` and `docs/release.md` at the pinned commit for details. A private repository may return 404 until an account has access; sharing the offline site does not change those permissions.
