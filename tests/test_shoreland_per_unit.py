"""Shoreland per-unit lot area rule (spec EC-3, AC-19, AC-04), filled from secondary sources in the audit
(2026-12-15). No database needed."""

import copy

from lotcheck.engine.engine import evaluate
from lotcheck.engine.facts import OverlayHit
from test_engine_rules import ctx, ctx_with, make_lot, rules_dict  # noqa: F401 (fixtures)

RID = "shoreland_per_unit_lot_area_frontage"


def _all_shoreland(**kw):
    lot = make_lot(**kw)
    lot.overlays = [OverlayHit("shoreland", "Shoreland Zone", lot.area_sqft, lot.geom)]
    return lot


def _resolved(rules_dict):
    """Copy of the rules with the per-unit conflict marked resolved (as if the city confirmed the DEP minimums)."""
    rd = copy.deepcopy(rules_dict)
    rd["conflicts"] = [c for c in rd["conflicts"] if RID not in (c.get("rule_ids") or [])]
    return rd


def test_rule_is_filled_secondary_not_invented(ctx):
    r = ctx.book.get(RID)
    assert r.verification == "secondary"
    assert r.value["tidal"]["lot_area_sqft_per_unit"] > 0
    assert "secondary" in r.raw["notes"].lower()


def test_small_shoreland_lot_with_open_conflict_is_cant_tell_and_names_both_values(ctx):
    can = evaluate(_all_shoreland(), ctx).report["answers"]["can_i"]  # 80 x 125 = 10,000 sq ft
    assert can["adu_allowed"] is None and can["confidence"] <= 0.25 and can["confidence_label"] == "low"
    assert can["citations"][0]["rule_id"] == RID
    txt = " ".join(can["caveats"])
    tid = ctx.book.value(RID)["tidal"]["lot_area_sqft_per_unit"]
    assert f"{tid:,.0f} sq ft" in txt and "no per-unit standard" in txt  # AC-04: both sides of the conflict


def test_ac19_small_shoreland_lot_is_not_allowed_once_rule_confirmed(ctx, rules_dict):
    c2 = ctx_with(ctx, _resolved(rules_dict))
    can = evaluate(_all_shoreland(), c2).report["answers"]["can_i"]
    assert can["adu_allowed"] is False
    assert can["citations"][0]["rule_id"] == RID
    assert "shoreland" in can["summary"].lower() and "not allowed" in can["summary"]


def test_large_shoreland_lot_passes_area_check(ctx, rules_dict):
    c2 = ctx_with(ctx, _resolved(rules_dict))
    non = ctx.book.value(RID)["non_tidal"]["lot_area_sqft_per_unit"]
    side = (2 * non + 1000) ** 0.5
    can = evaluate(_all_shoreland(w=side, d=side), c2).report["answers"]["can_i"]
    assert can["adu_allowed"] is True
    assert can["confidence"] <= 0.74
    assert any("frontage per unit was not checked" in c for c in can["caveats"])


def test_between_tidal_and_non_tidal_is_cant_tell(ctx, rules_dict):
    c2 = ctx_with(ctx, _resolved(rules_dict))
    v = ctx.book.value(RID)
    area = 2 * (v["tidal"]["lot_area_sqft_per_unit"] + v["non_tidal"]["lot_area_sqft_per_unit"]) / 2
    can = evaluate(_all_shoreland(w=area ** 0.5, d=area ** 0.5), c2).report["answers"]["can_i"]
    assert can["adu_allowed"] is None
