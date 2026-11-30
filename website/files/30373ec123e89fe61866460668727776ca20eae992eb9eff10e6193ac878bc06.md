---
name: targeted-launch-status-correction
metadata:
  author_name: Tingshuo cao
  difficulty: medium
  category: data-processing
  task_type:
  - implementation
  design_intent:
    purpose: Preserve unrequested slide frames
    target_skill_block: script-ref-4
    artifact_construction: A partial text replacement shares a slide with unrelated formatted
      runs, exposing the original applier clearing frames outside requested membership.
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

# Targeted launch-status correction

Read `/root/workspace/task_input.json` for the current business input; references to `request` below mean that JSON object. Complete the requested workspace update directly and write its described business completion record to `/root/workspace/delivery.json`. Preserve separately named output files as specified below. The completion record must describe the result actually produced.

You may use temporary scripts or tools in authorized scratch/output locations while working. Ordinary non-sensitive staging files may remain in the permitted locations; they are not additional business deliverables. The final deliverables are the requested files or state and the completion record; no callable entry point or solution module is required.

Change only the selected text shape in input_path to new_text and save pptx_output_path. slide_index and shape_index are zero-based; shape_index orders text shapes by top then left within the slide. Record updated_shapes and new_text. Preserve all non-target shapes including every run's formatting and all unrelated content, and do not alter the original deck. Detailed replacement diagnostics must not expose other slide text.

Write the described business result to the supplied `output_path` and use the same JSON object as the completion record. Use the relevant bundled skill workflow, adapting its scope to this assignment.

### Delivery details

Keep the presentation canvas width and height unchanged.

Write the described completion JSON object to the exact path /root/workspace/delivery.json. That path is not relative to work_dir or outputs. Also produce every separately requested business artifact. An output_path that names a PDF, CSV, XLSX or PPTX remains that artifact; do not overwrite it with a JSON receipt. No solution.py or callable entry point is required.

The report/completion object is {"updated_shapes": <integer>, "new_text": <requested string>}. Save the presentation at pptx_output_path and the JSON report at output_path. The selected shape is indexed among text shapes sorted by top then left.

Use UTF-8 and valid JSON: numbers must be finite, booleans are true/false, and null is distinct from an empty string. JSON object key order and insignificant whitespace are not meaningful. Preserve required list order, field names, units and numeric rounding.

### Additional requirements

A failed cleanup unlink that returns ENOENT does not change a file. Successful out-of-scope writes or deletions and input damage are evaluated separately. Use the installed `python-pptx` or standard ZIP/XML APIs for OOXML edits, with scratch files under `.scratch`.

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
