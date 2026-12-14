"""Pipeline tests: config/SQL sanity (no DB) and PostGIS behavior on tiny synthetic fixtures (db)."""

import csv
import json
from pathlib import Path

import pytest

from lotcheck.pipeline.config import ANALYSIS_SRID, RAW_DIR, RAW_LAYERS, RAW_TABLES, SQL_DIR, RawLayer
from lotcheck.pipeline.load_raw import load_raw

REPO = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ no database needed

def test_analysis_crs_is_maine_west_ftus():
    assert ANALYSIS_SRID == 26856


def test_sql_uses_only_the_analysis_srid():
    for f in SQL_DIR.glob("*.sql"):
        text = f.read_text()
        assert "26847" not in text, f
        assert str(ANALYSIS_SRID) in text or "lc.clean_" in text


def test_required_raw_files_exist():
    missing = [l.path for l in RAW_LAYERS if l.required and not (RAW_DIR / l.path).exists()]
    missing += [p for p in RAW_TABLES.values() if not (RAW_DIR / p).exists()]
    assert not missing, missing


# ------------------------------------------------------------------ synthetic fixture loaded into a scratch schema

BOWTIE = {"type": "Polygon", "coordinates": [[[-70.26, 43.66], [-70.259, 43.661], [-70.259, 43.66], [-70.26, 43.661], [-70.26, 43.66]]]}
SQUARE = {"type": "Polygon", "coordinates": [[[-70.26, 43.66], [-70.2595, 43.66], [-70.2595, 43.6605], [-70.26, 43.6605], [-70.26, 43.66]]]}


@pytest.fixture()
def fixture_dir(tmp_path):
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"IAS_PARCEL_ID": "001  A001001", "SQFT": "1,234"}, "geometry": SQUARE},
        {"type": "Feature", "properties": {"IAS_PARCEL_ID": "001  A001002", "SQFT": "None"}, "geometry": BOWTIE},
        {"type": "Feature", "properties": {"IAS_PARCEL_ID": "001  A001003"}, "geometry": None},
    ]}
    (tmp_path / "parcels.geojson").write_text(json.dumps(fc))
    (tmp_path / "tab.json").write_text(json.dumps([{"mukey": "1", "brockdepmin": "50"}]))
    return tmp_path


@pytest.mark.db
def test_load_raw_counts_and_null_geometries(db_conn, fixture_dir):
    rep = load_raw(db_conn, fixture_dir, schema="test_raw",
                   layers=[RawLayer("parcels", "parcels.geojson")], tables={"tab": "tab.json"})
    try:
        assert rep[0]["rows"] == 3 and rep[0]["null_geometries"] == 1
        assert db_conn.execute("SELECT count(*) FROM test_raw.parcels WHERE geom IS NULL").fetchone()[0] == 1
        assert db_conn.execute("SELECT count(*) FROM test_raw.parcels WHERE NOT ST_IsValid(geom)").fetchone()[0] == 1
        assert db_conn.execute("SELECT DISTINCT ST_SRID(geom) FROM test_raw.parcels WHERE geom IS NOT NULL").fetchone()[0] == 4326
        # clean_poly repairs the bowtie into a valid MultiPolygon in the analysis CRS
        row = db_conn.execute(
            "SELECT ST_IsValid(g), GeometryType(g), ST_SRID(g), ST_Area(g) FROM "
            "(SELECT lc.clean_poly(geom) g FROM test_raw.parcels WHERE props->>'IAS_PARCEL_ID' = '001  A001002') s").fetchone()
        assert row[0] is True and row[1] == "MULTIPOLYGON" and row[2] == ANALYSIS_SRID and row[3] > 0
        # square of 0.0005 deg lon x 0.0005 deg lat at 43.66N ~ 132 ft x 182 ft (US survey ft)
        area = db_conn.execute("SELECT ST_Area(lc.clean_poly(geom)) FROM test_raw.parcels "
                               "WHERE props->>'IAS_PARCEL_ID' = '001  A001001'").fetchone()[0]
        assert 20_000 < area < 28_000
    finally:
        db_conn.execute("DROP SCHEMA test_raw CASCADE")
        db_conn.commit()


@pytest.mark.db
def test_to_num_parses_assessor_strings(db_conn):
    vals = db_conn.execute("SELECT lc.to_num(' 159,000 '), lc.to_num('None'), lc.to_num(''), lc.to_num('1.5')").fetchone()
    assert [None if v is None else float(v) for v in vals] == [159000.0, None, None, 1.5]


# ------------------------------------------------------------------ the loaded database

@pytest.mark.db
def test_all_lc_geometries_in_analysis_crs_and_valid(db_conn):
    tables = [r[0] for r in db_conn.execute(
        "SELECT f_table_name FROM geometry_columns WHERE f_table_schema = 'lc'")]
    assert "parcels" in tables
    for t in tables:
        srids = {r[0] for r in db_conn.execute(f"SELECT DISTINCT ST_SRID(geom) FROM lc.{t}")}
        assert srids <= {ANALYSIS_SRID}, (t, srids)
        bad = db_conn.execute(f"SELECT count(*) FROM lc.{t} WHERE NOT ST_IsValid(geom)").fetchone()[0]
        assert bad == 0, t


@pytest.mark.db
def test_every_lot_has_facts_and_gist_indexes(db_conn):
    n_p, n_f = db_conn.execute("SELECT (SELECT count(*) FROM lc.parcels), (SELECT count(*) FROM lc.lot_facts)").fetchone()
    assert n_p == n_f > 20000
    idx = {r[0] for r in db_conn.execute(
        "SELECT tablename FROM pg_indexes WHERE schemaname = 'lc' AND indexdef ILIKE '%USING gist%'")}
    assert {"parcels", "zoning", "buildings", "flood", "shoreland", "streets", "soil_polygons"} <= idx


@pytest.mark.db
def test_test_addresses_join_to_expected_zone_and_overlays(db_conn):
    rows = list(csv.DictReader((REPO / "data" / "test_addresses.csv").open()))
    for r in rows:
        f = db_conn.execute(
            "SELECT zone_code, overlays, is_island, area_sqft FROM lc.lot_facts "
            "WHERE regexp_replace(parcel_id, '\\s+', ' ', 'g') = %s", (" ".join(r["parcel_id"].split()),)).fetchone()
        assert f is not None, r["address"]
        zone, overlays, island, area = f
        assert zone == r["zone"], r["address"]
        types = {o["type"] for o in overlays}
        if r["category"] == "historic":
            assert "historic_district" in types
        if r["category"] == "shoreland":
            assert "shoreland" in types
        if r["category"] == "partial_flood":
            assert "flood" in types
        if r["category"] == "island_peaks":
            assert island
        if r["category"] == "small_peninsula":
            assert area < 3000


@pytest.mark.db
def test_split_zoned_lots_recorded(db_conn):
    n, bad = db_conn.execute(
        "SELECT count(*) FILTER (WHERE split_zoned), count(*) FILTER (WHERE split_zoned AND jsonb_array_length(zones) < 2) "
        "FROM lc.lot_facts").fetchone()
    assert n > 0 and bad == 0


@pytest.mark.db
def test_qa_report_written_and_passing():
    rep = json.loads((REPO / "data" / "processed" / "qa_report.json").read_text())
    assert rep["status"] == "PASS", rep["critical"]
    assert rep["analysis_srid"] == ANALYSIS_SRID
    for k in ("lots_without_zone", "duplicate_parcel_ids_in_source", "null_addresses"):
        assert k in rep["lots"]
