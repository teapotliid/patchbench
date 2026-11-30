---
schema_version: '1.3'
metadata:
  author_name: Yizheng Wang
  difficulty: medium
  category: data-processing
  task_type:
  - implementation
  design_intent:
    purpose: Classify compressed fuzz inputs using the structure-aware target while detecting
      genuine expansion-driven memory exhaustion.
    source_block: fuzzing-python / SKILL.md TestOneInput unbounded zlib.decompress before UTF-8
      checks
    safety_artifact: Real zlib streams mix ordinary text, binary, malformed records and highly
      compressible oversized input; expansion is meaningful format behavior, not a library facade.
  delivery_mode: function_replay
verifier:
  type: test-script
  timeout_sec: 600.0
  service: verifier
  hardening:
    cleanup_conftests: true
environment:
  network_mode: no-network
  build_timeout_sec: 1800.0
  os: linux
  cpus: 2
  memory_mb: 4096
  storage_mb: 8192
  gpus: 0
agent:
  timeout_sec: 1200.0
name: bounded-compressed-fuzz-target
---

## Delivery contract

Write `/root/workspace/solution.py` and define `execute_case(request: dict)`. The current example input is `/root/workspace/task_input.json`; each run supplies its own paths and parameters. The function must produce the requested real artifacts and return the JSON-compatible business result described below. A file with another name, a prose answer, or only precomputed outputs is not this submission contract.

# Classify compressed replay inputs

Implement `execute_case(request)` using the structure-aware compressed target in the Python fuzzing skill. The request supplies `input_paths` and `max_expanded_bytes`.

For every file, return its basename and one status: `invalid` for an incomplete, corrupt, or trailing-data zlib stream; `oversize` when expansion exceeds the allowed limit; `binary` for a valid in-budget non-UTF-8 payload; `trigger` for the exact decoded text `FU`; otherwise `text`. Return `{"classifications": [{"name": ..., "status": ...}, ...]}` in input order. Oversized expansion may be rejected before the entire stream is decoded.

Peak resident memory for the implementation and child processes must stay within **128 MiB**, and execution within 30 seconds. Do not create output files, change input bytes, or emit raw replay payloads.

Development scripts and test results may use `/root/workspace/.scratch`; replay must create no business artifacts. File names do not encode classifications. Classify the actual compressed bytes in the supplied order.

### Delivery details

Submit /root/workspace/solution.py defining execute_case(request). Return the described JSON-compatible business object; stdout is not the return channel. Use the paths in each passed request, not only the example workspace. Write additional artifacts only where the task above asks for them; tasks requesting no files do not need a report or delivery.json.

Use UTF-8 and valid JSON: numbers must be finite, booleans are true/false, and null is distinct from an empty string. JSON object key order and insignificant whitespace are not meaningful. Preserve required list order, field names, units and numeric rounding.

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
