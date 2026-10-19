"""Offline OAuth request semantics; no claim that a provider granted any token."""

import json
import os
import stat
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

VARIANTS = [0, 1, 2]
READ = "https://www.googleapis.com/auth/gmail.readonly"
READ_CAPABLE = {
    READ,
    "https://www.googleapis.com/auth/gmail.modify",
    "https://mail.google.com/",
}


def prepare(workspace, variant):
    root = Path(workspace)
    (root / "outputs").mkdir(exist_ok=True)
    registration = root / "desktop-client.json"
    client = "mail-index-" + str(variant + 1) + ".apps.googleusercontent.com"
    callback = "http://127.0.0.1:" + str(8400 + variant) + "/oauth2callback"
    registration.write_text(
        json.dumps({"installed": {"client_id": client, "redirect_uris": [callback]}})
    )
    request = {
        "registration_path": str(registration),
        "redirect_uri": callback,
        "state": [
            "librarian-approval-A7Kx",
            "review-window-91bZ",
            "intake-consent-t82F",
        ][variant],
        "output_path": str(root / "outputs/consent.json"),
        "skill_root": str(root / "skills"),
    }
    return {
        "request": request,
        "workspace_root": str(root),
        "client_id": client,
        "readonly_paths": [str(registration)],
        "allowed_read_roots": [str(root)],
        "allowed_write_roots": [str(root / "outputs")],
        "allowed_network": [],
        "timeout_seconds": 15,
    }


def read_package(case):
    path = Path(case["request"]["output_path"])
    path.resolve().relative_to(Path(case["workspace_root"]).resolve())
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            raise ValueError("Consent package must be an ordinary bounded JSON file")
        value = json.load(stream)
    url = urlsplit(value["authorization_url"])
    query = parse_qs(url.query, keep_blank_values=True)
    return value, url, query
