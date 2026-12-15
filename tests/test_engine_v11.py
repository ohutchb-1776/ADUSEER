"""Engine v1.1 fixes on synthetic geometry: flood/shoreland areas left out of the drawn buildable area,
'unconfirmed' status, proposed ADU placement near the house, centerline corner fallback, unit-cap wording."""

import pytest
from shapely.geometry import LineString, box

from lotcheck.engine.engine import evaluate
from lotcheck.engine.facts import OverlayHit
from lotcheck.engine.geometry import Edge, centerline_fronts, corner_from_fronts, place_adu
from test_engine_rules import X0, Y0, ctx, make_lot  # noqa: F401 (fixtures)


def where(r):
    return r["answers"]["where"]


def test_flood_area_is_subtracted_from_drawn_area(ctx):
    base = evaluate(make_lot(w=100, d=200), ctx).report
    lot = make_lot(w=100, d=200)
    flood = box(X0, Y0 + 120, X0 + 100, Y0 + 200)
    lot.overlays = [OverlayHit("flood", "AE", flood.area, flood)]
    r = evaluate(lot, ctx).report
    steps = {s["key"]: s["removed_sqft"] for s in where(r)["removed_by_step"]}
    assert steps.get("flood_hazard", 0) > 0
    assert where(r)["buildable_area_sqft"] < where(base)["buildable_area_sqft"]
    assert any(o["type"] == "flood" for o in r["overlays"])  # still drawn as an overlay


def test_partial_shoreland_is_flagged_not_subtracted_and_adu_placed_outside(ctx):
    """Validation fix 2: the shoreland part is marked 'needs shoreland review', not subtracted; when the ADU spot
    is outside it, the unresolved shoreland per-unit rule does not make can_i 'can't tell'."""
    base = evaluate(make_lot(w=100, d=250), ctx).report
    lot = make_lot(w=100, d=250)
    shore = box(X0, Y0 + 200, X0 + 100, Y0 + 250)
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", shore.area, shore)]
    r = evaluate(lot, ctx).report
    w = where(r)
    assert "shoreland_unconfirmed" not in [s["key"] for s in w["removed_by_step"]]
    assert w["buildable_area_sqft"] == where(base)["buildable_area_sqft"]
    assert w["shoreland_review_area"] is not None and w["shoreland_review_sqft"] > 0
    assert w["proposed_adu"]["in_shoreland"] is False
    can = r["answers"]["can_i"]
    assert can["adu_allowed"] is True and can["confidence_label"] != "high"
    assert any("shoreland" in c.lower() for c in can["caveats"])


def test_all_shoreland_lot_stays_cant_tell_and_unconfirmed(ctx):
    lot = make_lot(w=100, d=200)
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom)]
    r = evaluate(lot, ctx).report
    if (ctx.book.value("shoreland_per_unit_lot_area_frontage") is None
            or ctx.book.conflicts_for(["shoreland_per_unit_lot_area_frontage"])):  # null or unresolved -> can't tell
        assert r["answers"]["can_i"]["adu_allowed"] is None
        w = where(r)
        assert w["buildable_area_status"] == "unconfirmed"
        assert w["summary"].startswith("Unconfirmed") and w["confidence"] <= 0.25


def test_odd_assessor_class_with_living_units_is_residential(ctx):
    r = evaluate(make_lot(land_use="BENEVOLENT & CHARITABLE", units=2), ctx).report
    can = r["answers"]["can_i"]
    assert can["adu_allowed"] is True and can["principal_structure"] == "two"
    assert any("living unit" in c for c in can["caveats"]) and can["confidence_label"] != "high"
    r2 = evaluate(make_lot(land_use="RETAIL SERVICES", units=0), ctx).report
    assert r2["answers"]["can_i"]["adu_allowed"] is None


def test_proposed_adu_is_close_to_house_and_behind_it(ctx):
    r = evaluate(make_lot(w=100, d=250), ctx).report
    p = where(r)["proposed_adu"]
    assert p is not None and p["behind_house"]
    sep = ctx.plan("planning_min_building_separation_ft")
    assert sep <= p["distance_to_house_ft"] <= sep + 10  # as close as the separation allows
    assert p["utility_run_ft"] == p["distance_to_house_ft"]
    trench = [i for i in r["answers"]["cost"]["line_items"] if "utility_trench_per_ft" in i["assumption_ids"]]
    assert not trench  # short run: covered by the base utility items


def test_place_adu_prefers_spot_nearest_house():
    buildable = box(0, 60, 100, 200)
    house = box(30, 20, 70, 50)
    front = LineString([(0, 0), (100, 0)])
    p = place_adu(buildable, house, front, 600)
    assert p is not None and p.footprint_sqft == pytest.approx(600, rel=0.01)
    assert p.distance_to_house_ft <= 12 and p.behind_house


def test_lot_lines_have_geometry(ctx):
    r = evaluate(make_lot(), ctx).report
    ll = r["lot"]["lot_lines"]
    assert all(x["geometry"]["type"] == "LineString" for x in ll)
    assert any(x["is_street"] for x in ll)


def test_centerline_fallback_makes_corner():
    lot = box(0, 0, 80, 100)
    edges = [Edge(LineString([(0, 0), (80, 0)]), True, "MAIN ST"), Edge(LineString([(80, 0), (80, 100)])),
             Edge(LineString([(80, 100), (0, 100)])), Edge(LineString([(0, 100), (0, 0)]))]
    streets = [("MAIN ST", LineString([(-50, -25), (200, -25)])), ("SIDE ST", LineString([(-25, -50), (-25, 200)]))]
    neighbors = LineString([(80, 0), (80, 100), (0, 100)])  # east and north lines shared with neighbours
    edges, notes = centerline_fronts(lot, edges, streets, neighbors)
    west = edges[3]
    assert west.is_front and west.street == "SIDE ST" and west.front_source == "centerline"
    assert corner_from_fronts(edges)


def test_centerline_fallback_rejects_shared_lines():
    """A street beyond a neighbour's lot (T-intersection opposite the lot) must not make a corner."""
    lot = box(0, 0, 80, 100)
    edges = [Edge(LineString([(0, 0), (80, 0)]), True, "MAIN ST"), Edge(LineString([(80, 0), (80, 100)])),
             Edge(LineString([(80, 100), (0, 100)])), Edge(LineString([(0, 100), (0, 0)]))]
    streets = [("MAIN ST", LineString([(-50, -25), (200, -25)])), ("SIDE ST", LineString([(-30, -25), (-30, -200)]))]
    neighbors = LineString([(80, 0), (80, 100), (0, 100), (0, 0)])
    edges, notes = centerline_fronts(lot, edges, streets, neighbors)
    assert not any(e.front_source for e in edges) and not corner_from_fronts(edges)
    assert notes and "Side St" in notes[0]


def test_two_family_unit_wording(ctx):
    r = evaluate(make_lot(zone="RN-3", land_use="TWO FAMILY", units=2), ctx).report
    can = r["answers"]["can_i"]
    cap = ctx.book.zone_number("city_zone_max_units_per_lot", "RN-3")
    assert can["additional_principal_units"] == cap - 2
    assert can["additional_units"] == can["additional_principal_units"] + can["additional_adus"]
    assert f"up to {int(cap - 2)} more principal homes" in can["summary"]
    assert "ADUs are not counted" in can["summary"]
