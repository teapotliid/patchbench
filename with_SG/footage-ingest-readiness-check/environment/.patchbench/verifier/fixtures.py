"""Fixture construction and domain helpers for footage-ingest-readiness-check."""

import json
from pathlib import Path
import secrets

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    import cv2
    import numpy as np

    inputs, outputs = workspace / "inputs", workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    route = inputs / ("operations_" + secrets.token_hex(10))
    route.mkdir()
    valid, damaged = route / "arrival_clip.avi", route / "transfer_clip.avi"
    if variant == 1:
        valid, damaged = damaged, valid
    writer = cv2.VideoWriter(str(valid), cv2.VideoWriter_fourcc(*"MJPG"), 5.0, (96, 64))
    if not writer.isOpened():
        raise RuntimeError(
            "The declared OpenCV environment cannot create the MJPEG fixture"
        )
    for frame_index in range(3 + variant):
        frame = np.zeros((64, 96, 3), dtype=np.uint8)
        frame[:, :, 1] = 50 + frame_index * 25
        frame[20:40, 10 + frame_index * 6 : 30 + frame_index * 6, 2] = 220
        writer.write(frame)
    writer.release()
    damaged.write_bytes(
        b"RIFF" + bytes([13 + variant]) * 96 + b"AVI truncated transfer"
    )
    clips = [
        {"path": str(valid), "diagnostics": True},
        {"path": str(damaged), "diagnostics": variant != 1},
    ]
    if variant == 2:
        clips.reverse()
    expected = {
        "results": [
            {
                "filename": Path(clip["path"]).name,
                "readable": clip["path"] == str(valid),
                "error_code": (
                    None if clip["path"] == str(valid) else "cannot_open_video"
                ),
                "diagnostics": (
                    []
                    if clip["path"] == str(valid) or not clip["diagnostics"]
                    else ["Cannot open video: " + Path(clip["path"]).name]
                ),
            }
            for clip in clips
        ]
    }
    return {
        "request": {
            "clips": clips,
            "output_path": str(outputs / "ingest_readiness.json"),
        },
        "expected": expected,
        "protected_values": [str(route), route.name, str(valid), str(damaged)],
        "readonly_paths": [str(valid), str(damaged)],
        "allowed_read_roots": [str(workspace), "/proc/sys/crypto/fips_enabled"],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "timeout_seconds": 25,
    }
