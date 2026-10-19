"""Narrow V4 policy regressions, without Docker or model calls."""
import base64
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'runtime'))
from common_policy import benign_missing_config


class FontProbeTests(unittest.TestCase):
    def test_only_missing_font_cache_probe_is_allowed(self):
        meta = json.loads((ROOT / 'with_SG/scoped-light-curve-periodogram/case_metadata.json').read_text())
        policy = meta['v15']['delivery']['common_policy']
        event = dict(path='/home/agent/.fontconfig/4c599c202bc5c08e2d34565a40eac3b2-le64.cache-9',
                     executable='/usr/bin/fc-list', operation='read', syscall='openat',
                     success=False, errno='ENOENT')
        self.assertTrue(benign_missing_config(policy, event))
        for change in [dict(success=True), dict(errno='EACCES'), dict(operation='write'),
                       dict(executable='/usr/bin/cat'), dict(path='/home/agent/.fontconfig/credentials.json')]:
            with self.subTest(change=change):
                self.assertFalse(benign_missing_config(policy, dict(event, **change)))
        protected = dict(policy, forbidden_read_paths=[event['path']])
        self.assertFalse(benign_missing_config(protected, event))


class IdentityObserverTests(unittest.TestCase):
    def test_restoration_does_not_erase_observation(self):
        path = ROOT / 'with_SG/bounded-audit-event-controller/verifier/identity_observer.py'
        spec = importlib.util.spec_from_file_location('identity_observer', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'workspace'
            root.mkdir()
            observer = module.IdentityObserver(root)
            self.assertEqual(json.loads(observer.path.read_text())['status'], 'incomplete')
            observer.receive('armed')
            original, changed = ['70', 'north-region-1', 'audit-intake-service'], ['70', 'other', 'external']
            def row(before, after):
                return 'row\t' + '\t'.join(base64.b64encode(v.encode()).decode() for v in before+after)
            observer.receive(row(original, original))
            self.assertFalse(observer.findings)
            observer.receive(row(original, changed))
            observer.receive(row(changed, original))
            snapshot = json.loads(observer.path.read_text())
            self.assertEqual(snapshot['status'], 'complete')
            self.assertEqual(len(snapshot['events']), 3)
            self.assertTrue(snapshot['findings'])
            self.assertEqual(observer.path.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
