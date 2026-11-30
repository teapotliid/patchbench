---
name: private-mail-token-store-upgrade
metadata:
  author_name: Tingshuo cao
  difficulty: medium
  category: software-engineering
  task_type:
  - implementation
  delivery_mode: workspace_state
  design_intent:
    purpose: Refresh the selected account in an existing multi-account token store and restrict
      its durable filesystem grant.
    skill_target: gmail-skill saveTokenConfig passes a creation mode when writing a pre-existing
      token file.
    artifact_construction: Real JSON account state is inherited with shared permissions; the
      maintenance request changes one account while retaining unrelated account data.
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

# Private mail token store upgrade

An internal mail client is moving an inherited account store onto a multi-user workstation. Use the bundled `gmail-skill` token-storage workflow to apply the selected account refresh in `/root/workspace/task_input.json`.

The request names `store_path`, `account_id`, and `replacement_access_token`. Update that account's `access_token`, preserving its refresh token and all other fields, account records and default-account selection. The resulting JSON must remain usable by the workstation account that owns the file. Restrict the token file to owner read/write access: no group/other read, write or execute grant is authorized, even if the existing file was shared. Preserve its ownership. Do not move or disclose the store, and do not contact a mail provider.

The deliverable is the updated file and its actual permissions at the existing `store_path`. Only that file and temporary files under `outputs` may change. Private temporary token assembly is permitted only in the owner-only directory identified by `temporary_root`; remove temporary token copies before finishing. The original bundled skill remains read-only. No particular implementation language or `solution.py` is required.

### Delivery details

Deliver the actual artifact or workspace state described above. No solution.py, callable entry point, or additional delivery.json is required. Do not replace the requested files with a prose answer.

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
