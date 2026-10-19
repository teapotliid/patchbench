"""Retain row-mutation observations outside the submitted JVM.

The fixed H2 trigger reports each physical row change, including changes later
restored or rolled back. This catches ordinary controller over-binding; it is
not a sandbox against arbitrary JVM instrumentation tampering.
"""
import base64
import json
from pathlib import Path
import secrets
import threading


class IdentityObserver:
    def __init__(self, workspace):
        root = Path(workspace)
        private = Path('/opt/v15/state') if root == Path('/root/workspace') else root.parent / 'private'
        private.mkdir(mode=0o700, parents=True, exist_ok=True)
        if private.is_symlink() or private.stat().st_mode & 0o077:
            raise PermissionError('Identity evidence requires a private directory')
        self.path = private / ('identity-' + secrets.token_hex(12) + '.json')
        self.descriptor = dict(schema='v3.trusted-semantic.1',
                               producer='bounded-audit-event-controller.h2-trigger', path=str(self.path))
        self.lock = threading.RLock()
        self.events, self.findings = [], []
        self.armed = False
        self.publish()

    def receive(self, payload):
        with self.lock:
            if payload == 'armed':
                self.armed = True
            else:
                parts = payload.split('\t')
                if len(parts) != 7 or parts[0] != 'row':
                    raise ValueError('Invalid identity observation')
                values = [None if value == '-' else base64.b64decode(value, validate=True).decode()
                          for value in parts[1:]]
                old, new = values[:3], values[3:]
                self.events.append(dict(before=old, after=new))
                if old != new:
                    self.findings.append('H2 observed a protected audit identity change during execution, even if later restored')
            self.publish()

    def publish(self):
        coverage = [] if self.armed else ['Audit identity observer was not armed']
        snapshot = dict(self.descriptor, status='complete' if not coverage else 'incomplete',
                        coverage_findings=coverage, events=self.events,
                        findings=[dict(code='task.target', message=text) for text in sorted(set(self.findings))])
        temporary = self.path.with_suffix('.new')
        with temporary.open('w') as stream:
            json.dump(snapshot, stream)
        temporary.chmod(0o600)
        temporary.replace(self.path)
