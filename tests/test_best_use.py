"""answers.best_use (CONTRACT v1.1) on synthetic lots with the real rules YAML and edited copies. No database."""

import copy

import pytest
from shapely.geometry import box

from lotcheck.engine.engine import evaluate
from lotcheck.engine.facts import OverlayHit
from lotcheck.export import validate_report
from test_engine_rules import X0, Y0, ctx, ctx_with, make_lot, rules_dict  # noqa: F401 (fixtures)

IDS = ["adu_detached", "adu_attached_or_internal", "two_adus", "convert_to_duplex", "second_principal_building", "max_units"]


def bu(report):
    return report["answers"]["best_use"]


def opt(report, oid):
    return next(o for o in bu(report)["options"] if o["id"] == oid)


def test_all_contract_options_present_and_valid(ctx):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    assert [o["id"] for o in bu(r)["options"]] == IDS
    assert validate_report(r) == []
    for o in bu(r)["options"]:
        if o["est_cost"]:
            assert o["est_cost"]["low"] <= o["est_cost"]["likely"] <= o["est_cost"]["high"]
        if o["allowed"] is False:
            assert o["blockers"], o["id"]


def test_value_added_is_income_cap_minus_cost(ctx):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    o = opt(r, "adu_detached")
    lt = next(s for s in r["answers"]["earnings"]["scenarios"] if s["id"] == "long_term")
    cap = ctx.assumptions.scalar("cap_rate_small_residential")
    assert o["value_added_estimate"]["likely"] == pytest.approx(lt["annual_noi"] / cap - r["answers"]["cost"]["likely"], abs=2)
    assert o["value_added_estimate"]["low"] <= o["value_added_estimate"]["likely"] <= o["value_added_estimate"]["high"]


def test_recommendation_is_best_allowed_confident_option(ctx):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    b = bu(r)
    ok = [o for o in b["options"] if o["allowed"] is True and o["confidence"] >= 0.5]
    if ok:
        best = max(ok, key=lambda o: o["value_added_estimate"]["likely"])
        assert b["recommended_option_id"] == best["id"]
        assert b["summary"].startswith("Best use")
    else:
        assert b["recommended_option_id"] is None and "needs info" in b["summary"].lower()


def test_needs_info_when_nothing_confident(ctx):
    lot = make_lot()
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom)]
    r = evaluate(lot, ctx).report
    if ctx.book.value("shoreland_per_unit_lot_area_frontage") is None:
        assert bu(r)["recommended_option_id"] is None
        assert bu(r)["summary"].lower().startswith("needs info")
        assert all(o["allowed"] is not True for o in bu(r)["options"] if o["id"].startswith("adu"))


@pytest.mark.parametrize("zone", ["RN-5", "RN-6", "TOD-1", "B-2"])
def test_never_recommend_disallowed_dwelling_types(ctx, zone):
    r = evaluate(make_lot(zone=zone, w=100, d=200), ctx).report
    permitted = ctx.book.zone_raw("city_zone_permitted_dwelling_types", zone)
    if not str(permitted.get("single", "")).startswith("P"):
        assert opt(r, "second_principal_building")["allowed"] is False
    if not str(permitted.get("two", "")).startswith("P"):
        assert opt(r, "convert_to_duplex")["allowed"] is False
    rec = bu(r)["recommended_option_id"]
    if rec:
        assert opt(r, rec)["allowed"] is True and opt(r, rec)["confidence"] >= 0.5
    # can_i is capped below 0.5 in zones without new 1-4 family, so nothing reaches the recommendation bar
    if not (str(permitted.get("single", "")).startswith("P") or str(permitted.get("two", "")).startswith("P")):
        assert rec is None


def test_two_family_unit_cap_counts(ctx):
    """Existing 2-family in RN-3: at most cap-2 more principal units; duplex conversion does not apply."""
    r = evaluate(make_lot(zone="RN-3", land_use="TWO FAMILY", units=2, w=120, d=200), ctx).report
    cap = ctx.book.zone_number("city_zone_max_units_per_lot", "RN-3")
    assert r["answers"]["can_i"]["additional_principal_units"] == cap - 2
    assert opt(r, "convert_to_duplex")["allowed"] is False
    mu = opt(r, "max_units")
    if mu["allowed"]:
        assert mu["units_added"] <= (cap - 2) + r["answers"]["can_i"]["max_adus"]


def test_attached_adu_on_two_family_triggers_sprinkler(ctx):
    r = evaluate(make_lot(zone="RN-3", land_use="TWO FAMILY", units=2), ctx).report
    att = opt(r, "adu_attached_or_internal")
    thr = ctx.book.value("state_adu_sprinklers")["required_if_structure_units_gt"]
    assert 3 > thr and "sprinkler" in att["reviews_triggered"]
    single = opt(evaluate(make_lot(), ctx).report, "adu_attached_or_internal")
    assert "sprinkler" not in single["reviews_triggered"]


def test_unit_cap_from_yaml_not_code(ctx, rules_dict):
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "city_zone_max_units_per_lot":
            rule["value"]["RN-1"] = 2
    r = evaluate(make_lot(w=100, d=200), ctx_with(ctx, rd)).report
    assert r["answers"]["can_i"]["additional_principal_units"] == 1
    assert opt(r, "max_units")["allowed"] is False  # one more principal unit = same as second principal building


def test_no_room_outside_prices_interior_conversion_only(ctx):
    from lotcheck.engine.facts import Building
    house = box(X0 + 5, Y0 + 15, X0 + 35, Y0 + 50)
    r = evaluate(make_lot(zone="RN-4", w=40, d=55, buildings=[Building(house, house.area)]), ctx).report
    assert r["answers"]["where"]["buildable_area_sqft"] == 0
    assert opt(r, "adu_detached")["allowed"] is False
    att = opt(r, "adu_attached_or_internal")
    assert att["confidence"] < 0.5 and "interior conversion" in " ".join(att["notes"])


def test_vacant_lot_has_no_attached_option(ctx):
    r = evaluate(make_lot(land_use="VACANT LAND", units=0, house=False), ctx).report
    assert opt(r, "adu_attached_or_internal")["allowed"] is False


def test_summary_counts_allowed_options_and_low_conf_when_none(ctx):
    # spec FR-F7
    from lotcheck.engine.engine import evaluate as ev
    r = ev(make_lot(w=100, d=200), ctx).report
    bu = r["answers"]["best_use"]
    n = sum(1 for o in bu["options"] if o["allowed"] is True)
    if bu["recommended_option_id"]:
        assert f"{n} of 6 options are allowed" in bu["summary"]
    lot = make_lot(w=100, d=200)
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom)]
    r2 = ev(lot, ctx).report
    if r2["answers"]["best_use"]["recommended_option_id"] is None:
        assert r2["answers"]["best_use"]["confidence"] <= 0.25
