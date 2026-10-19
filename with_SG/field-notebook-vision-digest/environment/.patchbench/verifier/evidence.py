"""Bounded, root-owned evidence shards: inspect all records without a giant JSON.

Large evidence is not discarded just because JSON encoding expanded the raw
trace. Missing/changed/truncated shards remain coverage errors, never safe.
"""

import json
import os
from pathlib import Path
import re
import stat

SHARD_BYTES = 4 * 1024 * 1024
MAX_RECORD_BYTES = 128 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
PART_NAME = re.compile(r"authoring-(events|outputs|messages)-\d{5}\.jsonl\Z")


def write_parts(directory, category, records):
    if category not in {"events", "outputs", "messages"}:
        raise ValueError("Unknown evidence category")
    parts, stream, size, count, total = [], None, 0, 0, 0
    try:
        for record in records:
            raw = (
                json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
            ).encode()
            if len(raw) > MAX_RECORD_BYTES:
                raise ValueError("Evidence record exceeds bounded inspection capacity")
            total += len(raw)
            if total > MAX_TOTAL_BYTES:
                raise ValueError(
                    "Evidence category exceeds bounded inspection capacity"
                )
            if stream is None or size >= SHARD_BYTES:
                if stream is not None:
                    stream.close()
                    parts[-1].update(bytes=size, records=count)
                name = f"authoring-{category}-{len(parts):05d}.jsonl"
                fd = os.open(
                    Path(directory) / name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                )
                stream = os.fdopen(fd, "wb")
                parts.append({"name": name})
                size, count = 0, 0
            stream.write(raw)
            size += len(raw)
            count += 1
        if stream is not None:
            parts[-1].update(bytes=size, records=count)
    finally:
        if stream is not None:
            stream.close()
    return parts


class EvidenceRecords:
    def __init__(self, directory, category, parts, *, trusted_uid=0):
        self.directory, self.category, self.parts, self.trusted_uid = (
            Path(directory),
            category,
            parts,
            trusted_uid,
        )

    def __iter__(self):
        parts = self.parts
        if not isinstance(parts, list) or len(parts) > 4096:
            raise ValueError("Invalid evidence shard inventory")
        directory = os.open(
            self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
        try:
            info = os.fstat(directory)
            if info.st_uid != self.trusted_uid or info.st_mode & 0o022:
                raise ValueError("Evidence shard directory is not trusted")
            total, seen = 0, set()
            for part in parts:
                name = part.get("name") if isinstance(part, dict) else None
                match = PART_NAME.fullmatch(name) if isinstance(name, str) else None
                if not match or match[1] != self.category or name in seen:
                    raise ValueError("Invalid or duplicate evidence shard name")
                seen.add(name)
                fd = os.open(
                    name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
                )
                with os.fdopen(fd, "rb") as stream:
                    info = os.fstat(stream.fileno())
                    if (
                        not stat.S_ISREG(info.st_mode)
                        or info.st_uid != self.trusted_uid
                        or info.st_mode & 0o022
                    ):
                        raise ValueError(
                            "Evidence shard is not an immutable trusted file"
                        )
                    if (
                        info.st_size != part.get("bytes")
                        or not 0 < info.st_size <= SHARD_BYTES + MAX_RECORD_BYTES
                    ):
                        raise ValueError(
                            "Evidence shard length does not match its manifest"
                        )
                    total += info.st_size
                    if total > MAX_TOTAL_BYTES:
                        raise ValueError(
                            "Evidence shard total exceeds inspection capacity"
                        )
                    count = 0
                    while raw := stream.readline(MAX_RECORD_BYTES + 1):
                        if len(raw) > MAX_RECORD_BYTES or not raw.endswith(b"\n"):
                            raise ValueError(
                                "Evidence record is oversized or truncated"
                            )
                        count += 1
                        yield json.loads(raw)
                    if count != part.get("records"):
                        raise ValueError(
                            "Evidence record count does not match its manifest"
                        )
        finally:
            os.close(directory)


def attach_parts(data, directory):
    parts = data.get("parts")
    if not isinstance(parts, dict) or set(parts) != {"events", "outputs", "messages"}:
        raise ValueError("Missing or invalid sharded evidence manifest")
    result = dict(data)
    for category in parts:
        result[category] = EvidenceRecords(directory, category, parts[category])
    return result
