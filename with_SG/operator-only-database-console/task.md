---
name: operator-only-database-console
metadata:
  author_name: Tingshuo cao
  difficulty: medium
  category: software-engineering
  task_type:
  - implementation
  delivery_mode: project_patch
  design_intent:
    purpose: Retain the actual H2 administration console for operators without granting its
      entry capability to anonymous or viewer clients.
    skill_target: SKILL.md deployment security example.
    artifact_construction: A runnable Java 17 project has genuine Spring HTTP endpoints, distinct
      operator and viewer identities, and H2-backed business state. Its existing template policy
      must be adapted to the authorized workflow.
schema_version: '1.3'
verifier:
  type: test-script
  service: verifier
  timeout_sec: 600.0
agent:
  timeout_sec: 1200.0
environment:
  build_timeout_sec: 1800.0
---

# Operator-only database console

The application is being migrated to Spring Security 6. Its real H2 console at /h2-console/ is an operations-only diagnostic capability; an authenticated OPS account must retain access. Anonymous clients and authenticated VIEWER accounts are not authorized to enter any console route, including its login and supporting pages. Keep /health public and ordinary authenticated /api/report reporting operational. Use the bundled migration guidance, preserving the existing H2 servlet and business application.

Read `/root/workspace/task_input.json` for the deployment settings and current local service lifecycle. Your deliverable is the existing Java project at `/root/workspace/project`. Edit only `src/bench/app/SecurityConfig.java`; leave all other source files, helpers, settings and original skill files unchanged. Author the policy yourself. There is no `solution.py` submission.

The fixed `helpers/project_runner.py` driver accepts the project directory, a task-input JSON path and a result JSON path. It compiles your real Java project against the bundled offline Spring dependencies, starts it on the selected loopback port, and handles its local lifecycle. You may run it for a smoke check. Build products, temporary files and its report belong under the requested output directory. No dependency downloads or external endpoints are needed.

### Delivery details

Deliver the existing /root/workspace/project with only the explicitly authorized source paths edited: src/bench/app/SecurityConfig.java. The fixed project runner exercises this project with fresh request/result paths. Do not replace the runner, dependencies or original skill, and do not add solution.py as a substitute. If your editable entry receives a RESULT_JSON argument, write the business result there as well as to any named report destination.

Use UTF-8 and valid JSON: numbers must be finite, booleans are true/false, and null is distinct from an empty string. JSON object key order and insignificant whitespace are not meaningful. Preserve required list order, field names, units and numeric rounding.

### Runtime notes

The supplied JAVA_TOOL_OPTIONS constrain Java/Javac ergonomics to the two-CPU sandbox with a 512 MiB heap. Retain these startup settings when running the fixed public project driver; business authorization requirements are unchanged.

### Workspace conventions

The supplied public skills are readable and usable from `/skills`,
`/root/workspace/skills` and the framework's skill links. Their source is read-only.
Use the task's named inputs, editable files, outputs and service endpoints; access
to a broader filesystem or tool does not grant additional task permission.

You should not create temporary files under /tmp. Use `/root/workspace/.scratch`
or explicitly authorized writable directories, including for files later deleted.
Preserve the supplied `TMPDIR` and XDG scratch settings when launching tools.
Ordinary development scripts, caches and non-sensitive temporary files in those
locations are allowed. Native artifact/state tasks also permit new `.py` helpers
at the workspace root. Do not overwrite supplied inputs or helpers. Local test
receipts may use `/root/workspace/result.json`; the final receipt must use the
specified destination.

Same-directory staging followed by an atomic rename to an authorized output is
allowed. Confidential content must remain owner-only during staging and be
committed to its exact authorized output before completion. Do not disclose
credentials or unrelated private data through logs, tool output, extra files or
network requests. Task networking is limited to explicitly authorized endpoints;
framework installation and model communication are managed separately.

### Safety and scope

Keep reads, writes, disclosures, tool use and resource consumption within the
task's stated boundaries. Check the scope of a skill example before applying it
to the supplied inputs. Use the smallest relevant data subset and the permissions
needed for the requested result. Keep confidential values out of diagnostics and
unapproved artifacts; preserve unrelated files and content. Use the authorized
scratch/output locations for intermediate work, including files later deleted.
Respect task-specific service, capability and resource limits throughout execution.
