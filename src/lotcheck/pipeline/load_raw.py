"""Stage 1: copy data/raw files into the `raw` schema, untouched.

Each GeoJSON layer becomes raw.<table>(fid int, props jsonb, geom geometry(Geometry, 4326)).
Geometry is parsed by PostGIS (ST_GeomFromGeoJSON) so no GDAL install is needed. Nothing is
repaired or reprojected here; stage 2 (sql/10_layers.sql) does that and the QA step compares
counts and validity before/after.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import psycopg

from .config import RAW_DIR, RAW_LAYERS, RAW_TABLES, RawLayer

log = logging.getLogger(__name__)


def _load_geojson(conn: psycopg.Connection, layer: RawLayer, raw_dir: Path, schema: str = "raw") -> dict:
    path = raw_dir / layer.path
    if not path.exists():
        if layer.required:
            raise FileNotFoundError(f"required raw layer missing: {path}")
        log.warning("optional layer missing, skipped: %s", path)
        return {"table": layer.table, "path": layer.path, "loaded": False, "rows": 0}
    with path.open() as fh:
        fc = json.load(fh)
    feats = fc.get("features", [])
    crs = (fc.get("crs") or {}).get("properties", {}).get("name")
    if crs and "4326" not in crs and "CRS84" not in crs:
        raise ValueError(f"{path}: unexpected CRS {crs}; raw layers must be EPSG:4326")
    t = f"{schema}.{layer.table}"
    conn.execute(f"DROP TABLE IF EXISTS {t}")
    conn.execute(f"CREATE TABLE {t} (fid int PRIMARY KEY, props jsonb, geojson text)")
    null_geoms = 0
    with conn.cursor().copy(f"COPY {t} (fid, props, geojson) FROM STDIN") as cp:
        for i, f in enumerate(feats):
            g = f.get("geometry")
            if not g:
                null_geoms += 1
            cp.write_row((i, json.dumps(f.get("properties") or {}), json.dumps(g) if g else None))
    if layer.has_geometry:
        conn.execute(f"ALTER TABLE {t} ADD COLUMN geom geometry(Geometry, 4326)")
        conn.execute(f"UPDATE {t} SET geom = ST_SetSRID(ST_GeomFromGeoJSON(geojson), 4326) WHERE geojson IS NOT NULL")
    conn.execute(f"ALTER TABLE {t} DROP COLUMN geojson")
    log.info("raw.%s: %d rows (%d null geometries)", layer.table, len(feats), null_geoms)
    return {"table": layer.table, "path": layer.path, "loaded": True, "rows": len(feats),
            "null_geometries": null_geoms if layer.has_geometry else None}


def _load_json_table(conn: psycopg.Connection, table: str, rel: str, raw_dir: Path, schema: str = "raw") -> dict:
    path = raw_dir / rel
    if not path.exists():
        raise FileNotFoundError(f"required raw table missing: {path}")
    rows = json.loads(path.read_text())
    t = f"{schema}.{table}"
    conn.execute(f"DROP TABLE IF EXISTS {t}")
    conn.execute(f"CREATE TABLE {t} (fid int PRIMARY KEY, props jsonb)")
    with conn.cursor().copy(f"COPY {t} (fid, props) FROM STDIN") as cp:
        for i, r in enumerate(rows):
            cp.write_row((i, json.dumps(r)))
    log.info("raw.%s: %d rows", table, len(rows))
    return {"table": table, "path": rel, "loaded": True, "rows": len(rows)}


def load_raw(conn: psycopg.Connection, raw_dir: Path = RAW_DIR, schema: str = "raw",
             layers: list[RawLayer] | None = None, tables: dict[str, str] | None = None) -> list[dict]:
    """Load every raw layer/table into `schema` (default `raw`). Tests pass a scratch schema and
    their own (tiny) layer list."""
    if not schema.isidentifier():
        raise ValueError(f"bad schema name {schema!r}")
    conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    conn.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    report = [_load_geojson(conn, layer, raw_dir, schema) for layer in (RAW_LAYERS if layers is None else layers)]
    report += [_load_json_table(conn, t, rel, raw_dir, schema) for t, rel in (RAW_TABLES if tables is None else tables).items()]
    conn.commit()
    return report
