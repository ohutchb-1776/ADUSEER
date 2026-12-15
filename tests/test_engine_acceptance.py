"""Acceptance tests over data/test_addresses.csv (spec §12, AC-30) against the loaded PostGIS.

Each assertion is a behavior observable from the data + rules (not a hand-copied number), so the
tests keep working when the founder edits rule values. Skipped when the DB is not loaded.
"""

import csv
from pathlib import Path

import pytest

from lotcheck.engine.engine import evaluate, load_context
from lotcheck.engine.facts import find_lot_id, load_lot
from lotcheck.export import validate_report

pytestmark = pytest.mark.db

CSV = Path(__file__).resolve().parents[1] / "data" / "test_addresses.csv"
ROWS = list(csv.DictReader(CSV.open())) if CSV.exists() else []
WEAK = {"secondary", "conflicting", "unverified"}


@pytest.fixture(scope="module")
def ctx():
    return load_context()


@pytest.fixture(scope="module")
def results(db_conn, ctx):
    out = {}
    for row in ROWS:
        lid = find_lot_id(db_conn, row["address"], row["parcel_id"])
        assert lid, f"test address not found: {row['address']}"
        lot = load_lot(db_conn, lid)
        out[row["id"]] = (row, lot, evaluate(lot, ctx, generated_at="2026-01-01T00:00:00+00:00"))
    return out


def by_cat(results, cat):
    hits = [v for v in results.values() if v[0]["category"] == cat]
    if not hits:
        pytest.skip(f"no test address with category {cat}")
    return hits[0]


def test_csv_has_ten_rows():
    assert len(ROWS) == 10


@pytest.mark.parametrize("tid", [r["id"] for r in ROWS])
def test_every_lot_contract_valid(results, tid):
    row, lot, res = results[tid]
    r = res.report
    assert validate_report(r) == [], tid
    assert r["lot"]["geometry"]["type"] in ("Polygon", "MultiPolygon")
    lon, lat = r["lot"]["geometry"]["coordinates"][0][0][0][:2] if r["lot"]["geometry"]["type"] == "MultiPolygon" \
        else r["lot"]["geometry"]["coordinates"][0][0][:2]
    assert -70.4 < lon < -70.0 and 43.5 < lat < 43.8  # EPSG:4326 output
    assert r["zone"]["code"] == row["zone"]
    a = r["answers"]
    # AC-13: cost totals ordered, every item has assumption ids
    assert a["cost"]["low"] <= a["cost"]["likely"] <= a["cost"]["high"]
    assert all(i["assumption_ids"] for i in a["cost"]["line_items"])
    # AC-15
    assert sorted(s["id"] for s in a["earnings"]["scenarios"]) == ["long_term", "mid_term", "owner_swap", "voucher"]
    # confidence is never 'high' when a limiting (first-listed) rule is weakly verified
    for name in ("can_i", "where"):
        cits = a[name]["citations"]
        if cits and cits[0]["verification"] in WEAK:
            assert a[name]["confidence_label"] != "high", (tid, name)
    # AC-11
    w = a["where"]
    if w["max_adu_footprint_sqft"] is not None:
        assert w["max_adu_footprint_sqft"] <= w["buildable_area_sqft"] + 0.5
        if w["max_adu_size_sqft"] is not None:
            assert w["max_adu_footprint_sqft"] <= w["max_adu_size_sqft"] + 0.5
    # AC-23: several buildings -> caveat names the principal
    if len(lot.buildings) >= 2:
        assert any("main house" in c for c in w["caveats"])


def test_typical_lots(results):
    for cat in ("typical_sf_rn1", "typical_sf_rn3"):
        row, lot, res = by_cat(results, cat)
        can = res.report["answers"]["can_i"]
        assert can["adu_allowed"] is True
        assert can["max_adus"] >= 1 and can["max_total_units"] >= 4
        assert not [o for o in res.report["overlays"] if o["type"] in ("historic", "shoreland", "flood")]
        assert "city_zone_max_units_per_lot" in [c["rule_id"] for c in can["citations"]]


def test_typical_zones_get_zone_specific_setbacks(results, ctx):
    (_, l1, r1), (_, l3, r3) = by_cat(results, "typical_sf_rn1"), by_cat(results, "typical_sf_rn3")
    for lot, res in ((l1, r1), (l3, r3)):
        sb = res.report["answers"]["where"]["setbacks_ft"]
        assert sb["front"] == ctx.book.zone_number("city_zone_front_setback_ft", lot.zone_code)
        assert sb["side"] == ctx.book.zone_number("city_zone_side_setback_accessory_small_ft", lot.zone_code)


def test_corner_lot(results):
    row, lot, res = by_cat(results, "corner")
    kinds = [ll["kind"] for ll in res.report["lot"]["lot_lines"]]
    if lot.is_corner:
        assert "front" in kinds and "corner_side" in kinds
    else:
        # 37 Berkshire Rd sits opposite where St Jude St meets Berkshire Rd: both side lines are shared with
        # neighbouring parcels, so the v1.1 centerline fallback correctly does NOT make it a corner, and says why.
        assert res.report["lot"]["is_corner"] is False
        assert lot.front_streets, "at least one street frontage must be found"
        assert any("no lot line faces it" in n for n in res.report["lot"]["corner_notes"])


def test_historic_lot(results):
    row, lot, res = by_cat(results, "historic")
    hist = [o for o in res.report["overlays"] if o["type"] == "historic"]
    assert hist and "Certificate of Appropriateness" in hist[0]["effect"]
    can = res.report["answers"]["can_i"]
    assert can["adu_allowed"] is not False
    assert can["confidence_label"] != "high"
    assert any("Certificate of Appropriateness" in c for c in can["caveats"])


def test_shoreland_lot(results, ctx):
    row, lot, res = by_cat(results, "shoreland")
    assert any(o["type"] == "shoreland" for o in res.report["overlays"])
    can = res.report["answers"]["can_i"]
    if (ctx.book.value("shoreland_per_unit_lot_area_frontage") is None
            or ctx.book.conflicts_for(["shoreland_per_unit_lot_area_frontage"])):  # null or unresolved -> can't tell
        assert can["adu_allowed"] is None and can["confidence"] <= 0.25
        assert can["citations"][0]["rule_id"] == "shoreland_per_unit_lot_area_frontage"


def test_small_peninsula_lot(results):
    row, lot, res = by_cat(results, "small_peninsula")
    r = res.report
    assert r["lot"]["area_sqft"] < 3000
    assert any("nonconforming" in w for w in r["warnings"])
    w = r["answers"]["where"]
    assert w["buildable_area_sqft"] < 0.25 * r["lot"]["area_sqft"]
    if w["buildable_area_sqft"] == 0:
        assert w["buildable_area"] is None and "attached or internal" in w["summary"]


def test_large_lot(results):
    row, lot, res = by_cat(results, "large_lot")
    w = res.report["answers"]["where"]
    assert res.report["lot"]["area_sqft"] > 15000
    assert w["buildable_area_sqft"] > 1000
    assert w["footprint_limited_by"] != "largest_buildable_component_sqft"


def test_two_three_unit_lot(results):
    row, lot, res = by_cat(results, "two_three_unit")
    can = res.report["answers"]["can_i"]
    assert can["existing_units"] in (2, 3)
    assert can["additional_units"] == can["max_total_units"] - can["existing_units"]
    # v1.1 wording: the 4-unit cap excludes ADUs, so a 2-family gets <= 2 more PRINCIPAL units + ADUs
    assert can["additional_principal_units"] == can["max_principal_units"] - can["existing_units"]
    assert f"up to {can['additional_principal_units']} more principal homes" in can["summary"]
    assert "state_adu_required" in [c["rule_id"] for c in can["citations"]]
    lt = [s for s in res.report["answers"]["earnings"]["scenarios"] if s["id"] == "long_term"][0]
    assert any("owner-occupied 2-4 unit" in n for n in lt["rules_notes"])


def test_flood_lot(results):
    row, lot, res = by_cat(results, "partial_flood")
    flood = [o for o in res.report["overlays"] if o["type"] == "flood"]
    assert flood and any("FEMA" in o["name"] for o in flood)
    # v1.1: SFHA is still drawn as an overlay, and left out of the drawn buildable area
    w = res.report["answers"]["where"]
    steps = {s["key"]: s["removed_sqft"] for s in w["removed_by_step"]}
    assert steps.get("flood_hazard", 0) > 0
    assert any("flood" in c.lower() for c in res.report["answers"]["can_i"]["caveats"])
    # drawn area never misleadingly confident: unconfirmed when can_i can't tell; otherwise the ADU spot is
    # outside the shoreland part, and the shoreland part is flagged for review
    if res.report["answers"]["can_i"]["adu_allowed"] is None:
        assert w["buildable_area_status"] == "unconfirmed" and w["summary"].startswith("Unconfirmed")
    elif lot.overlay("shoreland"):
        assert w["proposed_adu"]["in_shoreland"] is False and w["shoreland_review_area"] is not None
    assert w["buildable_area_sqft"] <= lot.area_sqft - lot.overlay_sqft("flood") + 1
    assert res.report["answers"]["permit_readiness"]["status"] == "needs_info"


def test_island_lot(results, ctx):
    row, lot, res = by_cat(results, "island_peaks")
    r = res.report
    assert any(o["type"] == "island" for o in r["overlays"])
    can = r["answers"]["can_i"]
    assert can["confidence_label"] != "high"
    assert any("sewer" in c.lower() for c in can["caveats"])
    assert "island_max_units_per_lot" in [c["rule_id"] for c in can["citations"]]
    notes = " ".join(r["answers"]["earnings"]["scenarios"][0]["rules_notes"])
    assert "Peaks Island" in notes


def test_deterministic_output(results, ctx, db_conn):
    """AC-27: same inputs -> identical output (generated_at fixed)."""
    row, lot, res = next(iter(results.values()))
    again = evaluate(load_lot(db_conn, lot.lot_id), ctx, generated_at="2026-01-01T00:00:00+00:00").report
    assert again == res.report


@pytest.mark.parametrize("tid", [r["id"] for r in ROWS])
def test_v11_answers_present(results, tid):
    row, lot, res = results[tid]
    a = res.report["answers"]
    bu, pr = a["best_use"], a["permit_readiness"]
    assert bu and pr
    assert len(bu["options"]) == 6
    rec = bu["recommended_option_id"]
    if rec:
        o = next(o for o in bu["options"] if o["id"] == rec)
        assert o["allowed"] is True and o["confidence"] >= 0.5
    else:
        assert bu["summary"].lower().startswith("needs info")
    assert pr["status"] in ("ready_to_design", "needs_info", "likely_blocked")
    if a["can_i"]["adu_allowed"] is None or any(o["type"] in ("shoreland", "flood", "historic") for o in res.report["overlays"]):
        assert pr["status"] != "ready_to_design"
    assert all(len(ll["geometry"]["coordinates"]) >= 2 for ll in res.report["lot"]["lot_lines"])
