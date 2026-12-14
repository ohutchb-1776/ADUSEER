"""Data-quality checks. Writes data/processed/qa_report.json and fails loudly on critical issues."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from .config import ANALYSIS_SRID, PROCESSED_DIR

log = logging.getLogger(__name__)

# raw table -> cleaned table (for before/after accounting)
LAYER_PAIRS = {
    "parcels": "parcels", "zoning": "zoning", "buildings": "buildings", "flood_sfha": None,
    "historic_districts": None, "address_points": "address_points", "streets": "streets",
    "soil_polygons": "soil_polygons", "impervious": "impervious", "shoreland": None,
}
GEOM_TABLES = ["parcels", "zoning", "row_parts", "buildings", "flood", "shoreland", "cfroz", "historic",
               "land_areas", "sewer_area", "water_area", "address_points", "streets", "impervious",
               "soil_polygons", "lot_buildings", "lot_edges"]

# Thresholds for critical failures (pipeline exits non-zero).
MAX_LOTS_WITHOUT_ZONE_PCT = 1.0
MIN_PARCEL_RETENTION_PCT = 98.0

# Rough EPSG:26856 extent of Portland incl. islands (ftUS); catches swapped axes / wrong SRID.
EXPECTED_EXTENT_26856 = {"xmin": 2.85e6, "xmax": 3.0e6, "ymin": 2.7e5, "ymax": 3.5e5}


def _one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()[0]


def _exists(conn, table: str) -> bool:
    return _one(conn, "SELECT to_regclass(%s) IS NOT NULL", table)


def run_qa(conn: psycopg.Connection, out_dir: Path = PROCESSED_DIR, load_report: list[dict] | None = None) -> dict:
    critical: list[str] = []
    warnings: list[str] = []
    layers = {}
    for raw_t, lc_t in LAYER_PAIRS.items():
        if not _exists(conn, f"raw.{raw_t}"):
            warnings.append(f"raw.{raw_t} missing")
            continue
        info = {
            "raw_rows": _one(conn, f"SELECT count(*) FROM raw.{raw_t}"),
            "raw_null_geometries": _one(conn, f"SELECT count(*) FROM raw.{raw_t} WHERE geom IS NULL"),
            "raw_invalid_geometries": _one(conn, f"SELECT count(*) FROM raw.{raw_t} WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)"),
        }
        if lc_t:
            info["clean_rows"] = _one(conn, f"SELECT count(*) FROM lc.{lc_t}")
            info["clean_invalid_geometries"] = _one(conn, f"SELECT count(*) FROM lc.{lc_t} WHERE NOT ST_IsValid(geom)")
        layers[raw_t] = info

    crs = {}
    for t in GEOM_TABLES:
        if not _exists(conn, f"lc.{t}"):
            critical.append(f"lc.{t} missing")
            continue
        srids = [r[0] for r in conn.execute(f"SELECT DISTINCT ST_SRID(geom) FROM lc.{t}").fetchall()]
        invalid = _one(conn, f"SELECT count(*) FROM lc.{t} WHERE NOT ST_IsValid(geom)")
        crs[t] = {"srids": srids, "invalid_after_repair": invalid}
        if srids and srids != [ANALYSIS_SRID]:
            critical.append(f"lc.{t} has SRID(s) {srids}, expected {ANALYSIS_SRID}")
        if invalid:
            critical.append(f"lc.{t} still has {invalid} invalid geometries after repair")

    ext = conn.execute("SELECT ST_XMin(e), ST_XMax(e), ST_YMin(e), ST_YMax(e) FROM (SELECT ST_Extent(geom) e FROM lc.parcels) s").fetchone()
    extent = dict(zip(["xmin", "xmax", "ymin", "ymax"], [float(v) for v in ext]))
    E = EXPECTED_EXTENT_26856
    if not (E["xmin"] <= extent["xmin"] and extent["xmax"] <= E["xmax"] and E["ymin"] <= extent["ymin"] and extent["ymax"] <= E["ymax"]):
        critical.append(f"parcel extent {extent} outside expected EPSG:26856 Portland extent {E}")

    raw_parcels = layers["parcels"]["raw_rows"]
    n_lots = _one(conn, "SELECT count(*) FROM lc.parcels")
    distinct_raw_ids = _one(conn, "SELECT count(DISTINCT props->>'IAS_PARCEL_ID') FROM raw.parcels WHERE geom IS NOT NULL")
    dup_ids = _one(conn, "SELECT count(*) FROM (SELECT props->>'IAS_PARCEL_ID' FROM raw.parcels GROUP BY 1 HAVING count(*) > 1) d")
    retention = 100.0 * n_lots / distinct_raw_ids if distinct_raw_ids else 0
    if retention < MIN_PARCEL_RETENTION_PCT:
        critical.append(f"only {retention:.1f}% of distinct parcel ids survived cleaning")

    facts_rows = _one(conn, "SELECT count(*) FROM lc.lot_facts")
    if facts_rows != n_lots:
        critical.append(f"lot_facts has {facts_rows} rows but parcels has {n_lots}")
    no_zone = _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE zone_code IS NULL")
    no_zone_pct = 100.0 * no_zone / max(n_lots, 1)
    if no_zone_pct > MAX_LOTS_WITHOUT_ZONE_PCT:
        critical.append(f"{no_zone_pct:.2f}% of lots have no zone (> {MAX_LOTS_WITHOUT_ZONE_PCT}%)")
    residential = "land_use IN ('SINGLE FAMILY','TWO FAMILY','THREE FAMILY','FOUR FAMILY','VACANT LAND','SEASONAL')"
    lots = {
        "raw_parcel_rows": raw_parcels,
        "distinct_parcel_ids": distinct_raw_ids,
        "duplicate_parcel_ids_in_source": dup_ids,
        "lots_after_dedupe": n_lots,
        "lot_facts_rows": facts_rows,
        "lots_without_zone": no_zone,
        "lots_without_zone_ids": [r[0] for r in conn.execute("SELECT lot_id FROM lc.lot_facts WHERE zone_code IS NULL ORDER BY 1 LIMIT 50")],
        "split_zoned_lots": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE split_zoned"),
        "null_addresses": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE address IS NULL"),
        "null_addresses_residential": _one(conn, f"SELECT count(*) FROM lc.lot_facts WHERE address IS NULL AND {residential}"),
        "multipart_lots": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE n_parts > 1"),
        "lots_without_street_frontage": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE frontage_ft = 0"),
        "lots_without_street_frontage_residential": _one(conn, f"SELECT count(*) FROM lc.lot_facts WHERE frontage_ft = 0 AND {residential}"),
        "corner_lots": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE is_corner"),
        "area_mismatch_gt15pct_vs_assessor": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE assessor_sqft > 0 AND abs(area_sqft - assessor_sqft) / assessor_sqft > 0.15"),
        "lots_with_bedrock_depth": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE depth_to_bedrock_in IS NOT NULL"),
        "island_lots": _one(conn, "SELECT count(*) FROM lc.lot_facts WHERE is_island"),
        "residential_lots": _one(conn, f"SELECT count(*) FROM lc.lot_facts WHERE {residential}"),
    }
    zone_codes = dict(conn.execute("SELECT zone_code, count(*) FROM lc.lot_facts GROUP BY 1 ORDER BY 2 DESC").fetchall())
    if "IR-3" in zone_codes:
        warnings.append("zoning layer still contains IR-3 (not in the 2026 code; see rules conflict conf_island_ir3)")
    if lots["null_addresses_residential"]:
        warnings.append(f"{lots['null_addresses_residential']} residential lots have no address")
    if not _one(conn, "SELECT count(*) FROM lc.shoreland WHERE kind = 'resource_protection'"):
        warnings.append("no Resource Protection polygons found in the shoreland overlay layer")
    warnings.append("Shoreland structure setback uses no high-water-line layer (none in data/raw); the engine uses SSURGO water polygons + island coastlines as a shoreline proxy.")
    warnings.append("PWD wastewater service area covers only part of the mainland: it is used as a sewer signal on islands only; mainland lots are assumed sewered.")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "analysis_srid": ANALYSIS_SRID,
        "status": "FAIL" if critical else "PASS",
        "critical": critical,
        "warnings": warnings,
        "load": load_report or [],
        "layers": layers,
        "crs_and_validity": crs,
        "parcel_extent_26856": extent,
        "lots": lots,
        "zone_counts": zone_codes,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "qa_report.json").write_text(json.dumps(report, indent=2, default=str))
    log.info("QA %s: %d critical, %d warnings -> %s", report["status"], len(critical), len(warnings), out_dir / "qa_report.json")
    return report
