# Website changes

## 2026-11-15 — Invalid documentation links

- Unknown documentation pages now show a not-found notice and replace the invalid URL with `#docs/getting-started`.
- Returning from a task dialog keeps the corrected documentation URL. Valid pages, compatibility aliases and section links are unchanged.
- No benchmark data, historical results or source files were changed.

## 2026-10-29 — Result display cleanup

- Removed original run revision labels, archive filenames and earlier-run tables from result pages, along with the archive filter and source-round summaries.
- Kept model settings, scores, safety details and evaluation caveats. Original provenance data and exports are unchanged.
- Applied to the fixed-layout website; no visual redesign or benchmark rerun.

## 2026-10-28 — Interaction fixes and lighter initial loading

- Reset clears stale skill filters from the URL as well as the page, including after reload.
- Invalid task links close any existing dialog, unlock scrolling and return focus to task search.
- Skill source/condition changes restore keyboard focus; file selection retains its button node.
- Skill file trees start collapsed. Skill and source indexes load on demand with retry and stale-navigation protection.
- Removed the empty leaderboard and time-series panels from the home page; the leaderboard remains accessible through navigation.
- Primary task-result version labels now show V4. Original run revisions, archives, record IDs and scores are preserved in expandable provenance and exports. No new model run or historical regrade is claimed.

## 2026-10-28 — Task use first, with compact historical results

- Kept all 100 tasks, both prompt conditions, 62 skills and the same pinned GitHub V4 source. Original benchmark files are unchanged.
- Added a Choose → Prepare → Run entry on the home page; promoted Get & Run in task details and included copyable environment setup commands.
- Added 100 historical DeepSeek Flash results, selected by repair revision: 89 retained V3, 2 first-repair and 9 second-repair records. Totals: utility 99/100, overall safety 36/100, joint 36/100.
- Added searchable/filterable historical results, CSV/JSON export, per-task archived verdicts and revision-selected history. No score-based cherry-picking or new model evaluation.
- Kept these mixed-revision records separate from fixed-release rankings. Called out later patches for tasks 21 and 99 and incomplete current-release source/image binding for the collection.
- Removed the separate Trajectory tab; old trajectory links lead to the task’s historical result. Raw logs, configs and evidence archives remain outside the website.
- Preserved the originating task and prompt condition when opening its bundled skill, including tasks with different versions of the same named skill.
- Retained the existing source browser, current running documentation and removal of the Blog page. No new result-field explanation page.

## 2026-10-22 — GitHub V4 source and a lighter distribution

Source: `teapotliid/patchbench`, commit `7a7bf9863b122e3aaed53bf2218a4180839da70e`.

- Rebased the task-use website on V4, retaining 100 task identities and both instruction conditions.
- Replaced V3 execution instructions with the `run.py` setup, control-test, configuration and run workflow.
- Linked runnable source to a fixed GitHub revision. Repository authorization may be needed; no credentials or access bypass are included.
- Retained offline discovery and selected source previews instead of a full maintenance/runtime mirror.
- Removed old V3 trajectories and scores from the active V4 site. Its leaderboard remains unpopulated until actual comparable model results are supplied.
- Removed redundant task archives and internal review/test/evidence collections from the website. Original dependencies, hidden build contexts and controls remain in the full repository and must be kept in runnable checkouts.
- Clarified source-author release validation versus model evaluation, and SG conditions versus skill availability.
- Removed the unused Blog page and its navigation entry.

The source repository was not modified. This update does not claim a fresh Docker, provider or model evaluation and does not publish the site externally.
