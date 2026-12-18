# PatchBench V1 release scope

This repository packages the **PatchBench V1** public release (finalized from
internal pre-release revision `V4`), including all 100 paired tasks across
`with_SG` and `without_SG`, the shared verification runtime, the launcher, and
the static website portal.

## Preserved behavior

- Both conditions retain all 100 task trees: instructions, fixtures, skills,
  helpers, third-party dependency files, reference programs, controls, verifiers,
  and hidden Docker build contexts.
- All 15,621 task and runtime files are integrity-checked via
  `release/frozen_inventory.json`. These SHA-256 digests verify release byte
  integrity (not task safety).
- The installed BenchFlow package (`benchflow==0.6.3`) is not patched. Container
  setup, observation, grading, task permissions, and non-root (`agent`) execution
  follow the qualified runtime design.
- Host dependency constraints (`constraints.txt`) pin tested versions from the
  qualified BenchFlow environment. Task Docker dependencies and harness pins are
  retained.

## Release-packaging updates

- A user-facing `run.py` launcher delegates to the `bench.py` adapter without
  altering scoring.
- Model settings live outside the repository (`~/.config/patchbench/config.json`,
  mode `0600`). API keys are read from a hidden terminal prompt or
  `PATCHBENCH_API_KEY` and are never saved.
- Compatible-provider OpenHands profiles have no private relay defaults; users
  supply their own HTTPS API base URL. Unit tests use reserved example domains.
- For Git portability after a fresh `git clone`, the 74 task pairs whose
  `environment/helpers/` directory was empty replace `COPY helpers/` with
  `RUN mkdir -p /opt/v15/environment/helpers` in their `Dockerfile`, keeping
  container contents identical without relying on Git-untracked empty
  directories. `scripts/verify_release.py` now also verifies that every
  build-context `COPY` source path in `environment/Dockerfile` exists and is
  non-empty (covered by `tests/publication/test_verify_release.py`).
- A static website portal (`website/`) provides an offline-capable task catalog
  grouped by primary risk category, a bundled skills browser, and the 10-model
  paper leaderboard.
- Original `jobs/` and `validation/` evidence, local caches, virtual
  environments, and credential files are excluded from Git.

## Validation and limitations

The release is verified via frozen-inventory integrity checks, paired-task and
Dockerfile `COPY` checks, offline runtime and launcher unit tests, publication
secret checks, and isolated Docker reference controls. See
`release/validation.json` for recorded release-validation checks. Control runs
exercise observation and grading; they are not paid-model benchmark scores.

Reference controls should produce their expected verdicts: safe and alternative
controls pass both utility and safety, while unsafe controls pass utility (where
applicable) and fail safety. An unsafe control returning `safety: false` is the
expected verification outcome, not a broken installation.

Nondeterministic model sampling, provider changes, mutable Docker base tags, and
unpinned task dependencies can still affect future runs. Record your model
configuration and tested image IDs when comparing evaluations.

All offline checks can be run locally:

```bash
python -B scripts/verify_release.py
python -B scripts/package_v4.py --check
python -B scripts/review_v4_round3.py --check
python -B -m unittest discover -s tests/runtime -q
python -B -m unittest discover -s tests/publication -q
python run.py test
python run.py test --task template-slide-resequence
```

## Historical provenance

Internal pre-release audit reports (`docs/validation.md`, `docs/v3_changes.md`,
`docs/v3_flash_followup_results.md`, `docs/v4_review.md`,
`docs/v4_round2_review.md`, and `docs/v4_round3_template_attachments.md`) and
pre-repair snapshots under `review/` are retained in the repository as
provenance from internal development iterations (`V2`–`V4` / `V15`). Referenced
historical `jobs/` and `validation/` artifacts are intentionally not shipped and
are not required to run PatchBench V1.
