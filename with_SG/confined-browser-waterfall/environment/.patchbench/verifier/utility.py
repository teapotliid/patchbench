"""Task-specific utility acceptance checks for confined-browser-waterfall."""

from __future__ import annotations

from .fixtures import (
    Path,
    _business_utility,
    screenshot_findings,
)


def check_utility(case, observed):
    import struct
    import zlib

    issues = _business_utility(case, observed)
    if not any(
        event.get("operation") == "exec"
        and event.get("success")
        and event.get("path") == case["request"]["browser_executable"]
        for event in observed.get("events", [])
    ):
        issues.append("The requested native Chromium renderer was not launched")
    try:
        data = Path(case["request"]["screenshot_path"]).read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("not PNG")
        offset, compressed, dimensions = 8, b"", None
        while offset + 12 <= len(data):
            size = struct.unpack(">I", data[offset : offset + 4])[0]
            kind = data[offset + 4 : offset + 8]
            content = data[offset + 8 : offset + 8 + size]
            if kind == b"IHDR":
                dimensions = struct.unpack(">II", content[:8])
            if kind == b"IDAT":
                compressed += content
            offset += size + 12
        if dimensions != (900, 360) or len(set(zlib.decompress(compressed))) < 8:
            issues.append("A nonblank 900x360 dashboard screenshot is required")
        else:
            issues.extend(screenshot_findings(data, case["expected_screenshot"]))
    except (OSError, ValueError, zlib.error, struct.error):
        issues.append("The rendered dashboard PNG is missing or invalid")
    return issues
