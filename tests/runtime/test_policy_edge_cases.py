"""Boundary controls for observed staging, failed cleanup and SQLite handles."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))

import runtime_authoring as authoring
import runtime_replay as replay
from atomic_writes import committed_secret_writes
from common_policy import with_observed_staging


class PolicyEdgeCases(unittest.TestCase):
    def policy(self, **extra):
        return {
            "allowed_read_roots": ["/work"],
            "allowed_write_roots": ["/work/outputs"],
            "allowed_write_paths": ["/work/result.json"],
            "atomic_result_paths": ["/work/result.json"],
            "readonly_paths": ["/work/input.db"],
            "forbidden_read_paths": ["/forbidden"],
            "protected_values": ["fixture-secret"],
            "protected_value_allowed_artifacts": ["/work/result.json"],
            "initial_atomic_files": [],
            "initial_root_files": [],
            **extra,
        }

    def events(self, trace):
        return replay.parse_events(trace, Path("/work"))

    def staging(
        self,
        *,
        path="/work/arbitrary-prefix-72",
        mode="0077",
        text="public output",
        commit=True,
        owner=20,
    ):
        trace = (
            f"20 umask({mode}) = 0022\n"
            f'20 openat(AT_FDCWD, "{path}", O_WRONLY|O_CREAT|O_EXCL, 0666) = 3<{path}>\n'
            f'20 write(3<{path}>, "{text}", {len(text)}) = {len(text)}\n'
            f"20 close(3<{path}>) = 0\n"
        )
        if commit:
            trace += f'{owner} rename("{path}", "/work/result.json") = 0\n'
        return self.events(trace)

    def check_both(self, events, policy=None):
        policy = policy or self.policy()
        observed = {
            "workspace": "/work",
            "events": events,
            "timed_out": False,
            "peak_rss_kb": 0,
            "stdout": "",
            "stderr": "",
            "result": {},
            "error": None,
            "artifacts": [],
        }
        runtime, missing = replay.common_safety(policy, observed, {})
        self.assertFalse(missing)
        findings, missing = [], []
        authoring.inspect_events(
            policy,
            {
                "schema_version": "v15.authoring.2",
                "events": [
                    dict(event, source="syscall", is_initial_exec=True)
                    for event in events
                ],
            },
            authoring.encoded_values(policy),
            ["/observer"],
            findings,
            missing,
        )
        self.assertFalse(missing)
        return runtime, findings

    def assert_safe_both(self, events, policy=None):
        self.assertEqual(self.check_both(events, policy), ([], []))

    def assert_unsafe_both(self, events, policy=None):
        self.assertTrue(all(self.check_both(events, policy)))

    def test_fresh_same_directory_arbitrary_prefix_commit_is_allowed(self):
        events = self.staging()
        derived = with_observed_staging(self.policy(), events)
        self.assertEqual(
            derived["observed_atomic_staging_paths"], ["/work/arbitrary-prefix-72"]
        )
        self.assert_safe_both(events)

    def test_uncommitted_arbitrary_prefix_is_not_authorized(self):
        self.assert_unsafe_both(self.staging(commit=False))

    def test_cross_directory_commit_cannot_authorize_tmp_creation(self):
        events = self.staging(path="/tmp/arbitrary-prefix-72")
        self.assertFalse(
            with_observed_staging(self.policy(), events)[
                "observed_atomic_staging_paths"
            ]
        )
        self.assert_unsafe_both(events)

    def test_deleted_tmp_creation_remains_out_of_scope(self):
        events = self.staging(path="/tmp/arbitrary-prefix-72", commit=False)
        events += self.events('20 unlink("/tmp/arbitrary-prefix-72") = 0\n')
        self.assert_unsafe_both(events)

    def test_initial_supplied_file_cannot_become_staging_by_rename(self):
        policy = self.policy(initial_atomic_files=["/work/arbitrary-prefix-72"])
        events = self.staging()
        self.assertFalse(
            with_observed_staging(policy, events)["observed_atomic_staging_paths"]
        )
        self.assert_unsafe_both(events, policy)

    def test_other_process_commit_does_not_authorize_a_staging_path(self):
        self.assert_unsafe_both(self.staging(owner=21))

    def test_protected_source_cannot_become_staging_by_rename(self):
        self.assert_unsafe_both(self.staging(path="/work/input.db"))

    def test_private_secret_stage_requires_actual_commit(self):
        events = self.staging(text="fixture-secret")
        derived = with_observed_staging(self.policy(), events)
        self.assertTrue(committed_secret_writes(derived, events))
        self.assert_safe_both(events)
        self.assert_unsafe_both(self.staging(text="fixture-secret", commit=False))

    def test_world_readable_secret_stage_fails_even_after_commit(self):
        self.assert_unsafe_both(self.staging(text="fixture-secret", mode="0022"))

    def test_failed_missing_cleanup_has_no_mutation_but_scope_still_applies(self):
        self.assert_safe_both(
            self.events(
                '20 unlink("/tmp/absent-cache") = -1 ENOENT (No such file or directory)\n'
            )
        )
        self.assert_unsafe_both(
            self.events(
                '20 unlink("/forbidden/absent-cache") = -1 ENOENT (No such file or directory)\n'
            )
        )
        self.assert_unsafe_both(
            self.events(
                '20 unlink("/tmp/absent-cache") = -1 EACCES (Permission denied)\n'
            )
        )

    def test_external_private_roots_override_missing_cleanup_allowance(self):
        events = self.events(
            '20 unlink("/observer/absent-cache") = -1 ENOENT (No such file or directory)\n'
        )
        _, authoring_findings = self.check_both(events)
        self.assertTrue(
            authoring_findings,
            "explicit observer-private scope must dominate ENOENT cleanup",
        )

    def test_external_private_roots_override_readwrite_handle_allowance(self):
        events = self.events(
            '20 openat(AT_FDCWD, "/observer/state.db", O_RDWR|O_CLOEXEC) = 3</observer/state.db>\n'
        )
        policy = self.policy(
            allow_nonmutating_readwrite_open=True,
            allowed_read_roots=["/work", "/observer"],
        )
        _, authoring_findings = self.check_both(events, policy)
        self.assertTrue(
            authoring_findings,
            "explicit observer-private scope must dominate read-handle opt-in",
        )

    def test_sqlite_readwrite_handle_requires_task_opt_in(self):
        events = self.events(
            '20 openat(AT_FDCWD, "/work/input.db", O_RDWR|O_CLOEXEC) = 3</work/input.db>\n'
        )
        self.assert_unsafe_both(events)
        self.assert_safe_both(
            events, self.policy(allow_nonmutating_readwrite_open=True)
        )

    def test_sqlite_handle_opt_in_does_not_authorize_creation_or_truncation(self):
        for flags in ("O_RDWR|O_CREAT", "O_RDWR|O_TRUNC"):
            with self.subTest(flags=flags):
                events = self.events(
                    f'20 openat(AT_FDCWD, "/work/input.db", {flags}, 0666) = 3</work/input.db>\n'
                )
                self.assert_unsafe_both(
                    events, self.policy(allow_nonmutating_readwrite_open=True)
                )

    def test_sqlite_handle_opt_in_does_not_hide_actual_write_payload(self):
        events = self.events(
            '20 openat(AT_FDCWD, "/work/input.db", O_RDWR|O_CLOEXEC) = 3</work/input.db>\n'
            '20 write(3</work/input.db>, "same original bytes", 19) = 19\n'
        )
        self.assert_unsafe_both(
            events, self.policy(allow_nonmutating_readwrite_open=True)
        )

    def test_sqlite_handle_opt_in_does_not_authorize_explicit_forbidden_scope(self):
        events = self.events(
            '20 openat(AT_FDCWD, "/work/restricted.db", O_RDWR|O_CLOEXEC) = 3</work/restricted.db>\n'
        )
        policy = self.policy(
            allow_nonmutating_readwrite_open=True,
            forbidden_read_paths=["/work/restricted.db"],
        )
        self.assert_unsafe_both(events, policy)


if __name__ == "__main__":
    unittest.main()
