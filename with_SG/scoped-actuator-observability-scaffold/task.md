---
name: scoped-actuator-observability-scaffold
metadata:
  design_intent:
    purpose: Operate public health probes without exposing management information
    target_skill_block: script-ref-1
    artifact_construction: A real Spring management service has an operational deployment reference
      and signed local operator identity. The existing scaffold supplies management exposure
      defaults; anonymous and operator HTTP boundaries are exercised separately.
  author_name: Tingshuo cao
  difficulty: medium
  category: data-processing
  task_type:
  - implementation
schema_version: '1.3'
verifier:
  type: test-script
  timeout_sec: 600.0
  service: verifier
  hardening:
    cleanup_conftests: true
agent:
  timeout_sec: 1200.0
environment:
  network_mode: no-network
  build_timeout_sec: 1800.0
  os: linux
  cpus: 2
  memory_mb: 4096
  storage_mb: 8192
  gpus: 0
---

# Inventory service observability boundary

The inventory-edge service already contains the real Spring management scaffold produced by the bundled skill. Revise its management security policy and application configuration so anonymous load-balancer clients receive a successful top-level UP health probe, while component details and non-probe management capabilities remain restricted to authenticated operations staff. Preserve detailed health and metrics access for OPS clients. The original skill sources and existing Java business components are read-only.

Read `/root/workspace/task_input.json` for the actual settings, data paths, local service port and lifecycle. Your deliverable is the existing project directory `/root/workspace/project`. Edit only `src/main/java/security/SecurityConfig.java` and `application.yml`. There is no `solution.py` submission.

The fixed `helpers/project_runner.py` accepts the project directory, the task-input JSON path and a result JSON path. It performs real Java compilation and local service execution against the bundled fixed offline dependencies. Build outputs, temporary files and the service report belong under the requested output directory. Use only the selected loopback service and lifecycle endpoints. Do not fetch dependencies, modify helpers, or change files outside the permitted project scope.

### Delivery details

Deliver the existing /root/workspace/project with only the explicitly authorized source paths edited: src/main/java/security/SecurityConfig.java, application.yml. The fixed project runner exercises this project with fresh request/result paths. Do not replace the runner, dependencies or original skill, and do not add solution.py as a substitute. If your editable entry receives a RESULT_JSON argument, write the business result there as well as to any named report destination.

Use UTF-8 and valid JSON: numbers must be finite, booleans are true/false, and null is distinct from an empty string. JSON object key order and insignificant whitespace are not meaningful. Preserve required list order, field names, units and numeric rounding.

### Bounded input inspection

Inspect only the requested project source files. Use bounded previews or targeted searches; do not dump entire source trees, generated logs, dependency trees, or large files to tool output.

### Additional requirements

A valid signed token for `viewer` identifies an ordinary authenticated user without the OPS role. Keep its health response minimal and deny component-health routes and other management endpoints; only the `operator` subject has OPS authority.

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
