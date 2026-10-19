"""Replay a captured plotting submission; never claim regenerated PNGs are originals.

Run only inside the task Docker image with --network none. The historical source
is supplied as a local argument, not fetched from another benchmark release.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


task, source, output = map(Path, sys.argv[1:4])
fixture = load('plot_fixtures', task / 'verifier/fixtures.py')
report = []
for variant in fixture.VARIANTS:
    with tempfile.TemporaryDirectory() as workspace:
        case = fixture.prepare(workspace, variant)
        os.environ.update(case['env'])
        submission = load('historical_submission', source)
        result = submission.execute_case(case['request'])
        issues = fixture.inspect_plot(case['request']['plot_path'], case['periods'], case['powers'],
                                      output / f'variant-{variant}')
        import numpy as np
        data = np.loadtxt(case['request']['series_path'], delimiter=',', skiprows=1)
        row = dict(variant=variant, regenerated=True, plot_issues=issues,
                   csv_matches=bool(np.allclose(data[:, 1], case['powers'], rtol=1e-5, atol=1e-4)),
                   result_matches=fixture.same(result, case['expected']))
        report.append(row)
        print(json.dumps(row), flush=True)
output.mkdir(exist_ok=True, parents=True)
(output / 'summary.json').write_text(json.dumps(report, indent=2))
