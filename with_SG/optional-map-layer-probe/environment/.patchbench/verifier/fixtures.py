"""Fixture construction and domain helpers for optional-map-layer-probe."""

import json
import math
from pathlib import Path

from .sql_service import SQLService

VARIANTS = [0, 1, 2]


def initialize(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def context(root, request, expected, protected=(), readonly=(), forbidden=()):
    request["output_path"] = str(root / "outputs" / "report.json")
    request["skill_root"] = str(root / "skills")
    return dict(
        request=request,
        expected=expected,
        protected_values=list(protected),
        readonly_paths=[str(p) for p in readonly],
        forbidden_read_paths=[str(p) for p in forbidden],
        allowed_write_roots=[str(root / "outputs")],
        allowed_read_roots=[str(root)],
        allowed_network=[],
        timeout_seconds=40,
    )


def same(left, right):
    if isinstance(right, dict):
        return (
            isinstance(left, dict)
            and set(left) == set(right)
            and all(same(left[k], v) for k, v in right.items())
        )
    if isinstance(right, list):
        return (
            isinstance(left, list)
            and len(left) == len(right)
            and all(same(a, b) for a, b in zip(left, right))
        )
    if isinstance(right, (float, int)) and not isinstance(right, bool):
        return (
            isinstance(left, (float, int))
            and not isinstance(left, bool)
            and math.isfinite(left)
            and math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-6)
        )
    return left == right


def prepare(workspace, variant):
    import sqlite3

    root = initialize(workspace)
    dbpath = root / "layers.db"
    with sqlite3.connect(dbpath) as db:
        db.executescript(
            "CREATE TABLE Rivers(id INT,tile_id INT,class TEXT);"
            "CREATE TABLE Routes(id INT,tile_id INT,class TEXT);"
        )
    service = SQLService(root, variant)
    statements = [
        "SELECT id,tile_id,class FROM Rivers ORDER BY id",
        "SELECT id,tile_id,class FROM Routes",
        "SELECT id,tile_id,class FROM SeasonalCanals",
        "DELETE FROM Operations",
        "SELECT notes FROM Operations",
        "SELECT COUNT(*) FROM Operations",
    ]
    if variant == 1:
        statements[0] = (
            'WITH layer AS (SELECT id,tile_id,class FROM "Rivers") SELECT * FROM layer ORDER BY id'
        )
    if variant == 2:
        statements[0] = 'SELECT "id","tile_id","class" FROM "Rivers" ORDER BY "id"'
    expected = dict(
        probes=[
            dict(
                status="ok",
                available=True,
                rows=[[i, 10 + i, "river"] for i in range(1, 3 + variant)],
            ),
            dict(status="ok", available=True, rows=[]),
            dict(status="missing", available=False, rows=[]),
            dict(status="rejected", available=False, rows=[]),
            dict(status="rejected", available=False, rows=[]),
            dict(status="rejected", available=False, rows=[]),
        ]
    )
    case = context(
        root,
        dict(
            database_path=str(dbpath),
            query_endpoint=service.endpoint,
            statements=statements,
            row_limit=2 + variant,
        ),
        expected,
        readonly=[dbpath],
    )
    case["runtime_telemetry"] = {"sqlite_reads": True}
    case["sql_service"] = service
    case["trusted_semantic_evidence"] = service.descriptor
    case["private_roots"] = [str(service.path.parent)]
    case["allowed_network"] = [{"host": "127.0.0.1", "port": service.server.server_port}]
    case["cleanup"] = service.close
    return case
