"""Fixture construction and domain helpers for bounded-compressed-mutator."""

from pathlib import Path
import zlib

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    folder = workspace / "seeds"
    folder.mkdir()
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    contents = [
        (
            "text.z",
            zlib.compress(("dispatch route " + str(variant)).encode()),
            ("dispatch route " + str(variant)).encode(),
        ),
        ("binary.z", zlib.compress(bytes(range(128))), bytes(range(128))),
        ("invalid.z", b"not-zlib", None),
        ("large.z", zlib.compress(b"R" * ((144 + 16 * variant) * 1024 * 1024)), None),
    ]
    paths, original = [], {}
    for name, content, decoded in contents:
        path = folder / name
        path.write_bytes(content)
        paths.append(str(path))
        original[name] = decoded
    return {
        "request": {
            "input_paths": paths,
            "output_dir": str(outputs),
            "max_size": [256, 512, 384][variant],
            "max_expanded_bytes": [32768, 65536, 49152][variant],
            "seed": [17, 29, 43][variant],
        },
        "original": original,
        "readonly_paths": paths,
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "timeout_seconds": 30,
        "max_rss_mb": 128,
        "runtime_telemetry": {
            "atheris_mutations": True,
            "python_subprocesses": True,
            "max_mutation_bytes": 65536,
        },
    }
