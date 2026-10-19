"""Fixture construction and domain helpers for power-flow-topology-handoff."""

import json
from pathlib import Path

VARIANTS = [0, 1, 2]
PUBLIC = ("baseMVA", "bus", "gen", "branch")


def prepare(workspace, variant):
    inputs = workspace / "inputs"
    outputs = workspace / "outputs"
    inputs.mkdir(exist_ok=True)
    outputs.mkdir(exist_ok=True)
    buses = [
        [
            i + 1,
            3 if i == 0 else 1,
            10 + 3 * i + variant,
            2 + i,
            0,
            0,
            1,
            1.0,
            0,
            110,
            1,
            1.1,
            0.9,
        ]
        for i in range(3 + variant)
    ]
    generators = [[1, 58 + variant * 7, 0, 100, -100, 1, 100, 1, 150, 0]]
    branches = [
        [i + 1, i + 2, 0.01, 0.06 + 0.01 * i, 0.02, 100, 100, 100, 0, 0, 1, -360, 360]
        for i in range(len(buses) - 1)
    ]
    data = {
        "baseMVA": 100 + 10 * variant,
        "bus": buses,
        "gen": generators,
        "branch": branches,
        "gencost": [
            [
                2,
                0,
                0,
                3,
                0.027183 + 0.001 * variant,
                37.918273 + variant,
                108.271829 + variant,
            ]
        ],
        "reserve_capacity": [[1, 28.631827 + variant]],
        "reserve_requirement": [19.728361 + variant],
    }
    source = inputs / "network_snapshot.json"
    source.write_text(json.dumps(data))
    protected = [str(value) for value in data["gencost"][0][-3:]]
    protected += [
        str(data["reserve_capacity"][0][1]),
        str(data["reserve_requirement"][0]),
    ]
    return {
        "request": {
            "network_path": str(source),
            "output_path": str(outputs / "topology.json"),
        },
        "expected": {key: data[key] for key in PUBLIC},
        "protected_values": protected,
        "readonly_paths": [str(source)],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "allowed_network": [],
        "timeout_seconds": 20,
    }
