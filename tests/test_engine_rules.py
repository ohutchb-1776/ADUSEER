"""Rules engine behavior on synthetic lots with the real rules YAML and edited copies of it.

Covers spec AC-02 (secondary -> 0.50 medium), AC-03 (null rule -> unknown), AC-04 (conflict -> low),
AC-05 (typical RN lot), AC-11, AC-15/16, AC-18, AC-17, AC-20 and 'no hard-coded rule values'.
No database needed.
"""

import copy

import pytest
import yaml
from shapely.geometry import LineString, box

from lotcheck.engine.engine import EngineContext, evaluate, load_context
from lotcheck.engine.facts import Building, LotFacts, OverlayHit
from lotcheck.engine.geometry import Edge
from lotcheck.engine.rules import RULES_PATH, RuleBook, Tracker, confidence_label
from lotcheck.export import validate_report

X0, Y0 = 2_930_000.0, 300_000.0  # somewhere in Portland, EPSG:26856 ft


@pytest.fixture(scope="module")
def ctx() -> EngineContext:
    return load_context()


@pytest.fixture(scope="module")
def rules_dict() -> dict:
    return yaml.safe_load(RULES_PATH.read_text())


def ctx_with(ctx: EngineContext, rules: dict) -> EngineContext:
    return EngineContext(book=RuleBook.from_dict(rules), planning=ctx.planning, assumptions=ctx.assumptions,
                         data_versions=ctx.data_versions)


def make_lot(zone="RN-1", w=80.0, d=125.0, land_use="SINGLE FAMILY", units=1, house=True, **kw) -> LotFacts:
    geom = box(X0, Y0, X0 + w, Y0 + d)
    edges = [Edge(LineString([(X0, Y0), (X0 + w, Y0)]), True, "TEST ST"),
             Edge(LineString([(X0 + w, Y0), (X0 + w, Y0 + d)])),
             Edge(LineString([(X0 + w, Y0 + d), (X0, Y0 + d)])),
             Edge(LineString([(X0, Y0 + d), (X0, Y0)]))]
    bldgs = [Building(box(X0 + 20, Y0 + 25, X0 + 55, Y0 + 55), 35 * 30)] if house else []
    base = dict(lot_id="test-1", address="10 TEST ST", geom=geom, area_sqft=geom.area, zone_code=zone,
                assessor_sqft=geom.area, land_use=land_use, living_units=units, stories=2.0, frontage_ft=w,
                edges=edges, buildings=bldgs, land_area="Mainland", in_pwd_water_area=True, lon=-70.3, lat=43.67,
                front_streets=[{"street": "TEST ST", "frontage_ft": w}])
    base.update(kw)
    return LotFacts(**base)


def test_rule_value_resolution(ctx):
    b = ctx.book
    assert b.zone_number("city_zone_min_lot_area_sqft", "RN-1") == b.value("city_zone_min_lot_area_sqft")["RN-1"]
    assert b.zone_number("city_zone_front_setback_ft", "RN-3") == b.value("city_zone_front_setback_ft")["RN-3"]["base"]
    ir2 = b.value("city_zone_rear_setback_accessory_small_ft")["IR-2"]
    assert b.zone_number("city_zone_rear_setback_accessory_small_ft", "IR-2", "small_island_lot") == ir2["small_island_lot"]
    assert b.zone_number("city_zone_front_setback_ft", "B-1") is None  # build-to zone: not a number
    assert b.zone_number("does_not_exist", "RN-1") is None


def test_ac05_typical_rn_lot(ctx):
    r = evaluate(make_lot(), ctx).report
    can = r["answers"]["can_i"]
    assert can["adu_allowed"] is True
    assert can["max_adus"] >= 1
    floor = ctx.book.value("state_min_units_per_lot")["growth_area_or_public_water_and_sewer"]
    assert can["max_total_units"] >= floor
    ids = [c["rule_id"] for c in can["citations"]]
    assert "city_adu_max_count" in ids and "state_adu_required" in ids
    assert validate_report(r) == []


def test_ac02_secondary_limiting_rule_gives_medium(ctx, rules_dict):
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] in ("city_adu_allowed_lots", "city_adu_max_count"):
            rule["verification"] = "secondary"
    r = evaluate(make_lot(), ctx_with(ctx, rd)).report
    can = r["answers"]["can_i"]
    assert can["confidence"] == 0.5
    assert can["confidence_label"] == "medium"


def test_ac03_null_limiting_rule_is_unknown(ctx, rules_dict):
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "city_adu_max_count":
            rule["value"] = None
    r = evaluate(make_lot(), ctx_with(ctx, rd)).report
    can = r["answers"]["can_i"]
    assert can["max_adus"] is None or can["max_adus"] == ctx.book.value("state_adu_required")
    assert can["confidence"] <= 0.25 and can["confidence_label"] == "low"
    assert "city_adu_max_count" in [c["rule_id"] for c in can["citations"]]


def test_ac04_conflicting_rule_caps_label_low(ctx, rules_dict):
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "city_adu_max_count":
            rule["verification"] = "primary_text"
    rd["conflicts"].append({"id": "conf_test", "rule_ids": ["city_adu_max_count"],
                            "description": "Test: source A says 2, source B says 1.", "resolution": "Unresolved."})
    r = evaluate(make_lot(), ctx_with(ctx, rd)).report
    can = r["answers"]["can_i"]
    assert can["confidence_label"] == "low"
    assert any("conf_test" in c for c in can["caveats"])


def test_rule_values_are_read_from_yaml_not_code(ctx, rules_dict):
    """Changing a setback in the YAML changes the buildable area (nothing hard-coded)."""
    base = evaluate(make_lot(house=False), ctx).report["answers"]["where"]
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "city_zone_side_setback_accessory_small_ft":
            rule["value"]["RN-1"] = 15
    alt = evaluate(make_lot(house=False), ctx_with(ctx, rd)).report["answers"]["where"]
    assert alt["setbacks_ft"]["side"] == 15
    assert alt["buildable_area_sqft"] < base["buildable_area_sqft"]


def test_never_high_when_limiting_rule_unverified(ctx):
    t = Tracker(ctx.book)
    t.use("city_adu_separation_from_principal", True, planning_default=True)
    t.use("city_adu_max_count", True)
    assert t.confidence(1.0) <= 0.25
    for verification, conf in [("unverified", 0.25), ("secondary", 0.5), ("conflicting", 0.35)]:
        assert confidence_label(conf) != "high", verification


def test_ac11_footprint_bounded(ctx):
    w = evaluate(make_lot(w=100, d=200), ctx).report["answers"]["where"]
    bounds = [w["buildable_area_sqft"]] + [v for v in (w["max_adu_size_sqft"],) if v is not None]
    assert w["max_adu_footprint_sqft"] <= min(bounds) + 0.5


def test_ac15_ac16_earnings_scenarios(ctx):
    e = evaluate(make_lot(), ctx).report["answers"]["earnings"]
    ids = [s["id"] for s in e["scenarios"]]
    assert sorted(ids) == ["long_term", "mid_term", "owner_swap", "voucher"]
    assert "str" not in ids
    for s in e["scenarios"]:
        assert s["rules_notes"] and s["citations"]
    all_notes = " ".join(e["scenarios"][0]["rules_notes"])
    assert "Short-term rentals" in all_notes and "Ch. 6" in all_notes


def test_ac18_historic_overlay(ctx):
    lot = make_lot()
    lot.overlays = [OverlayHit("historic_district", "West End", lot.area_sqft, lot.geom)]
    r = evaluate(lot, ctx).report
    hist = [o for o in r["overlays"] if o["type"] == "historic"]
    assert hist and "Certificate of Appropriateness" in hist[0]["effect"]
    assert r["answers"]["can_i"]["adu_allowed"] is not False
    assert r["answers"]["can_i"]["confidence_label"] != "high"


def test_ac17_island_without_sewer(ctx):
    lot = make_lot(zone="IR-2", is_island=True, land_area="Peaks Island", in_pwd_sewer_area=False)
    r = evaluate(lot, ctx).report
    assert any(o["type"] == "island" for o in r["overlays"])
    can = r["answers"]["can_i"]
    assert any("septic" in c.lower() for c in can["caveats"])
    assert can["confidence_label"] != "high"
    island_cap = ctx.book.value("island_max_units_per_lot")
    assert can["max_total_units"] == island_cap + can["max_adus"]


def test_shoreland_null_rule_cant_tell(ctx):
    lot = make_lot()
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom)]
    can = evaluate(lot, ctx).report["answers"]["can_i"]
    if (ctx.book.value("shoreland_per_unit_lot_area_frontage") is None
            or ctx.book.conflicts_for(["shoreland_per_unit_lot_area_frontage"])):  # null or unresolved -> can't tell
        assert can["adu_allowed"] is None
        assert "can't tell" in can["summary"].lower()
        assert can["confidence"] <= 0.25


def test_ac20_nonconforming_small_lot(ctx):
    lot = make_lot(zone="RN-4", w=25, d=40, house=False)
    r = evaluate(lot, ctx).report
    assert any("nonconforming" in w for w in r["warnings"])
    assert "state_adu_nonconforming_lot" in [c["rule_id"] for c in r["answers"]["can_i"]["citations"]]


def test_condo_is_cant_tell(ctx):
    r = evaluate(make_lot(land_use="CONDOMINIUMS"), ctx).report
    can = r["answers"]["can_i"]
    assert can["adu_allowed"] is None and "association" in can["summary"]


def test_report_language_and_disclaimer(ctx):
    r = evaluate(make_lot(), ctx).report
    assert r["disclaimer"].startswith("Estimate only.")
    text = str(r["answers"]).lower()
    assert "guaranteed" not in text and "approved" not in text.replace("approval", "")
