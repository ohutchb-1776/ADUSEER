"""Tests for the Lot Check Portland cost + income model (lotcheck.costmodel)."""

from __future__ import annotations

import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from lotcheck.costmodel import (
    CostInputs,
    amortized_monthly_payment,
    estimate_cost,
    estimate_earnings,
    ledge_tier,
    load_assumptions,
    payback_years,
    run,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
YAML_PATH = REPO_ROOT / "config" / "cost_assumptions.yaml"
SCENARIO_IDS = {"long_term", "mid_term", "voucher", "owner_swap"}


@pytest.fixture(scope="module")
def A():
    return load_assumptions()


def base(**kw) -> CostInputs:
    params = dict(adu_sqft=600, bedrooms=1)
    params.update(kw)
    return CostInputs(**params)


# --------------------------------------------------------------------------- YAML schema


def test_yaml_loads_and_every_assumption_is_sourced():
    raw = yaml.safe_load(YAML_PATH.read_text())
    assert "assumptions" in raw and len(raw["assumptions"]) > 30
    ids = [a["id"] for a in raw["assumptions"]]
    assert len(ids) == len(set(ids)), "assumption ids must be unique"
    for a in raw["assumptions"]:
        for field in ("id", "unit", "source", "as_of", "verification", "notes"):
            assert field in a, f"{a.get('id')} missing {field}"
        assert "value" in a, f"{a['id']} missing value"
        assert a["verification"] in {"primary", "secondary", "estimate"}, a["id"]
        assert a["source"].get("title"), f"{a['id']} source needs a title"
        if a["verification"] != "estimate":
            assert a["source"].get("url"), f"{a['id']} is {a['verification']} but has no URL"
        else:
            assert len(str(a["notes"]).strip()) > 20, f"{a['id']} estimate must explain reasoning"


def test_yaml_ranges_are_ordered(A):
    for a in A.assumptions:
        lo, li, hi = a.triple()
        if lo is None:
            continue
        assert lo <= li <= hi, a.id


def test_loader_rejects_unsourced_assumption(tmp_path):
    bad = {
        "meta": {"version": 1},
        "assumptions": [
            {
                "id": "x",
                "value": 1,
                "unit": "usd",
                "source": {"title": "somewhere", "url": None},
                "as_of": "2026-01-01",
                "verification": "primary",
                "notes": "n",
            }
        ],
    }
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(Exception):
        load_assumptions(p)


def test_loader_rejects_unordered_range(tmp_path):
    bad = {
        "meta": {"version": 1},
        "assumptions": [
            {
                "id": "x",
                "value": {"low": 5, "likely": 3, "high": 9},
                "unit": "usd",
                "source": {"title": "t", "url": None},
                "as_of": "2026-01-01",
                "verification": "estimate",
                "notes": "an estimate with a long enough explanation",
            }
        ],
    }
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(bad))
    with pytest.raises(Exception):
        load_assumptions(p)


# --------------------------------------------------------------------------- ledge


@pytest.mark.parametrize(
    "depth,tier",
    [(None, "unknown"), (0, "high"), (20, "high"), (39.9, "high"), (40, "moderate"),
     (60, "moderate"), (71.9, "moderate"), (72, "low"), (200, "low")],
)
def test_ledge_tiers(A, depth, tier):
    assert ledge_tier(depth, A) == tier


def _item(cost, name_prefix):
    matches = [li for li in cost["line_items"] if li["name"].lower().startswith(name_prefix)]
    assert matches, f"no line item starting with {name_prefix!r}"
    return matches[0]


def test_ledge_cost_increases_with_risk(A):
    lows = _item(estimate_cost(base(depth_to_bedrock_in=120), A), "ledge")
    mod = _item(estimate_cost(base(depth_to_bedrock_in=55), A), "ledge")
    high = _item(estimate_cost(base(depth_to_bedrock_in=20), A), "ledge")
    for k in ("low", "likely", "high"):
        assert lows[k] <= mod[k] <= high[k]
    assert lows["likely"] < high["likely"]


def test_ledge_output_block(A):
    c = estimate_cost(base(depth_to_bedrock_in=30), A)
    assert c["ledge"] == {"risk": "high", "depth_to_bedrock_in": 30, "source": "SSURGO"}
    u = estimate_cost(base(depth_to_bedrock_in=None), A)
    assert u["ledge"]["risk"] == "unknown" and u["ledge"]["depth_to_bedrock_in"] is None
    assert any("ledge" in c.lower() or "bedrock" in c.lower() for c in u["caveats"])


def test_slab_reduces_ledge_cost_on_shallow_bedrock(A):
    fw = _item(estimate_cost(base(depth_to_bedrock_in=30, foundation="frost_wall"), A), "ledge")
    sl = _item(estimate_cost(base(depth_to_bedrock_in=30, foundation="slab"), A), "ledge")
    assert sl["likely"] < fw["likely"]


def test_unknown_ledge_lowers_confidence(A):
    known = estimate_cost(base(depth_to_bedrock_in=120), A)
    unknown = estimate_cost(base(depth_to_bedrock_in=None), A)
    assert unknown["confidence"] < known["confidence"]


# --------------------------------------------------------------------------- crane / access


def test_crane_penalty_for_modular(A):
    ok = estimate_cost(base(build_type="modular", crane_ok=True), A)
    blocked = estimate_cost(base(build_type="modular", crane_ok=False), A)
    assert blocked["likely"] > ok["likely"]
    assert blocked["access"]["crane_ok"] is False
    assert blocked["access"]["note"]
    assert blocked["build_type"] in {"site_built", "modular"}


def test_crane_blocked_picks_cheaper_option(A):
    blocked = estimate_cost(base(build_type="modular", crane_ok=False), A)
    site = estimate_cost(base(build_type="site_built", crane_ok=False), A)
    # Result is never worse than falling back to site-built.
    assert blocked["likely"] <= site["likely"]
    if blocked["build_type"] == "site_built":
        assert "fall" in blocked["access"]["note"].lower()
    else:
        assert any(li["name"].lower().startswith("crane") and li["likely"] > 0 for li in blocked["line_items"])


def test_side_yard_clearance_infers_crane(A):
    narrow = estimate_cost(base(build_type="modular", side_yard_clearance_ft=5), A)
    wide = estimate_cost(base(build_type="modular", side_yard_clearance_ft=20), A)
    assert narrow["access"]["crane_ok"] is False
    assert wide["access"]["crane_ok"] is True
    assert narrow["likely"] > wide["likely"]


def test_unknown_crane_access_widens_high_only(A):
    ok = estimate_cost(base(build_type="modular", crane_ok=True), A)
    unk = estimate_cost(base(build_type="modular", crane_ok=None), A)
    assert unk["access"]["crane_ok"] is None
    assert unk["low"] == ok["low"]
    assert unk["high"] > ok["high"]


def test_site_built_ignores_crane(A):
    a = estimate_cost(base(build_type="site_built", crane_ok=True), A)
    b = estimate_cost(base(build_type="site_built", crane_ok=False), A)
    assert a["likely"] == b["likely"]


def test_modular_cheaper_than_site_built_when_crane_ok(A):
    m = estimate_cost(base(build_type="modular", crane_ok=True), A)
    s = estimate_cost(base(build_type="site_built"), A)
    assert m["likely"] < s["likely"]


# --------------------------------------------------------------------------- monotonicity + invariants


@pytest.mark.parametrize("build_type", ["site_built", "modular"])
def test_bigger_adu_costs_more(A, build_type):
    totals = [estimate_cost(base(adu_sqft=s, build_type=build_type, crane_ok=True), A) for s in (300, 500, 700, 900, 1100)]
    for k in ("low", "likely", "high"):
        vals = [t[k] for t in totals]
        assert vals == sorted(vals) and len(set(vals)) == len(vals), (k, vals)


GRID = list(itertools.product(
    [400, 800],
    [0, 1, 2],
    ["site_built", "modular"],
    ["frost_wall", "slab"],
    [None, 20, 55, 120],
    [None, True, False],
    ["cash", "heloc", "renovation_loan"],
))


@pytest.mark.parametrize("sqft,beds,bt,fd,depth,crane,fin", GRID[::7])
def test_low_likely_high_invariants(A, sqft, beds, bt, fd, depth, crane, fin):
    inp = CostInputs(adu_sqft=sqft, bedrooms=beds, build_type=bt, foundation=fd,
                     depth_to_bedrock_in=depth, crane_ok=crane, financing=fin)
    cost = estimate_cost(inp, A)
    assert 0 <= cost["low"] <= cost["likely"] <= cost["high"]
    for li in cost["line_items"]:
        assert 0 <= li["low"] <= li["likely"] <= li["high"], li
    assert abs(sum(li["likely"] for li in cost["line_items"]) - cost["likely"]) <= len(cost["line_items"])
    earn = estimate_earnings(inp, cost=cost, assumptions=A)
    for s in earn["scenarios"]:
        r = s["annual_net_cash_flow_range"]
        assert r["low"] <= r["likely"] <= r["high"], s["id"]
        assert r["likely"] == s["annual_net_cash_flow"]


# --------------------------------------------------------------------------- financing + payback math


def test_payback_math():
    assert payback_years(300_000, 20_000) == pytest.approx(15.0)
    assert payback_years(100_000, 0) is None
    assert payback_years(100_000, -5_000) is None


def test_amortization_known_value():
    assert amortized_monthly_payment(100_000, 0.06, 30) == pytest.approx(599.55, abs=0.01)
    assert amortized_monthly_payment(120_000, 0.0, 10) == pytest.approx(1000.0)
    assert amortized_monthly_payment(0, 0.08, 20) == 0


def test_scenario_payback_consistent_with_noi(A):
    inp = base(depth_to_bedrock_in=120)
    cost = estimate_cost(inp, A)
    earn = estimate_earnings(inp, cost=cost, assumptions=A)
    for s in earn["scenarios"]:
        noi = s["annual_noi"]
        invested = s["project_cost"]
        if noi > 0:
            assert s["payback_years"] == pytest.approx(invested / noi, rel=1e-3, abs=0.06)
        else:
            assert s["payback_years"] is None


def test_financing_reduces_cash_flow_not_payback(A):
    cash = run(base(financing="cash"), assumptions=A)["earnings"]
    heloc = run(base(financing="heloc"), assumptions=A)["earnings"]
    c = {s["id"]: s for s in cash["scenarios"]}
    h = {s["id"]: s for s in heloc["scenarios"]}
    assert h["long_term"]["annual_net_cash_flow"] < c["long_term"]["annual_net_cash_flow"]
    assert h["long_term"]["annual_debt_service"] > 0 and c["long_term"]["annual_debt_service"] == 0
    assert h["long_term"]["payback_years"] == c["long_term"]["payback_years"]


def test_ten_year_view(A):
    earn = run(base(), assumptions=A)["earnings"]
    for s in earn["scenarios"]:
        tv = s["ten_year"]
        assert [y["year"] for y in tv] == list(range(0, 11))
        running = 0
        for y in tv:
            running += y["net_cash_flow"]
            assert y["cumulative"] == pytest.approx(running, abs=11)
    cash_lt = next(s for s in earn["scenarios"] if s["id"] == "long_term")
    assert cash_lt["ten_year"][0]["net_cash_flow"] < 0  # cash buyer pays up front


# --------------------------------------------------------------------------- scenarios


def test_mid_term_rent_above_long_term(A):
    earn = run(base(), assumptions=A)["earnings"]
    s = {x["id"]: x for x in earn["scenarios"]}
    assert s["mid_term"]["monthly_income"] > s["long_term"]["monthly_income"]


def test_rent_increases_with_bedrooms(A):
    incomes = [
        {x["id"]: x for x in run(base(bedrooms=b), assumptions=A)["earnings"]["scenarios"]}["long_term"]["monthly_income"]
        for b in (0, 1, 2)
    ]
    assert incomes == sorted(incomes) and len(set(incomes)) == 3


def test_owner_swap_uses_main_house_rent(A):
    earn = run(base(main_house_rent=4000), assumptions=A)["earnings"]
    swap = next(s for s in earn["scenarios"] if s["id"] == "owner_swap")
    assert swap["monthly_income"] == 4000
    earn3 = run(base(main_house_bedrooms=3), assumptions=A)["earnings"]
    earn4 = run(base(main_house_bedrooms=4), assumptions=A)["earnings"]
    s3 = next(s for s in earn3["scenarios"] if s["id"] == "owner_swap")
    s4 = next(s for s in earn4["scenarios"] if s["id"] == "owner_swap")
    assert s4["monthly_income"] > s3["monthly_income"]


def test_voucher_scenario_flagged_unverified(A):
    earn = run(base(), assumptions=A)["earnings"]
    v = next(s for s in earn["scenarios"] if s["id"] == "voucher")
    assert any("payment standard" in n.lower() for n in v["rules_notes"] + earn["caveats"])


# --------------------------------------------------------------------------- contract shape + rules notes


def test_contract_shape(A):
    out = run(base(depth_to_bedrock_in=30), assumptions=A)
    cost, earn = out["cost"], out["earnings"]
    for k in ("summary", "low", "likely", "high", "build_type", "ledge", "access", "line_items",
              "confidence", "confidence_label", "citations", "caveats"):
        assert k in cost, k
    for k in ("summary", "scenarios", "confidence", "confidence_label", "caveats"):
        assert k in earn, k
    assert {s["id"] for s in earn["scenarios"]} == SCENARIO_IDS
    for s in earn["scenarios"]:
        for k in ("id", "label", "monthly_income", "annual_net_cash_flow", "payback_years", "rules_notes", "citations"):
            assert k in s, k
    ids = {a.id for a in A.assumptions}
    for li in cost["line_items"]:
        assert set(li) >= {"name", "low", "likely", "high", "assumption_ids"}
        assert li["assumption_ids"] and set(li["assumption_ids"]) <= ids, li
    for c in cost["citations"] + [c for s in earn["scenarios"] for c in s["citations"]]:
        assert set(c) >= {"rule_id", "code_section", "source_url", "verification"}
        assert c["rule_id"] in ids
    for block in (cost, earn):
        conf = block["confidence"]
        assert 0 <= conf <= 1
        expected = "high" if conf >= 0.75 else "medium" if conf >= 0.5 else "low"
        assert block["confidence_label"] == expected
    json.dumps(out)  # serialisable


def test_rules_notes_passthrough_list(A):
    notes = ["STR rule note from engine", "Rent control note from engine"]
    earn = run(base(), assumptions=A, rules_notes=notes)["earnings"]
    for s in earn["scenarios"]:
        for n in notes:
            assert n in s["rules_notes"]


def test_rules_notes_passthrough_by_scenario(A):
    earn = run(base(), assumptions=A, rules_notes={"mid_term": ["30-day minimum applies"]})["earnings"]
    s = {x["id"]: x for x in earn["scenarios"]}
    assert "30-day minimum applies" in s["mid_term"]["rules_notes"]
    assert "30-day minimum applies" not in s["long_term"]["rules_notes"]


def test_input_validation():
    with pytest.raises(Exception):
        CostInputs(adu_sqft=-5, bedrooms=1)
    with pytest.raises(Exception):
        CostInputs(adu_sqft=600, bedrooms=5)
    with pytest.raises(Exception):
        CostInputs(adu_sqft=600, bedrooms=1, build_type="tiny_house")


# --------------------------------------------------------------------------- CLI


def test_cli_prints_json():
    proc = subprocess.run(
        [sys.executable, "-m", "lotcheck.costmodel", "--sqft", "600", "--bedrooms", "1",
         "--depth-to-bedrock-in", "30"],
        capture_output=True, text=True, check=True, cwd=REPO_ROOT,
    )
    out = json.loads(proc.stdout)
    assert out["cost"]["ledge"]["risk"] == "high"
    assert {s["id"] for s in out["earnings"]["scenarios"]} == SCENARIO_IDS


# --------------------------------------------------------------------------- v1.1 recalibration + project types


def test_regression_typical_600sqft_detached_1br_in_maine_builder_range(A):
    """Recalibration (2026-12-15): Maine builder guides put ADUs at ~$150k-$400k total. A typical
    600 sq ft detached 1BR on a low-ledge, crane-accessible lot should land ~$180k-$330k likely."""
    for bt in ("site_built", "modular"):
        c = estimate_cost(base(build_type=bt, depth_to_bedrock_in=100, crane_ok=True), A)
        assert 180_000 <= c["likely"] <= 330_000, (bt, c["likely"])
        assert c["low"] >= 120_000 and c["high"] <= 500_000, (bt, c["low"], c["high"])


def test_modular_650_matches_vendor_all_in_range(A):
    c = estimate_cost(base(adu_sqft=650, build_type="modular", depth_to_bedrock_in=100, crane_ok=True), A)
    assert 220_000 <= c["likely"] <= 290_000  # vendor-reported $234k-$270k all-in (search summary)


@pytest.mark.parametrize("pt", ["interior_conversion", "attached_addition", "duplex_conversion", "new_principal"])
def test_project_types_produce_ordered_costs(A, pt):
    c = estimate_cost(base(project_type=pt, depth_to_bedrock_in=100), A)
    assert c["low"] <= c["likely"] <= c["high"]
    assert c["project_type"] == pt
    assert all(i["assumption_ids"] for i in c["line_items"])


def test_interior_conversion_cheaper_than_detached_and_no_foundation(A):
    det = estimate_cost(base(depth_to_bedrock_in=30), A)
    conv = estimate_cost(base(project_type="interior_conversion", depth_to_bedrock_in=30), A)
    assert conv["likely"] < det["likely"]
    names = " ".join(i["name"] for i in conv["line_items"])
    assert "Foundation" not in names and "Ledge" not in names and "Sewer lateral" not in names


def test_duplex_conversion_adds_fire_separation(A):
    conv = estimate_cost(base(project_type="interior_conversion"), A)
    dup = estimate_cost(base(project_type="duplex_conversion"), A)
    assert dup["likely"] > conv["likely"]
    assert any("duplex_fire_separation" in i["assumption_ids"] for i in dup["line_items"])


def test_multi_unit_building_scales_cost_and_income(A):
    one = run(base(project_type="new_principal", adu_sqft=900, bedrooms=2), A)
    two = run(base(project_type="new_principal", adu_sqft=900, bedrooms=2, units=2), A)
    assert one["cost"]["likely"] < two["cost"]["likely"] < 2 * one["cost"]["likely"]
    lt = lambda r: [s for s in r["earnings"]["scenarios"] if s["id"] == "long_term"][0]
    assert lt(two)["monthly_income"] == 2 * lt(one)["monthly_income"]


def test_site_premiums_are_labelled_line_items(A):
    plain = estimate_cost(base(depth_to_bedrock_in=100), A)
    isl = estimate_cost(base(depth_to_bedrock_in=100, island=True, island_septic=True, island_well=True), A)
    ids = {a for i in isl["line_items"] for a in i["assumption_ids"]}
    assert {"island_barge_logistics", "island_septic_system", "island_well"} <= ids
    assert "sewer_lateral" not in ids and "water_service" not in ids
    assert isl["likely"] > plain["likely"]
    hist = estimate_cost(base(depth_to_bedrock_in=100, historic=True), A)
    flood = estimate_cost(base(depth_to_bedrock_in=100, flood_zone_build=True), A)
    assert hist["likely"] > plain["likely"] and flood["likely"] > hist["likely"]
    for aid in ("island_barge_logistics", "island_septic_system", "island_well", "historic_review_premium",
                "flood_construction_premium"):
        assert A.get(aid).verification == "estimate"


def test_utility_run_beyond_included_adds_trench_cost(A):
    short = estimate_cost(base(utility_run_ft=20), A)
    none_ = estimate_cost(base(), A)
    long_ = estimate_cost(base(utility_run_ft=120), A)
    assert short["likely"] == none_["likely"]
    trench = [i for i in long_["line_items"] if "utility_trench_per_ft" in i["assumption_ids"]]
    assert trench and trench[0]["likely"] == pytest.approx(90 * A.scalar("utility_trench_per_ft"), abs=1)
    assert long_["likely"] > short["likely"]


def test_cap_rate_assumption_present(A):
    lo, li, hi = A.get("cap_rate_small_residential").triple()
    assert 0.03 < lo <= li <= hi < 0.1
