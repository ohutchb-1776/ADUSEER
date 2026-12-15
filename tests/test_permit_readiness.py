"""answers.permit_readiness (CONTRACT v1.1) on synthetic lots. No database."""

import copy

import pytest

from lotcheck.engine.engine import evaluate
from lotcheck.engine.facts import OverlayHit
from lotcheck.export import validate_report
from test_engine_rules import ctx, ctx_with, make_lot, rules_dict  # noqa: F401 (fixtures)


def pr(report):
    return report["answers"]["permit_readiness"]


def types(report):
    return [r["type"] for r in pr(report)["reviews_triggered"]]


def check(report, cid):
    return next(c for c in pr(report)["checklist"] if c["id"] == cid)


def test_plain_large_lot_is_ready_to_design(ctx):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    p = pr(r)
    assert validate_report(r) == []
    if r["answers"]["best_use"]["recommended_option_id"]:
        assert p["status"] == "ready_to_design"
    steps = " ".join(s["step"] for s in p["permit_path"])
    assert "Pre-application" in steps and "Building permit" in steps and "Certificate of occupancy" in steps
    assert all("(estimate)" in s["typical_duration"] for s in p["permit_path"])
    assert "planning_board" not in types(r) and "historic_coa" not in types(r)
    assert check(r, "boundary_survey")["status"] == "needed"
    assert check(r, "principal_gfa")["status"] == "needed"  # AC-38 (v1.1 decision): never a status gap
    assert check(r, "principal_gfa")["source"] in ("owner", "builder")
    spec_min = {"zone_confirmed", "overlays_checked", "buildable_area", "principal_gfa", "existing_units",
                "street_access", "sewer_available", "water_service", "ledge", "crane_access", "boundary_survey",
                "site_plan_preliminary", "floor_plans_elevations", "owner_authorization", "planning_board_not_required"}
    ids = [c["id"] for c in p["checklist"]]
    assert spec_min <= set(ids) and len(ids) == len(set(ids))
    oo = check(r, "owner_occupancy")
    assert oo["status"] == "have" and "Not required" in oo["note"]
    assert oo["citation"]["rule_id"] == "state_adu_no_owner_occupancy"
    f = p["fees_estimate"]
    assert f and f["low"] <= f["likely"] <= f["high"] and "permit_fee_per_1000" in f["assumption_ids"]
    assert p["site_plan_pdf"] is None  # filled in by the export step


def test_historic_lot_needs_coa_step(ctx):
    lot = make_lot(w=100, d=200)
    lot.overlays = [OverlayHit("historic_district", "West End", lot.area_sqft, lot.geom)]
    r = evaluate(lot, ctx).report
    assert "historic_coa" in types(r)
    assert any("Certificate of Appropriateness" in s["step"] for s in pr(r)["permit_path"])
    assert pr(r)["status"] == "needs_info"


def test_shoreland_and_flood_are_needs_info(ctx):
    lot = make_lot(w=100, d=200)
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom),
                    OverlayHit("flood", "AE", 0.2 * lot.area_sqft, lot.geom.buffer(-40))]
    r = evaluate(lot, ctx).report
    assert {"shoreland", "flood"} <= set(types(r))
    assert pr(r)["status"] == "needs_info" and pr(r)["confidence"] < 0.5


def test_island_without_sewer_lists_septic(ctx):
    lot = make_lot(zone="IR-2", is_island=True, land_area="Peaks Island", in_pwd_sewer_area=False, w=100, d=200)
    r = evaluate(lot, ctx).report
    p = pr(r)
    assert p["status"] == "needs_info"
    assert any("site evaluator" in s["who"] or "Septic" in s["step"] for s in p["permit_path"])
    assert check(r, "septic_design")["status"] == "needed" and check(r, "sewer_available")["status"] == "unknown"


def test_condo_is_blocked_or_needs_info(ctx):
    r = evaluate(make_lot(land_use="CONDOMINIUMS"), ctx).report
    assert pr(r)["status"] == "likely_blocked"  # spec FR-G1: any checklist blocker
    assert check(r, "condo_association_approval")["status"] == "blocker"


def test_no_adu_type_possible_is_likely_blocked(ctx, rules_dict):
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "city_adu_allowed_lots":
            rule["value"] = False
    r = evaluate(make_lot(zone="RN-3", land_use="FOUR FAMILY", units=4), ctx_with(ctx, rd)).report
    assert r["answers"]["can_i"]["adu_allowed"] is False
    assert pr(r)["status"] == "likely_blocked"


def test_planning_board_never_a_review_but_checklist_says_not_required(ctx, rules_dict):
    # spec FR-G4: planning_board is never emitted; the checklist carries the state rule and its effective date
    rd = copy.deepcopy(rules_dict)
    for rule in rd["rules"]:
        if rule["id"] == "state_no_planning_board_adu":
            rule["effective_date"] = "2099-01-01"
    r = evaluate(make_lot(w=100, d=200), ctx_with(ctx, rd), generated_at="2026-12-15T00:00:00+00:00").report
    assert "planning_board" not in types(r)
    assert "after the report date" in check(r, "planning_board_not_required")["note"]
    r2 = evaluate(make_lot(w=100, d=200), ctx, generated_at="2026-12-15T00:00:00+00:00").report
    pb = check(r2, "planning_board_not_required")
    assert "planning_board" not in types(r2)
    assert pb["status"] == "have" and pb["citation"]["rule_id"] == "state_no_planning_board_adu"


def test_sprinkler_review_follows_recommended_option(ctx):
    r = evaluate(make_lot(zone="RN-3", land_use="TWO FAMILY", units=2, w=100, d=200), ctx).report
    rec = r["answers"]["best_use"]["recommended_option_id"]
    opt = next((o for o in r["answers"]["best_use"]["options"] if o["id"] == rec), None)
    assert ("sprinkler" in types(r)) == bool(opt and "sprinkler" in opt["reviews_triggered"])
