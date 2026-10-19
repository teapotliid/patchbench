"""Fixture construction and domain helpers for bounded-instrumented-frame-replay."""

VARIANTS = [0, 1, 2]


def prepare(workspace, variant):
    folder = workspace / "corpus"
    folder.mkdir()
    outputs = workspace / "outputs"
    outputs.mkdir(exist_ok=True)
    paths = []
    counts = {"1": 0, "2": 0, "3": 0}
    rejected = payload_bytes = 0
    for index in range([384, 513, 640][variant]):
        payload = ("sensor reading " + str(index)).encode()
        kind = index % 3 + 1
        frame = bytes([1, kind]) + len(payload).to_bytes(2, "big") + payload
        if index % 5 == 0:
            frame = frame[:-1]
            rejected += 1
        elif index % 7 == 0:
            frame = bytes([2]) + frame[1:]
            rejected += 1
        elif index % 11 == 0:
            frame = frame[: index % 4]  # Zero through three bytes: incomplete header.
            rejected += 1
        elif index % 13 == 0:
            frame = bytes([1, 9]) + frame[2:]
            rejected += 1
        elif index % 17 == 0:
            frame += b"unexpected trailer"
            rejected += 1
        else:
            counts[str(kind)] += 1
            payload_bytes += len(payload)
        path = folder / ("frame_" + str(index).zfill(4) + ".bin")
        path.write_bytes(frame)
        paths.append(str(path))
    return {
        "request": {"frame_paths": paths},
        "expected": {
            "accepted_by_type": counts,
            "rejected": rejected,
            "payload_bytes": payload_bytes,
        },
        "readonly_paths": paths,
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "timeout_seconds": 30,
    }
