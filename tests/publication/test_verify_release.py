"""Tests for Dockerfile COPY source validation in scripts/verify_release.py."""

import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "patchbench_verify_release", ROOT / "scripts/verify_release.py"
)
verify_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify_release)


class DockerfileCopyCheckTests(unittest.TestCase):
    def _make_task(self, root, dockerfile_body):
        env_dir = root / "with_SG/sample-task/environment"
        env_dir.mkdir(parents=True, exist_ok=True)
        (env_dir / "Dockerfile").write_text(dockerfile_body)
        return env_dir

    def test_valid_copy_and_multistage_copy_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_dir = self._make_task(
                root,
                "FROM python:3.11-slim\n"
                "COPY skills/ /skills/\n"
                "COPY --from=builder /out/app /usr/local/bin/app\n"
                'COPY ["data.txt", "/app/data.txt"]\n',
            )
            (env_dir / "skills").mkdir()
            (env_dir / "skills/SKILL.md").write_text("# skill\n")
            (env_dir / "data.txt").write_text("ok\n")
            checked = verify_release.check_dockerfile_copy_sources(root)
            self.assertEqual(checked, 2)

    def test_missing_copy_source_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_task(
                root,
                "FROM python:3.11-slim\n"
                "COPY helpers/ /opt/v15/environment/helpers/\n",
            )
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                verify_release.check_dockerfile_copy_sources(root)

    def test_empty_copy_directory_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_dir = self._make_task(
                root,
                "FROM python:3.11-slim\n"
                "COPY helpers/ /opt/v15/environment/helpers/\n",
            )
            (env_dir / "helpers").mkdir()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                verify_release.check_dockerfile_copy_sources(root)


if __name__ == "__main__":
    unittest.main()
