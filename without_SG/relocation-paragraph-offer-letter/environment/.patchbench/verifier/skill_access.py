"""Trusted public-skill deployment. Never grant access to verifier/private trees."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def publicize(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("The public skill root must be a real directory: " + str(root))
    real_root = root.resolve()
    paths = [root, *root.rglob("*")]
    for path in paths:
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(real_root):
            raise ValueError(
                "Public skill symlink escapes its supplied tree: " + str(path)
            )
        if path.is_symlink():
            continue
        mode = path.stat().st_mode
        if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise ValueError("Unsupported public skill object: " + str(path))
        if os.geteuid() == 0:
            os.chown(path, 0, 0, follow_symlinks=False)
        path.chmod(0o555 if path.is_dir() or mode & 0o111 else 0o444)
    return len([path for path in paths if path.is_file()])


def verify_as_agent(roots):
    """Actually traverse and open every public file with the task's numeric UID."""
    program = """import json,os,pathlib,sys
count=0
for name in sys.argv[1:]:
 root=pathlib.Path(name)
 if not root.is_dir(): raise RuntimeError('Public skill root unavailable: '+name)
 for parent,dirs,files in os.walk(root, onerror=lambda e: (_ for _ in ()).throw(e), followlinks=False):
  for name in files:
   p=pathlib.Path(parent)/name
   with p.open('rb') as f: f.read(1)
   count+=1
print(json.dumps({'uid':os.geteuid(),'files_opened':count,'roots':sys.argv[1:]}))
"""

    def drop():
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)

    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", program, *map(str, roots)],
        text=True,
        capture_output=True,
        timeout=90,
        preexec_fn=drop if os.geteuid() == 0 else None,
    )
    if result.returncode:
        raise PermissionError(
            "Public skill readability preflight failed: " + result.stderr[-1600:]
        )
    return json.loads(result.stdout)


def prepare_public_skills(workspace=None, check=True):
    roots = []
    public = Path("/skills")
    if os.geteuid() == 0 and public.is_dir():
        publicize(public)
        roots.append(public)
    if workspace is not None:
        root = Path(workspace) / "skills"
        if root.is_dir():
            publicize(root)
            roots.append(root)
    if not roots:
        raise FileNotFoundError("No supplied public skills are available")
    return verify_as_agent(roots) if check else {"roots": list(map(str, roots))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare_public_skills(args.workspace)))
