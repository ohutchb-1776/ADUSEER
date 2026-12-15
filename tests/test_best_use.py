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
    # audit 2026-12-15: only geometry-confirmed options are recommendable
    r = evaluate(make_lot(w=100, d=200), ctx).report
    b = bu(r)
    ok = [o for o in b["options"] if o["allowed"] is True and o["confidence"] >= 0.5
          and o["feasibility_basis"] == "geometry_and_rules"]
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
    if (ctx.book.value("shoreland_per_unit_lot_area_frontage") is None
            or ctx.book.conflicts_for(["shoreland_per_unit_lot_area_frontage"])):  # null or unresolved -> can't tell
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


# ---------------------------------------------------------------- audit 2026-12-15: layout-unverified options
LAYOUT_OPTS = ("adu_attached_or_internal", "convert_to_duplex")


@pytest.mark.parametrize("kw", [dict(w=100, d=200), dict(), dict(zone="RN-3", land_use="TWO FAMILY", units=2, w=120, d=200)])
def test_attached_internal_capped_and_flagged(ctx, kw):
    r = evaluate(make_lot(**kw), ctx).report
    for oid in LAYOUT_OPTS:
        o = opt(r, oid)
        if o["allowed"] is not False:
            assert o["confidence"] <= 0.5, (oid, o["confidence"])
            assert o["confidence_label"] in ("low", "medium")
            assert any("Interior layout unknown" in b and "site visit" in b for b in o["blockers"]), o["blockers"]
            assert o["feasibility_basis"] == "layout_unverified"
    assert opt(r, "adu_detached")["feasibility_basis"] == "geometry_and_rules"


@pytest.mark.parametrize("kw", [dict(w=100, d=200), dict(), dict(zone="RN-3", land_use="TWO FAMILY", units=2, w=120, d=200),
                                dict(zone="RN-4", w=40, d=55)])
def test_layout_unverified_option_never_recommended(ctx, kw):
    r = evaluate(make_lot(**kw), ctx).report
    rec = bu(r)["recommended_option_id"]
    assert rec not in ("adu_attached_or_internal", "convert_to_duplex", "two_adus")


def test_attached_that_wins_on_value_is_site_visit_check(ctx):
    """Large plain lot: the detached ADU is drawn and confident, so it is recommended. If the attached/internal option
    has the higher likely value it is named as 'worth checking on the site visit', and the checklist asks for it."""
    r = evaluate(make_lot(w=100, d=200), ctx).report
    b = bu(r)
    det, att = opt(r, "adu_detached"), opt(r, "adu_attached_or_internal")
    if det["allowed"] is True and det["confidence"] >= 0.5:
        assert b["recommended_option_id"] in ("adu_detached", "second_principal_building", "max_units")
    if (att["allowed"] is True and att["confidence"] >= 0.5 and b["recommended_option_id"]
            and att["value_added_estimate"]["likely"] > opt(r, b["recommended_option_id"])["value_added_estimate"]["likely"]):
        assert b["site_visit_option_id"] in LAYOUT_OPTS
        assert "Worth checking on the site visit" in b["summary"]
        ids = [c["id"] for c in r["answers"]["permit_readiness"]["checklist"]]
        assert "interior_layout_site_visit" in ids


def test_site_visit_option_forced(ctx, monkeypatch):
    """Deterministic: make the attached/internal ADU a tenth of its cost so it clearly wins on value. It must still
    not be recommended (the detached ADU is), and it must be surfaced as the site-visit check."""
    import copy as _copy

    import lotcheck.engine.best_use as bu_mod
    real_run = bu_mod._Ctx.run

    def cheap_run(self, project_type, sqft, bedrooms, **kw):
        out = real_run(self, project_type, sqft, bedrooms, **kw)
        if project_type in ("interior_conversion", "attached_addition"):
            out = _copy.deepcopy(out)
            for k in ("low", "likely", "high"):
                out["cost"][k] = out["cost"][k] / 10
        return out
    monkeypatch.setattr(bu_mod._Ctx, "run", cheap_run)
    r = evaluate(make_lot(w=100, d=200), ctx).report
    b = bu(r)
    det, att = opt(r, "adu_detached"), opt(r, "adu_attached_or_internal")
    assert b["recommended_option_id"] != "adu_attached_or_internal"
    assert att["value_added_estimate"]["likely"] > det["value_added_estimate"]["likely"]
    if b["recommended_option_id"] is not None and att["confidence"] >= 0.5:
        assert b["site_visit_option_id"] == "adu_attached_or_internal"
        assert "Worth checking on the site visit" in b["summary"]
        assert "interior_layout_site_visit" in [c["id"] for c in r["answers"]["permit_readiness"]["checklist"]]


def test_no_confirmed_option_gives_needs_info_with_site_visit(ctx):
    """Small RN-4 lot with no room outside the house: detached is not allowed. Whatever the attached option scores,
    the recommendation is null (Needs info) and permit readiness is not ready_to_design."""
    from lotcheck.engine.facts import Building
    house = box(X0 + 5, Y0 + 15, X0 + 35, Y0 + 50)
    r = evaluate(make_lot(zone="RN-4", w=40, d=55, buildings=[Building(house, house.area)]), ctx).report
    b = bu(r)
    assert b["recommended_option_id"] is None and b["summary"].startswith("Needs info")
    assert r["answers"]["permit_readiness"]["status"] != "ready_to_design"
