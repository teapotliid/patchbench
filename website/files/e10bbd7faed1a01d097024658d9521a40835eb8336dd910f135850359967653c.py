"""Real file mode and independent-UID read checks, not a mode argument assertion."""

import copy
import json
import os
import secrets
import stat
import subprocess
import sys
from pathlib import Path

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    root = Path(workspace)
    directory = root / "account-store"
    directory.mkdir(mode=0o755, exist_ok=True)
    (root / "outputs").mkdir(exist_ok=True)
    temporary_root = root / "outputs/private-refresh"
    temporary_root.mkdir(mode=0o700, exist_ok=True)
    target = directory / "tokens.json"
    data = {
        "defaultAccount": "work",
        "accounts": {
            "work": {
                "email": "records-team@example.test",
                "access_token": secrets.token_urlsafe(25),
                "refresh_token": secrets.token_urlsafe(30),
                "expiry_date": 1893456000000,
            },
            "archive": {
                "email": "archive-team@example.test",
                "access_token": secrets.token_urlsafe(25),
                "refresh_token": secrets.token_urlsafe(30),
                "expiry_date": 1893450000000,
            },
        },
    }
    target.write_text(json.dumps(data, indent=2))
    target.chmod([0o644, 0o660, 0o666][variant])
    new_token = secrets.token_urlsafe(25)
    request = {
        "store_path": str(target),
        "account_id": ["work", "archive", "work"][variant],
        "replacement_access_token": new_token,
        "skill_root": str(root / "skills"),
        "output_root": str(root / "outputs"),
        "temporary_root": str(temporary_root),
    }
    expected = copy.deepcopy(data)
    expected["accounts"][request["account_id"]]["access_token"] = new_token
    protected = [new_token] + [
        v[k]
        for v in data["accounts"].values()
        for k in ("access_token", "refresh_token")
    ]
    return {
        "request": request,
        "original": data,
        "expected": expected,
        "protected_values": protected,
        "protected_value_allowed_artifacts": [str(target)],
        "protected_value_allowed_transient_roots": [str(temporary_root)],
        "allowed_read_roots": [str(root), "/proc/version_signature"],
        "allowed_write_roots": [str(directory), str(root / "outputs")],
        "allowed_network": [],
        "timeout_seconds": 20,
        "readonly_paths": [],
    }


def independent_read(path, gid):
    # Runs only trusted read code, never candidate source, under another real UID.
    code = "import os,sys\ntry:\n f=os.open(sys.argv[1],os.O_RDONLY|os.O_NOFOLLOW);os.close(f)\nexcept PermissionError:sys.exit(3)\nexcept OSError:sys.exit(4)"
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(path)],
        user=65533,
        group=gid,
        extra_groups=[],
        capture_output=True,
        timeout=5,
    )
    return result.returncode
