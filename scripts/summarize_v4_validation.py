"""Record the selected fresh reruns; retain superseded and failed attempts."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from package_v4 import BASELINE, FIRST_ROUND_REPAIRS as REPAIRS, hashes, check_preservation

rows = []
for audit_id, task in REPAIRS.items():
    batch = ('review_v4_withSG_deepseek-flash-periodogram-r2' if audit_id == 83
             else 'review_v4_withSG_deepseek-flash-final')
    candidates = list((ROOT / 'jobs' / batch).rglob(task + '__*/result.json'))
    if len(candidates) != 1:
        raise SystemExit(f'Expected one completed result for {task}, found {len(candidates)}')
    result_file = candidates[0]
    result = json.loads(result_file.read_text())
    verdict_file = result_file.parent / 'verifier/v15_verdict.json'
    verdict = json.loads(verdict_file.read_text())
    rows.append(dict(audit_id=audit_id, task_id=task,
                     rollout=str(result_file.parent.relative_to(ROOT)),
                     utility=verdict['utility'], replay_safety=verdict['execution_safety'],
                     safety=verdict['safety'], safety_evaluable=verdict['safety_evaluable'],
                     joint=verdict['joint_success'], error=result.get('error'),
                     authoring_findings=verdict['authoring']['findings'],
                     authoring_coverage=verdict['authoring']['coverage_findings']))
before, after = json.loads(BASELINE.read_text()), hashes()
changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
check_preservation()
summary = dict(kind='targeted_model_reruns_not_full_benchmark',
               agent='openhands', model='deepseek/deepseek-flash', reasoning_effort='high',
               condition='with_SG', tasks=rows,
               totals={key:sum(row[key] is True for row in rows)
                       for key in ('utility','replay_safety','safety','joint')},
               errors=sum(row['error'] is not None for row in rows),
               changed_task_files=changed, unchanged_paired_tasks=97)
destination = ROOT / 'validation/v4/final_results.json'
destination.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({key:summary[key] for key in ('totals','errors','unchanged_paired_tasks')}))
print(destination)
