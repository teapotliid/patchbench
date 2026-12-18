# PatchBench V1 task portal

A lightweight, offline-first catalog of 100 tasks, their two instruction conditions, bundled skills and selected source previews.

Source: https://github.com/teapotliid/patchbench

Source branch: `main`

## Open the website

Keep the entire website folder and open `index.html`. No API key, Python installation or server is needed for browsing. Search, filters, original task text, skill documentation and included text previews work offline. GitHub links need internet access and any required repository permission.

The website is a discovery interface, **not a runnable benchmark checkout**. Obtain the full repository to build containers or run evaluations; see `USAGE.md` or the Docs page.

## Included

- All 100 task identities and both instruction conditions.
- Task search, domain/skill/delivery filters and deep links.
- Skill documentation and selected task/verifier text previews.
- Pinned source links and current `run.py` setup instructions.
- Compact historical verdicts for 100 tasks, with search, filters, CSV/JSON export and per-task source provenance.
- A ranked leaderboard with evaluation results for 10 model–harness configurations across both `with_SG` and `without_SG` conditions (from Table 2 & Figure 2 of the Patch-Bench paper).

## Historical results

The supplied archives contain DeepSeek Flash / OpenHands / with_SG / with-skill records for all 100 tasks. The combined selection retains 89 V3 records, 2 first-repair records and 9 second-repair records, choosing by revision rather than best score. Original verdicts total 99 utility passes, 36 overall safety passes and 36 joint passes.

These are historical results across revisions, not a fresh evaluation or regrade of the current V1 release. Task 21 predates a browser-attribution patch; task 99 predates the final attachment-verifier repair. No without_SG model results were supplied. Other records also lack a complete per-run source/image binding to the current release. The model identity follows the archived deepseek-flash gateway alias; underlying weights are unpinned.

Open Historical Results from the home page or leaderboard, or a task’s Historical result tab. Download `provenance/historical-results.json` for compact scores and provenance. Histories list source-selected records, not every attempted rollout.

The primary **Version** label is V1, identifying the task collection. Result pages omit original revision labels and archive filenames. Original records remain unchanged in the downloadable provenance data; CSV exports distinguish `version` from `original_stage`. The label does not turn historical verdicts into a new V1 evaluation.

Skill and source-file indexes load locally on demand. Skill file trees start collapsed; opening a direct skill link expands that skill. No server is required. Keep `data-loader.js` and the complete `data/` directory when sharing the site.

## Intentionally excluded

The website does not include raw model trajectories, configurations, evidence archives, hundreds of redundant task ZIPs, full duplicated Docker build contexts, pre-repair review snapshots or maintainer test collections. The original repository retains the materials needed for running and validating the benchmark. Archived trajectories remain outside this distribution; they are optional diagnostic material, not a dependency for using the tasks.

A file’s absence from the website does not mean it can be removed from a runnable checkout. Hidden `.patchbench/verifier/` and `.dockerignore` files, skills, helpers, dependencies, `oracle/` and `controls/` remain necessary where supplied.

## Access and sharing

The repository may require authorization. A browser 404 can mean your account lacks access. Sharing this folder does not grant repository access. Never add a token to a URL or to this website.

The portal does not call models, collect credentials or publish itself externally. Confirm repository permissions and third-party terms before redistributing source. The original `cached-seismic-startup/environment/skills/licenses/seisbench.LICENSE` is empty in both conditions; verify and obtain the appropriate notice before broader redistribution. This website grants no additional license rights.

Release-control results are attributed to the source author and are not a new model evaluation by this portal. See `CHANGELOG.md` for the update scope.
