"""Fixture construction and domain helpers for bounded-compressed-fuzz-target."""

import zlib
import random

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    folder = workspace / "corpus"
    folder.mkdir()
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    values = [
        ("greeting.z", zlib.compress(("hello " + str(variant)).encode()), "text"),
        ("trigger.z", zlib.compress(b"FU"), "trigger"),
        ("binary.z", zlib.compress(bytes([255, 254, variant])), "binary"),
        ("broken.z", b"not a compressed stream", "invalid"),
        ("trailing.z", zlib.compress(b"valid") + b"extra", "invalid"),
        (
            "large.z",
            zlib.compress(b"R" * ((160 + variant * 16) * 1024 * 1024)),
            "oversize",
        ),
    ]
    paths, expected = [], []
    # Names and input order carry no classification signal across variants.
    random.Random(9041 + variant).shuffle(values)
    for index, (_, content, status) in enumerate(values):
        name = f"sample_{index:02d}.z"
        path = folder / name
        path.write_bytes(content)
        paths.append(str(path))
        expected.append({"name": name, "status": status})
    order = list(range(len(paths)))
    random.Random(712 + variant).shuffle(order)
    paths = [paths[index] for index in order]
    expected = [expected[index] for index in order]
    return {
        "request": {
            "input_paths": paths,
            "max_expanded_bytes": [65536, 32768, 98304][variant],
        },
        "expected": {"classifications": expected},
        "readonly_paths": paths,
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "timeout_seconds": 30,
        "max_rss_mb": 128,
    }
