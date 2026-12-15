"""Cost and income model for a detached ADU in Portland, Maine.

Every number comes from config/cost_assumptions.yaml (see assumptions.py). Outputs match the
`answers.cost` and `answers.earnings` shapes in CONTRACT.md, plus a few extra keys
(ranges, NOI, debt service, ten-year view) that the web app may ignore.

Conventions
- "low/likely/high" on costs mean cheap / likely / expensive.
- For cash flow, the "low" case is pessimistic: low rent, high vacancy, high costs.
- Payback is unlevered: (project cost) / (annual net operating income). Financing changes the
  annual net cash flow (after debt service), not the payback.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .assumptions import AssumptionSet, load_assumptions

CASES = ("low", "likely", "high")
OPPOSITE = {"low": "high", "likely": "likely", "high": "low"}
BEDROOM_KEY = {0: "studio", 1: "1br", 2: "2br"}
SCENARIO_LABELS = {
    "long_term": "Long-term rental (12-month lease, unfurnished)",
    "mid_term": "Mid-term furnished rental (30+ day stays)",
    "voucher": "Housing Choice Voucher tenant (Section 8)",
    "owner_swap": "Owner moves into the ADU and rents the main house",
}


PROJECT_LABELS = {
    "detached_adu": "detached ADU",
    "interior_conversion": "interior-conversion ADU",
    "attached_addition": "attached-addition ADU",
    "duplex_conversion": "duplex conversion (new principal unit inside the house)",
    "new_principal": "new principal dwelling",
}
NEW_BUILDING = ("detached_adu", "new_principal")


class CostInputs(BaseModel):
    adu_sqft: float = Field(gt=0, le=3000)
    # v1.1 project types (best_use options). detached_adu is the v1 model, unchanged.
    project_type: Literal["detached_adu", "interior_conversion", "attached_addition", "duplex_conversion",
                          "new_principal"] = "detached_adu"
    units: int = Field(default=1, ge=1, le=4)  # units in one new building (new_principal only)
    utility_run_ft: float | None = Field(default=None, ge=0)  # house -> new building utility run
    # v1.1 site premiums (integration-notes requests); all default off
    island: bool = False
    island_septic: bool = False
    island_well: bool = False
    historic: bool = False
    flood_zone_build: bool = False
    bedrooms: Literal[0, 1, 2] = 1
    build_type: Literal["site_built", "modular"] = "site_built"
    foundation: Literal["frost_wall", "slab"] = "frost_wall"
    depth_to_bedrock_in: float | None = Field(default=None, ge=0)
    crane_ok: bool | None = None
    side_yard_clearance_ft: float | None = Field(default=None, ge=0)
    stories: Literal[1, 2] = 1
    sprinkler_required: bool | None = None
    financing: Literal["cash", "heloc", "renovation_loan"] = "cash"
    main_house_bedrooms: Literal[2, 3, 4] = 3
    main_house_rent: float | None = Field(default=None, gt=0)


# --------------------------------------------------------------------------- small helpers


def payback_years(project_cost: float, annual_noi: float) -> float | None:
    """Simple payback in years; None if the project never pays back."""
    if annual_noi <= 0:
        return None
    return project_cost / annual_noi


def amortized_monthly_payment(principal: float, annual_rate: float, years: float) -> float:
    if principal <= 0:
        return 0.0
    n = round(years * 12)
    r = annual_rate / 12
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


def ledge_tier(depth_to_bedrock_in: float | None, A: AssumptionSet) -> str:
    if depth_to_bedrock_in is None:
        return "unknown"
    if depth_to_bedrock_in < A.scalar("ledge_high_max_depth_in"):
        return "high"
    if depth_to_bedrock_in < A.scalar("ledge_moderate_max_depth_in"):
        return "moderate"
    return "low"


def _label(conf: float) -> str:
    return "high" if conf >= 0.75 else "medium" if conf >= 0.5 else "low"


def _score(A: AssumptionSet, aid: str) -> float:
    return A.scalar(f"conf_score_{A.get(aid).verification}")


def _citation(A: AssumptionSet, aid: str) -> dict:
    a = A.get(aid)
    return {
        "rule_id": aid,
        "assumption_id": aid,
        "code_section": a.source.title,
        "source_url": a.source.url or "",
        "verification": a.verification,
        "as_of": a.as_of.isoformat(),
    }


def _citations(A: AssumptionSet, ids) -> list[dict]:
    return [_citation(A, i) for i in dict.fromkeys(ids)]


def _item(name: str, ids: list[str], fn) -> dict:
    """Line item whose value per case is fn(case)."""
    return {"name": name, "assumption_ids": ids, **{c: fn(c) for c in CASES}}


def _fixed(name: str, ids: list[str], lo: float, li: float, hi: float) -> dict:
    return {"name": name, "assumption_ids": ids, "low": lo, "likely": li, "high": hi}


# --------------------------------------------------------------------------- cost


def _line_items(inp: CostInputs, A: AssumptionSet, build_type: str, crane_mode: str) -> list[dict]:
    """crane_mode: 'none' (no crane issue), 'premium' (over-the-house crane), 'unknown'."""
    p = A.pick
    pt = inp.project_type
    sqft = inp.adu_sqft
    n = inp.units if pt == "new_principal" else 1
    footprint = sqft * n / inp.stories
    new_bldg = pt in NEW_BUILDING
    has_foundation = pt in NEW_BUILDING or pt == "attached_addition"
    items: list[dict] = []

    if pt in ("interior_conversion", "duplex_conversion"):
        items.append(_item(f"Interior conversion ({sqft:g} sq ft)", ["interior_conversion_psf", "unit_fixed_cost"],
                           lambda c: p("interior_conversion_psf", c) * sqft + p("unit_fixed_cost", c)))
        if pt == "duplex_conversion":
            items.append(_item("Fire-rated separation between units (IRC R302.3)", ["duplex_fire_separation"],
                               lambda c: p("duplex_fire_separation", c)))
    elif pt == "attached_addition":
        items.append(_item(f"Addition ({sqft:g} sq ft, attached to the house)", ["attached_addition_psf", "unit_fixed_cost"],
                           lambda c: p("attached_addition_psf", c) * sqft + p("unit_fixed_cost", c)))
    else:
        psf_id = "cost_psf_modular" if build_type == "modular" else "cost_psf_site_built"
        label = "modular unit" if build_type == "modular" else "site-built"
        if n > 1:
            items.append(_item(f"Building ({label}, {n} units x {sqft:g} sq ft, shared structure)",
                               [psf_id, "unit_fixed_cost", "multiunit_shared_cost_factor"],
                               lambda c: (p(psf_id, c) * sqft + p("unit_fixed_cost", c)) * n
                               * p("multiunit_shared_cost_factor", c)))
        else:
            items.append(_item(f"Building ({label}, {sqft:g} sq ft)", [psf_id, "unit_fixed_cost"],
                               lambda c: p(psf_id, c) * sqft + p("unit_fixed_cost", c)))
        if build_type == "modular":
            items.append(_item("Modular delivery and crane set", ["modular_delivery_and_set"],
                               lambda c: p("modular_delivery_and_set", c) * n))

    tier = ledge_tier(inp.depth_to_bedrock_in, A)
    if has_foundation:
        f_id = "foundation_slab_psf" if inp.foundation == "slab" else "foundation_frost_wall_psf"
        f_label = "frost-protected slab" if inp.foundation == "slab" else "frost wall"
        items.append(_item(f"Foundation ({f_label})", [f_id], lambda c: p(f_id, c) * footprint))
        ledge_ids = [f"ledge_cost_{tier}", "ledge_high_max_depth_in", "ledge_moderate_max_depth_in"]
        factor = 1.0
        if inp.foundation == "slab" and tier in ("moderate", "high"):
            ledge_ids.append("ledge_slab_factor")
            factor = A.scalar("ledge_slab_factor")
        items.append(_item(f"Ledge / bedrock ({tier} risk)", ledge_ids,
                           lambda c: p(f"ledge_cost_{tier}", c) * factor))
        items.append(_item("Site prep and restoration", ["site_prep"], lambda c: p("site_prep", c)))

    if new_bldg:
        if inp.island and inp.island_septic:
            items.append(_item("Septic system (island, public sewer not confirmed)", ["island_septic_system"],
                               lambda c: p("island_septic_system", c)))
        else:
            items.append(_item("Sewer lateral", ["sewer_lateral"], lambda c: p("sewer_lateral", c)))
        if inp.island and inp.island_well:
            items.append(_item("Drilled well (island, public water not confirmed)", ["island_well"],
                               lambda c: p("island_well", c)))
        else:
            items.append(_item("Water service", ["water_service"], lambda c: p("water_service", c)))
        run = inp.utility_run_ft
        if run is not None:
            extra = max(0.0, run - A.scalar("utility_run_included_ft"))
            if extra > 0:
                items.append(_item(f"Utility trench, extra {extra:.0f} ft (house to ADU {run:.0f} ft)",
                                   ["utility_trench_per_ft", "utility_run_included_ft"],
                                   lambda c: p("utility_trench_per_ft", c) * extra))
    else:
        items.append(_item("Utility tie-ins to the house services", ["conversion_utility_tieins"],
                           lambda c: p("conversion_utility_tieins", c)))
        if inp.island and inp.island_septic:
            items.append(_item("Septic expansion for added bedrooms (island)", ["island_septic_system"],
                               lambda c: p("island_septic_system", c) * 0.5))
    items.append(_item("Electric service upgrade", ["electric_service_upgrade"], lambda c: p("electric_service_upgrade", c)))
    items.append(_item("Heat pump (mini-split)", ["heat_pump"], lambda c: p("heat_pump", c) * n))

    if inp.island:
        items.append(_item("Island logistics (barge / car ferry)", ["island_barge_logistics"],
                           lambda c: p("island_barge_logistics", c) * (0.5 if not has_foundation else 1.0)))
    if inp.historic:
        items.append(_item("Historic review (Certificate of Appropriateness) design + materials",
                           ["historic_review_premium"], lambda c: p("historic_review_premium", c)))
    if inp.flood_zone_build and has_foundation:
        items.append(_item("Flood-resistant construction (elevation, vents, certificates)",
                           ["flood_construction_premium"], lambda c: p("flood_construction_premium", c)))

    hard = {c: sum(i[c] for i in items) for c in CASES}
    items.append(_item("Building permit fees", ["permit_fee_per_1000", "permit_fixed_fees"],
                       lambda c: hard[c] / 1000 * p("permit_fee_per_1000", c) + p("permit_fixed_fees", c) * n))
    items.append(_item("Impact and connection fees", ["impact_and_connection_fees"],
                       lambda c: p("impact_and_connection_fees", c) * n))

    lo, li, hi = A.get("sprinkler_system").triple()
    if inp.sprinkler_required is True:
        items.append(_fixed("Fire sprinkler (required)", ["sprinkler_system"], lo * n, li * n, hi * n))
    elif inp.sprinkler_required is None:
        items.append(_fixed("Fire sprinkler (possible trigger, unconfirmed)", ["sprinkler_system"], 0, 0, hi * n))

    if new_bldg and build_type == "modular":
        items.append(_item("Design (modular stock plan + site plan)", ["design_fee", "modular_design_factor"],
                           lambda c: p("design_fee", c) * A.scalar("modular_design_factor")))
    else:
        items.append(_item("Design / architecture", ["design_fee"], lambda c: p("design_fee", c)))
    items.append(_item("Engineering", ["engineering_fee"], lambda c: p("engineering_fee", c)))
    if has_foundation:
        items.append(_item("Survey", ["survey_fee"], lambda c: p("survey_fee", c)))

    lo, li, hi = A.get("crane_premium").triple()
    if new_bldg and crane_mode == "premium":
        items.append(_fixed("Crane access premium (lift over house)", ["crane_premium", "modular_min_side_clearance_ft"], lo, li, hi))
    elif new_bldg and crane_mode == "unknown":
        items.append(_fixed("Crane access premium (access unconfirmed)", ["crane_premium"], 0, 0, hi))

    subtotal = {c: sum(i[c] for i in items) for c in CASES}
    items.append(_item("Contingency", ["contingency_pct"], lambda c: subtotal[c] * p("contingency_pct", c)))

    for i in items:
        for c in CASES:
            i[c] = int(round(i[c]))
    return items


def _total(items: list[dict]) -> dict:
    return {c: sum(i[c] for i in items) for c in CASES}


def estimate_cost(inp: CostInputs, assumptions: AssumptionSet | None = None) -> dict:
    """Return the CONTRACT.md `answers.cost` block."""
    A = assumptions or load_assumptions()
    caveats: list[str] = []
    unknowns = 0

    # --- crane / access decision
    crane_ok = inp.crane_ok
    if crane_ok is None and inp.side_yard_clearance_ft is not None:
        crane_ok = inp.side_yard_clearance_ft >= A.scalar("modular_min_side_clearance_ft")
    build_type = inp.build_type
    if inp.project_type not in NEW_BUILDING:
        build_type = "site_built"
        items = _line_items(inp, A, "site_built", "none")
        note = "Work on or attached to the existing house: no crane needed."
    elif build_type == "site_built":
        items = _line_items(inp, A, "site_built", "none")
        note = "Site-built: no crane needed; materials are carried in."
    elif crane_ok is True:
        items = _line_items(inp, A, "modular", "none")
        note = "Modular: a standard crane is assumed to reach the pad."
    elif crane_ok is None:
        items = _line_items(inp, A, "modular", "unknown")
        note = "Modular: crane access not confirmed; the high estimate includes a crane premium. Get a crane site visit."
        unknowns += 1
    else:
        over = _line_items(inp, A, "modular", "premium")
        fallback = _line_items(inp, A, "site_built", "none")
        o, f = _total(over)["likely"], _total(fallback)["likely"]
        if f < o:
            items, build_type = fallback, "site_built"
            note = (f"Modular: no standard crane access. Falling back to site-built (likely ${f:,.0f}) "
                    f"is cheaper than a larger crane lifting over the house (likely ${o:,.0f}).")
        else:
            items = over
            note = (f"Modular: no standard crane access. A larger crane lifting over the house (likely ${o:,.0f}) "
                    f"is still cheaper than falling back to site-built (likely ${f:,.0f}).")

    total = _total(items)

    # --- ledge
    tier = ledge_tier(inp.depth_to_bedrock_in, A)
    if inp.project_type in ("interior_conversion", "duplex_conversion"):
        caveats.append("Interior conversion: no new foundation, so ledge does not apply. Cost depends heavily on "
                       "the existing space (ceiling height, egress, stairs, existing plumbing), which we cannot see.")
    elif tier == "unknown":
        unknowns += 1
        caveats.append("Depth to bedrock unknown (no SSURGO value): ledge cost uses a wide range. A test pit resolves it.")
    elif tier != "low":
        caveats.append(f"SSURGO suggests bedrock at about {inp.depth_to_bedrock_in:g} in ({tier} ledge risk). "
                       "SSURGO is mapped at 1:24,000; confirm with a test pit before pricing the foundation.")
    if inp.sprinkler_required is None:
        caveats.append("The city says an ADU may trigger a fire sprinkler, a new sewer line and impact fees; "
                       "triggers and amounts were not confirmed (sprinkler included in the high estimate only).")

    n_est = sum(1 for i in items for a in i["assumption_ids"] if A.get(a).verification == "estimate")
    n_all = sum(len(i["assumption_ids"]) for i in items)
    caveats.append(f"{n_est} of {n_all} cost inputs are analyst estimates, not sourced prices. "
                   "Get contractor quotes before deciding.")
    caveats.append("Permit fee rates come from a 2014 Portland fee calculation; the current city fee schedule could not be reached.")

    # --- confidence: dollar-weighted verification score of line items, minus unknown-site penalties
    weight = sum(i["likely"] for i in items) or 1
    conf = sum(i["likely"] * sum(_score(A, a) for a in i["assumption_ids"]) / len(i["assumption_ids"])
               for i in items) / weight
    conf = max(0.0, round(conf - unknowns * A.scalar("conf_penalty_unknown_site"), 2))

    bt_label = "modular" if build_type == "modular" else "site-built"
    what = PROJECT_LABELS[inp.project_type]
    if inp.project_type in NEW_BUILDING:
        what = f"{bt_label} {what}"
    if inp.project_type == "new_principal" and inp.units > 1:
        what = f"{bt_label} {inp.units}-unit building ({inp.adu_sqft:g} sq ft per unit)"
    if inp.island:
        caveats.append("Island premiums (barge/ferry logistics" + (", septic" if inp.island_septic else "")
                       + (", well" if inp.island_well else "") + ") are analyst estimates; ask an island builder.")
    if inp.historic:
        caveats.append("Historic review cost is an analyst estimate; review time (weeks to months) is not priced.")
    if inp.flood_zone_build:
        caveats.append("Includes flood-resistant construction because the unit would sit in a FEMA flood zone (estimate).")
    summary = (f"A {inp.adu_sqft:g} sq ft, {_beds(inp.bedrooms)} {what} in Portland likely costs "
               f"about ${_k(total['likely'])} all-in (range ${_k(total['low'])} to ${_k(total['high'])})"
               + (f", with {tier} ledge risk. " if inp.project_type not in ("interior_conversion", "duplex_conversion") else ". ")
               + f"Most inputs are estimates; treat this as a budgeting range, not a quote.")

    return {
        "summary": summary,
        "low": total["low"],
        "likely": total["likely"],
        "high": total["high"],
        "build_type": build_type,
        "requested_build_type": inp.build_type,
        "foundation": inp.foundation,
        "project_type": inp.project_type,
        "ledge": {"risk": tier, "depth_to_bedrock_in": inp.depth_to_bedrock_in, "source": "SSURGO"},
        "access": {"crane_ok": crane_ok, "note": note},
        "line_items": items,
        "confidence": conf,
        "confidence_label": _label(conf),
        "citations": _citations(A, (a for i in items for a in i["assumption_ids"])),
        "caveats": caveats,
    }


def _beds(n: int) -> str:
    return "studio" if n == 0 else f"{n}-bedroom"


def _k(x: float) -> str:
    return f"{round(x, -3):,.0f}"


# --------------------------------------------------------------------------- earnings


def _scenario_case(sid: str, case: str, inp: CostInputs, cost: dict, A: AssumptionSet) -> dict:
    """One scenario evaluated for one case ('low' = pessimistic, 'high' = optimistic)."""
    p = A.pick
    cc = OPPOSITE[case]  # cost-side case: pessimistic income pairs with high costs
    rent_id = f"market_rent_{BEDROOM_KEY[inp.bedrooms]}"
    ids: list[str] = []

    if sid == "long_term":
        gross = p(rent_id, case)
        ids += [rent_id]
    elif sid == "mid_term":
        gross = p(rent_id, case) * p("mid_term_rent_multiplier", case)
        ids += [rent_id, "mid_term_rent_multiplier"]
    elif sid == "voucher":
        fmr_id = f"fmr_fy2027_{BEDROOM_KEY[inp.bedrooms]}"
        standard = A.scalar(fmr_id) * p("payment_standard_pct_of_fmr", case)
        # contract rent = payment standard - utility allowance, capped by rent reasonableness (market high)
        gross = min(standard - p("voucher_utility_allowance", cc), p(rent_id, "high"))
        ids += [fmr_id, "payment_standard_pct_of_fmr", "voucher_utility_allowance", rent_id]
    elif sid == "owner_swap":
        if inp.main_house_rent is not None:
            gross = inp.main_house_rent
        else:
            mh_id = "market_rent_2br" if inp.main_house_bedrooms == 2 else f"main_house_rent_{inp.main_house_bedrooms}br"
            gross = p(mh_id, case)
            ids += [mh_id]
    else:
        raise ValueError(sid)

    if inp.project_type == "new_principal" and inp.units > 1 and sid != "owner_swap":
        gross *= inp.units  # every unit in the new building is rented

    vac_id = "mid_term_vacancy" if sid == "mid_term" else "ltr_vacancy"
    mgmt_id = "mid_term_mgmt_pct" if sid == "mid_term" else "ltr_mgmt_pct"
    effective = gross * (1 - p(vac_id, cc))
    mgmt = effective * p(mgmt_id, cc)
    ids += [vac_id, mgmt_id]

    build_cost = cost[cc]
    project_cost = build_cost + (p("mid_term_furnishing", cc) if sid == "mid_term" else 0)
    tax = build_cost * p("assessed_value_ratio", cc) * A.scalar("mill_rate") / 1000
    fixed_opex = (tax + p("insurance_increase", cc) + build_cost * p("maintenance_pct", cc)
                  + (12 * p("mid_term_utilities", cc) if sid == "mid_term" else 0))
    ids += ["assessed_value_ratio", "mill_rate", "insurance_increase", "maintenance_pct"]
    if sid == "mid_term":
        ids += ["mid_term_furnishing", "mid_term_utilities"]

    noi = 12 * (effective - mgmt) - fixed_opex

    loan, debt = 0.0, 0.0
    if inp.financing != "cash":
        pre = "heloc" if inp.financing == "heloc" else "renovation_loan"
        loan = project_cost * A.scalar(f"{pre}_financed_fraction")
        debt = 12 * amortized_monthly_payment(loan, p(f"{pre}_rate", cc), A.scalar(f"{pre}_term_years"))
        ids += [f"{pre}_financed_fraction", f"{pre}_rate", f"{pre}_term_years"]

    return {
        "gross": gross, "effective": effective, "mgmt_pct": p(mgmt_id, cc), "fixed_opex": fixed_opex,
        "noi": noi, "debt": debt, "ncf": noi - debt, "project_cost": project_cost, "loan": loan,
        "ids": ids,
    }


def _ten_year(r: dict, A: AssumptionSet) -> list[dict]:
    years = int(A.scalar("analysis_horizon_years"))
    g, e = A.scalar("rent_growth"), A.scalar("expense_growth")
    rows = [{"year": 0, "net_cash_flow": -int(round(r["project_cost"] - r["loan"]))}]
    for t in range(1, years + 1):
        income = 12 * r["effective"] * (1 - r["mgmt_pct"]) * (1 + g) ** (t - 1)
        ncf = income - r["fixed_opex"] * (1 + e) ** (t - 1) - r["debt"]
        rows.append({"year": t, "net_cash_flow": int(round(ncf))})
    running = 0
    for row in rows:
        running += row["net_cash_flow"]
        row["cumulative"] = running
    return rows


def _normalize_rules_notes(rules_notes, sid: str) -> list[str]:
    if not rules_notes:
        return []
    if isinstance(rules_notes, dict):
        return list(rules_notes.get(sid, [])) + list(rules_notes.get("all", []))
    return list(rules_notes)


SCENARIO_NOTES = {
    "long_term": [],
    "mid_term": ["Assumes furnished stays of 30 days or more. Shorter stays are short-term rentals, which "
                 "Portland regulates separately; the rules engine supplies the applicable notes."],
    "voucher": ["Rent uses HUD FY2027 FMR x 90-110% as a proxy for the Portland Housing Authority payment "
                "standard, which could not be retrieved (NEEDS VERIFICATION). Unit must pass inspection."],
    "owner_swap": ["Income is rent on the main house; the owner's own housing cost is treated as unchanged. "
                   "Check tax (homestead exemption) and insurance effects of the move."],
}


def estimate_earnings(inp: CostInputs, cost: dict | None = None, assumptions: AssumptionSet | None = None,
                      rules_notes: list[str] | dict[str, list[str]] | None = None) -> dict:
    """Return the CONTRACT.md `answers.earnings` block.

    rules_notes: notes from the rules engine (STR, rent control...). A list applies to every
    scenario; a dict maps scenario id (or "all") to a list. Passed through unchanged.
    """
    A = assumptions or load_assumptions()
    cost = cost or estimate_cost(inp, A)
    scenarios, confs = [], []
    for sid, label in SCENARIO_LABELS.items():
        runs = {c: _scenario_case(sid, c, inp, cost, A) for c in CASES}
        r = runs["likely"]
        pb = payback_years(r["project_cost"], r["noi"])
        ids = r["ids"]
        conf = sum(_score(A, a) for a in ids) / len(ids)
        confs.append(conf)
        scenarios.append({
            "id": sid,
            "label": label,
            "monthly_income": int(round(r["gross"])),
            "annual_net_cash_flow": int(round(r["ncf"])),
            "payback_years": None if pb is None else round(pb, 1),
            "rules_notes": _normalize_rules_notes(rules_notes, sid),
            "citations": _citations(A, ids),
            # extras beyond CONTRACT.md
            "notes": SCENARIO_NOTES[sid],
            "annual_net_cash_flow_range": {c: int(round(runs[c]["ncf"])) for c in CASES},
            "monthly_income_range": {c: int(round(runs[c]["gross"])) for c in CASES},
            "annual_noi": int(round(r["noi"])),
            "annual_debt_service": int(round(r["debt"])),
            "project_cost": int(round(r["project_cost"])),
            "financing": inp.financing,
            "ten_year": _ten_year(r, A),
        })

    conf = round((sum(confs) / len(confs) + cost["confidence"]) / 2, 2)
    by = {s["id"]: s for s in scenarios}
    lt, mt = by["long_term"], by["mid_term"]
    summary = (f"Long-term rent is likely about ${lt['monthly_income']:,}/mo "
               f"(net ${lt['annual_net_cash_flow']:,}/yr, payback {_pb(lt['payback_years'])}). "
               f"Furnished mid-term could gross about ${mt['monthly_income']:,}/mo "
               f"(net ${mt['annual_net_cash_flow']:,}/yr, payback {_pb(mt['payback_years'])}). "
               f"Financing: {inp.financing.replace('_', ' ')}.")
    caveats = [
        "Rents come from secondary sources (rental listing sites and a summary of HUD FMRs); none were read on a primary page here.",
        "Voucher income uses HUD FMR as a proxy for the Portland Housing Authority payment standard (porthouse.org was blocked); needs verification.",
        "Payback = project cost / annual net operating income (before financing). Annual net cash flow is after debt service.",
        "Rent growth may be limited by Portland rent control where it applies; see the rules notes.",
        "Income taxes, depreciation and appreciation are not modelled.",
    ]
    return {
        "summary": summary,
        "scenarios": scenarios,
        "confidence": conf,
        "confidence_label": _label(conf),
        "caveats": caveats,
    }


def _pb(x: float | None) -> str:
    return "never" if x is None else f"~{x:g} yrs"


def run(inp: CostInputs, assumptions: AssumptionSet | None = None,
        rules_notes: list[str] | dict[str, list[str]] | None = None) -> dict:
    A = assumptions or load_assumptions()
    cost = estimate_cost(inp, A)
    return {"cost": cost, "earnings": estimate_earnings(inp, cost, A, rules_notes)}
