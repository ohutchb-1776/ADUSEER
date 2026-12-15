"""answers.best_use (CONTRACT.md v1.1): which way of adding homes to this lot is likely worth the most.

For each CONTRACT option the module decides, from the rules YAML and the lot facts already in the
report, whether it is allowed (True / False / None = can't tell), how much it likely costs and earns
(cost model), and a rough value added:

    value_added = stabilised annual NOI (long-term rent, cash) / cap rate  -  project cost

with the cap rate from config/cost_assumptions.yaml (`cap_rate_small_residential`, secondary source).
low = pessimistic NOI / high cap rate - high cost; high = optimistic NOI / low cap rate - low cost.

Option confidence measures "is this option allowed and does it physically fit", not cost precision
(costs are mostly estimates and carry their own ranges). It is min(can_i confidence, a feasibility
cap per option) - the caps are documented in FEASIBILITY below and in docs/engine.md.

Recommendation (audit 2026-12-15): only options whose feasibility is confirmed by geometry + rules
(GEOMETRY_CONFIRMED: the drawn detached ADU, and new principal buildings that passed a footprint check) can be
recommended: allowed is True, confidence >= 0.5, highest likely value added. Options that depend on the inside of the
existing house (attached/internal ADU, two ADUs, duplex conversion) carry the blocker LAYOUT_BLOCKER and a confidence
cap of 0.5 at most; if one of them would beat the recommendation on value it is surfaced as
`site_visit_option_id` ("worth checking on the site visit"), never as the recommendation. If no confirmed option
qualifies: summary "Needs info", recommended_option_id = null.
No rule value is hard-coded: zone types, unit caps, ADU counts and the sprinkler trigger come from the YAML.
"""

from __future__ import annotations

from typing import Any

from lotcheck.costmodel import CostInputs
from lotcheck.costmodel import run as run_costmodel

from .geometry import Edge, compute_buildable, largest_component, place_adu
from .rules import confidence_label

RECOMMEND_MIN_CONF = 0.5

# Feasibility caps (planning judgement, not code rules): what we cannot see from the data.
FEASIBILITY = {
    "adu_detached_roomy": 0.7,      # buildable area >= 2x the footprint: the unknown separation rule is unlikely to matter
    "adu_detached_tight": 0.45,     # it fits, but only just: separation/setback interpretation can flip it
    "attached_known_size": 0.5,     # addition or conversion; floor area estimated from footprint x stories. Interior
                                    # layout is never known from our data, so this stays at the medium floor (audit)
    "attached_unknown_size": 0.45,  # no floor-area estimate: the 2/3 size cap is unknown
    "duplex": 0.45,                 # depends entirely on the existing layout (egress, stairs, separation)
    "second_principal_fits": 0.6,   # principal setbacks applied; separation and frontage questions remain
    "second_principal_tight": 0.4,
    "max_units": 0.4,               # several units: site plan review, sprinklers, many unchecked standards
}
LABELS = {
    "adu_detached": "Detached ADU (backyard cottage)",
    "adu_attached_or_internal": "Attached or internal ADU (addition, basement, attic or garage conversion)",
    "two_adus": "Two ADUs (one detached + one attached/internal)",
    "convert_to_duplex": "Convert the house to a duplex (2 principal units)",
    "second_principal_building": "Second principal house on the lot",
    "max_units": "Maximum build-out (new principal units + ADUs)",
}
# Options whose fit we can check from the map + rules (footprint drawn or footprint-checked). Only these can be
# recommended; the others depend on the inside of the existing house (audit 2026-12-15).
GEOMETRY_CONFIRMED = ("adu_detached", "second_principal_building", "max_units")
LAYOUT_BLOCKER = "Interior layout unknown — verify on site visit (convertible space, egress, stairs, headroom)."
SECOND_PRINCIPAL_SQFT = 1000   # planning size of a small second house: 2 stories x 500 sq ft footprint, 2BR
MULTI_UNIT_SQFT = 900          # per unit in a new 2-4 unit building


def _p(permitted: dict, typ: str) -> bool:
    return str((permitted or {}).get(typ, "")).startswith("P")


def _rng(c: dict | None) -> dict | None:
    return None if c is None else {"low": int(c["low"]), "likely": int(c["likely"]), "high": int(c["high"])}


def _lt(earn: dict) -> dict:
    return next(s for s in earn["scenarios"] if s["id"] == "long_term")


def _value_added(cost: dict, earn: dict, A) -> dict:
    noi = _lt(earn).get("annual_net_cash_flow_range") or {}
    cap = A.get("cap_rate_small_residential").triple()
    lo_cap, li_cap, hi_cap = cap
    return {"low": int(round(noi.get("low", 0) / hi_cap - cost["high"])),
            "likely": int(round(noi.get("likely", 0) / li_cap - cost["likely"])),
            "high": int(round(noi.get("high", 0) / lo_cap - cost["low"]))}


FEE_ITEMS = ("Building permit fees", "Impact and connection fees")


def fees_from_cost(cost: dict | None) -> dict | None:
    """Permit + impact/connection fee lines of a cost-model result (None if not itemised)."""
    if not cost or not cost.get("line_items"):
        return None
    items = [i for i in cost["line_items"] if i["name"] in FEE_ITEMS]
    if not items:
        return None
    out = {k: int(sum(i[k] for i in items)) for k in ("low", "likely", "high")}
    out["assumption_ids"] = sorted({a for i in items for a in i["assumption_ids"]})
    return out


def _money(v: float) -> str:
    return f"-${-v:,.0f}" if v < 0 else f"${v:,.0f}"


def _sum_fees(*fs: dict | None) -> dict | None:
    fs = [f for f in fs if f]
    if not fs:
        return None
    out = _sum_rng(*fs)
    out["assumption_ids"] = sorted({a for f in fs for a in f["assumption_ids"]})
    return out


def _sum_rng(*rs: dict) -> dict:
    return {k: int(sum(r[k] for r in rs)) for k in ("low", "likely", "high")}


class _Ctx:
    """Shared inputs for pricing options."""

    def __init__(self, report: dict, lc, ctx, access: dict):
        from .engine import rules_notes, site_premiums

        self.report, self.lc, self.ctx, self.book, self.A = report, lc, ctx, ctx.book, ctx.assumptions
        self.notes = rules_notes(lc, ctx)
        a = report["answers"]
        self.common = dict(depth_to_bedrock_in=lc.lot.depth_to_bedrock_in, crane_ok=access.get("crane_ok"),
                           side_yard_clearance_ft=access.get("side_yard_clearance_ft"),
                           **site_premiums(lc, a["where"]))
        spr = self.book.value("state_adu_sprinklers")
        self.spr_gt = spr.get("required_if_structure_units_gt") if isinstance(spr, dict) else None

    def sprinkler(self, units_in_structure: int) -> bool | None:
        return None if self.spr_gt is None else units_in_structure > self.spr_gt

    def run(self, project_type: str, sqft: float, bedrooms: int, **kw) -> dict:
        args = dict(self.common)
        args.update(kw)
        if project_type not in ("detached_adu", "new_principal"):
            args.pop("crane_ok", None)
            args.pop("side_yard_clearance_ft", None)
            args["flood_zone_build"] = False
        runs = {}
        for bt in (("site_built", "modular") if project_type in ("detached_adu", "new_principal") else ("site_built",)):
            runs[bt] = run_costmodel(CostInputs(project_type=project_type, adu_sqft=sqft, bedrooms=bedrooms,
                                                build_type=bt, **args), self.A, rules_notes=self.notes)
        best = min(runs, key=lambda k: runs[k]["cost"]["likely"])
        return runs[best]


def _option(oid: str, allowed: bool | None, units: int, *, footprint=None, cost=None, earn=None, value=None,
            blockers=None, reviews=None, conf=0.0, citations=None, notes=None, extra=None) -> dict:
    lt = _lt(earn) if earn else None
    o = {
        "id": oid, "label": LABELS[oid], "allowed": allowed, "units_added": units,
        "buildable_footprint_sqft": footprint,
        "est_cost": _rng(cost),
        "est_monthly_income": lt["monthly_income"] if lt else None,
        "annual_net_cash_flow": lt["annual_net_cash_flow"] if lt else None,
        "payback_years": lt["payback_years"] if lt else None,
        "value_added_estimate": value,
        "blockers": blockers or [], "reviews_triggered": reviews or [],
        "confidence": round(conf, 2), "confidence_label": confidence_label(round(conf, 2)),
        "citations": citations or [], "notes": notes or [],
        "feasibility_basis": "geometry_and_rules" if oid in GEOMETRY_CONFIRMED else "layout_unverified",
    }
    if extra:
        o.update(extra)
    return o


def _overlay_reviews(lc) -> list[str]:
    lot = lc.lot
    out = []
    if lot.overlay("historic_district") or lot.overlay("historic_landmark"):
        out.append("historic_coa")
    if lot.overlay("shoreland") or lot.overlay("resource_protection"):
        out.append("shoreland")
    return out


def principal_buildable(lc, ctx, edges: list[Edge], constraints: list, min_w, min_sqft):
    """Buildable area for a new PRINCIPAL building: principal side/rear setbacks instead of the small-accessory
    ones detached ADUs get. Same overlay, separation and front-yard exclusions as the ADU analysis."""
    book, zone, v = ctx.book, lc.zone, lc.variant
    side = book.zone_number("city_zone_side_setback_principal_ft", zone, (v + "_each") if v else None)
    rear = book.zone_number("city_zone_rear_setback_principal_ft", zone, v)
    if side is None or rear is None:
        return None
    pe = []
    for e in edges:
        sb = e.setback_ft
        if e.kind == "side":
            sb = side
        elif e.kind in ("rear", "through_rear"):
            sb = max(rear, e.setback_ft or 0.0) if e.kind == "through_rear" else rear
        pe.append(Edge(geom=e.geom, is_front=e.is_front, street=e.street, kind=e.kind, setback_ft=sb))
    # The front-yard exclusion is kept (conservative): we do not site a new house between the existing one and the street.
    return compute_buildable(lc.lot.geom, pe, list(constraints), min_w, min_sqft)


def answer_best_use(report: dict, lc, ctx, res, access: dict, principal) -> dict:
    from .engine import _r, to_geojson

    X = _Ctx(report, lc, ctx, access)
    book, A = X.book, X.A
    a = report["answers"]
    can, where = a["can_i"], a["where"]
    lot, zone, kind = lc.lot, lc.zone, lc.principal_kind
    permitted = book.zone_raw("city_zone_permitted_dwelling_types", zone) or {}
    adu_ok = can.get("adu_allowed")
    max_adus = can.get("max_adus") or 0
    add_p = can.get("additional_principal_units")
    base_conf = float(can.get("confidence") or 0.0)
    min_size = book.value("state_adu_min_size") or 0
    ref = ctx.plan("planning_reference_adu_sqft") or 600
    ov_reviews = _overlay_reviews(lc)
    cit = book.citation
    existing = lc.existing_units or (1 if kind == "single" else 0)
    unknown_blk = "We can't tell yet whether ADUs are allowed here (see 'Can I build?')."
    options: list[dict] = []
    priced: dict[str, tuple[dict, dict]] = {}

    # ---------------------------------------------------------------- 1. detached ADU (the v1 analysis)
    fp = where.get("max_adu_footprint_sqft")
    prop = where.get("proposed_adu") or {}
    blockers, conf = [], 0.0
    if adu_ok is False:
        allowed = False
        blockers.append("An ADU is likely not allowed on this lot.")
    elif not fp or fp < min_size:
        allowed = False
        blockers.append("No spot meets the setbacks, separation and front-yard rules for a detached ADU "
                        f"(minimum {min_size:g} sq ft).")
    else:
        allowed = True if adu_ok else None
        if adu_ok is None:
            blockers.append(unknown_blk)
        sz = prop.get("footprint_sqft") or min(fp, ref)
        roomy = (where.get("buildable_area_sqft") or 0) >= 2 * sz and fp >= 400
        conf = min(base_conf, FEASIBILITY["adu_detached_roomy" if roomy else "adu_detached_tight"])
        if where.get("buildable_area_status") == "unconfirmed":
            conf = min(conf, 0.25)
    cost, earn = a["cost"], a["earnings"]
    det_val = _value_added(cost, earn, A) if allowed is not False else None
    options.append(_option(
        "adu_detached", allowed, 1 if allowed is not False else 0, footprint=fp, cost=cost if allowed is not False else None,
        earn=earn if allowed is not False else None, value=det_val, blockers=blockers,
        reviews=ov_reviews + (["flood"] if X.common.get("flood_zone_build") else []), conf=conf,
        citations=[cit("city_adu_allowed_lots"), cit("city_adu_detached_setbacks"), cit("city_adu_no_front_placement"),
                   cit("city_adu_max_size")],
        notes=[f"Uses the drawn buildable area and the cost estimate above ({cost.get('reference_adu_sqft', ref):g} sq ft)."],
        extra={"fees_estimate": fees_from_cost(cost) if allowed is not False else None}))
    if allowed is not False:
        priced["adu_detached"] = (cost, earn)

    # ---------------------------------------------------------------- 2. attached / internal ADU
    blockers, conf, att = [], 0.0, None
    size_cap = where.get("max_adu_size_sqft")
    if adu_ok is False:
        allowed = False
        blockers.append("An ADU is likely not allowed on this lot.")
    elif kind == "vacant" or not lot.buildings:
        allowed = False
        blockers.append("There is no existing house to add to or convert; build the principal home first.")
    else:
        allowed = True if adu_ok else None
        if adu_ok is None:
            blockers.append(unknown_blk)
        blockers.append(LAYOUT_BLOCKER)
        room_outside = (where.get("buildable_area_sqft") or 0) > 0
        conf = min(base_conf, FEASIBILITY["attached_known_size" if (size_cap and room_outside) else "attached_unknown_size"])
    if allowed is not False:
        sz = float(min(size_cap, ref)) if size_cap else float(ref)
        sz = max(sz, float(min_size))
        beds = 1 if sz >= 450 else 0
        units_struct = existing + 1
        spr = X.sprinkler(units_struct)
        conv = X.run("interior_conversion", sz, beds, sprinkler_required=spr)
        add = X.run("attached_addition", sz, beds, sprinkler_required=spr)
        c_conv, c_add = conv["cost"], add["cost"]
        if room_outside:
            cost = {"low": c_conv["low"], "likely": int(round((c_conv["likely"] + c_add["likely"]) / 2)), "high": c_add["high"],
                    "assumption_ids": sorted({i for li in c_conv["line_items"] + c_add["line_items"] for i in li["assumption_ids"]})}
            earn = add["earnings"]
            how = (f"Priced at {sz:,.0f} sq ft: low = converting existing space (${c_conv['likely']:,} likely), high = "
                   f"building an addition (${c_add['likely']:,} likely); likely = the midpoint. Which applies depends on "
                   "unfinished space in the house, which we cannot see.")
        else:
            cost, earn = c_conv, conv["earnings"]
            how = (f"Priced as an interior conversion of {sz:,.0f} sq ft only: no room outside the house meets the setbacks "
                   "for an addition. Whether the house has convertible space (basement, attic, garage) needs a site visit.")
        att = (cost, earn)
        priced["adu_attached_or_internal"] = att
        reviews = list(ov_reviews) + (["sprinkler"] if spr else [])
        options.append(_option(
            "adu_attached_or_internal", allowed, 1, footprint=None, cost=cost, earn=earn,
            value=_value_added(cost, earn, A), blockers=blockers, reviews=reviews, conf=conf,
            citations=[cit("city_adu_forms"), cit("state_adu_attached_setbacks"), cit("city_adu_max_size"),
                       cit("state_adu_sprinklers")],
            notes=[how,
                   ("The house plus this ADU would have " + f"{units_struct} units in one structure, so state law requires a "
                    "fire sprinkler." if spr else
                    f"With {units_struct} units in the structure, state law does not require a sprinkler for the ADU.")
                   if spr is not None else "Sprinkler trigger not in the rules file."],
            extra={"size_sqft": round(sz), "cost_variants": {"interior_conversion": _rng(c_conv), "attached_addition": _rng(c_add)},
                   "fees_estimate": fees_from_cost(c_add if room_outside else c_conv)}))
    else:
        options.append(_option("adu_attached_or_internal", allowed, 0, blockers=blockers,
                               citations=[cit("city_adu_forms")]))

    # ---------------------------------------------------------------- 3. two ADUs
    det, attp = priced.get("adu_detached"), priced.get("adu_attached_or_internal")
    o_det = options[0]
    o_att = options[1]
    if can.get("max_adus") is None:
        options.append(_option("two_adus", None, 0, blockers=[unknown_blk], citations=[cit("city_adu_max_count")]))
    elif max_adus < 2:
        options.append(_option("two_adus", False, 0, blockers=[f"Only {max_adus} ADU(s) allowed on this lot."],
                               citations=[cit("city_adu_max_count")]))
    elif det is None or attp is None:
        blk = (o_det["blockers"] if det is None else []) + (o_att["blockers"] if attp is None else [])
        options.append(_option("two_adus", False, 0, blockers=blk or ["One of the two ADU types does not fit."],
                               citations=[cit("city_adu_max_count")]))
    else:
        cost = _sum_rng(det[0], attp[0])
        e1, e2 = _lt(det[1]), _lt(attp[1])
        val = _sum_rng(o_det["value_added_estimate"], o_att["value_added_estimate"])
        allowed = True if (o_det["allowed"] and o_att["allowed"]) else None
        options.append(_option(
            "two_adus", allowed, 2, footprint=fp, cost=cost, value=val,
            blockers=sorted(set(o_det["blockers"] + o_att["blockers"])),
            reviews=sorted(set(o_det["reviews_triggered"] + o_att["reviews_triggered"])),
            conf=min(o_det["confidence"], o_att["confidence"]),
            citations=[cit("city_adu_max_count"), cit("city_adu_detached_aggregate_max")],
            notes=["Sum of the detached and the attached/internal options."],
            extra={"fees_estimate": _sum_fees(o_det.get("fees_estimate"), o_att.get("fees_estimate")),
                   "est_monthly_income": e1["monthly_income"] + e2["monthly_income"],
                   "annual_net_cash_flow": e1["annual_net_cash_flow"] + e2["annual_net_cash_flow"],
                   "payback_years": (round(cost["likely"] / (e1["annual_noi"] + e2["annual_noi"]), 1)
                                     if (e1["annual_noi"] + e2["annual_noi"]) > 0 else None)}))

    # ---------------------------------------------------------------- 4. convert to duplex
    blockers = []
    gfa = (lot.buildings[0].footprint_sqft * lot.stories) if (lot.buildings and lot.stories) else None
    if kind != "single":
        blockers.append("Applies to a single-family house; this lot's principal building is "
                        f"'{(lot.land_use or kind).lower()}'.")
    if not _p(permitted, "two"):
        blockers.append(f"Zone {zone} does not list two-family dwellings as permitted.")
    if add_p is not None and add_p < 1:
        blockers.append("The lot is already at its principal-unit cap.")
    if blockers or add_p is None:
        allowed = False if blockers else None
        options.append(_option("convert_to_duplex", allowed, 0,
                               blockers=blockers or ["We can't tell the principal-unit cap here."],
                               citations=[cit("city_zone_permitted_dwelling_types"), cit("city_zone_max_units_per_lot")]))
    else:
        sz = float(min(900.0, max(400.0, (gfa or 1200.0) / 2)))
        beds = 2 if sz >= 750 else 1
        r = X.run("duplex_conversion", sz, beds, sprinkler_required=X.sprinkler(2))
        conf = min(base_conf, FEASIBILITY["duplex"])
        options.append(_option(
            "convert_to_duplex", True, 1, cost=r["cost"], earn=r["earnings"], value=_value_added(r["cost"], r["earnings"], A),
            blockers=[LAYOUT_BLOCKER], reviews=list(ov_reviews), conf=conf,
            citations=[cit("city_zone_permitted_dwelling_types"), cit("city_zone_max_units_per_lot"), cit("state_adu_sprinklers")],
            notes=[f"Second unit priced at {sz:,.0f} sq ft ({'half the estimated floor area' if gfa else 'no floor-area data; planning size'})"
                   " with fire-rated separation between the units. Unlike an ADU there is no 2/3 size cap, but the unit counts "
                   "toward the principal-unit cap.",
                   "Feasibility depends on the existing layout (separate entrances, egress, stairs), which needs a site visit."],
            extra={"size_sqft": round(sz), "fees_estimate": fees_from_cost(r["cost"])}))

    # ---------------------------------------------------------------- 5/6. second principal building, max units
    pb = None
    cons = access.get("constraints") or []
    if res is not None and res.edges:
        pb = principal_buildable(lc, ctx, res.edges, cons, access.get("min_w"), access.get("min_sqft"))
    pb_sqft = pb.area_sqft if pb is not None else None
    pb_largest = pb.largest_component_sqft if pb is not None else None
    front_line = None
    fr = [e.geom for e in (res.edges if res is not None else []) if e.kind == "front"]
    if fr:
        from shapely.ops import unary_union
        front_line = unary_union(fr)

    def principal_option(oid: str, n_units: int, per_unit_sqft: float, building_type: str, adus: int):
        blockers = []
        if kind in ("condo", "nonresidential", "unknown") or add_p is None:
            blockers.append("We can't tell the principal-unit cap for this lot.")
            return _option(oid, None if kind != "condo" else False, 0, blockers=blockers,
                           citations=[cit("city_zone_max_units_per_lot")])
        if not _p(permitted, building_type):
            blockers.append(f"Zone {zone} does not permit new {building_type}-family dwellings (Table 6-A/6-B/6-C).")
        if add_p < n_units:
            blockers.append(f"Only {add_p} more principal unit(s) allowed under the per-lot cap.")
        footprint = per_unit_sqft * n_units / 2  # two stories
        fits = pb_largest is not None and pb_largest >= footprint
        if not fits:
            blockers.append(f"No spot of about {footprint:,.0f} sq ft (two-story building) meets the principal-building "
                            "setbacks and separation" + ("" if pb is not None else " (principal setbacks unknown for this zone)") + ".")
        if blockers:
            return _option(oid, False, 0, footprint=_r(pb_largest), blockers=blockers,
                           citations=[cit("city_zone_permitted_dwelling_types"), cit("city_zone_max_units_per_lot"),
                                      cit("city_zone_side_setback_principal_ft")])
        place = place_adu(pb.area, principal, front_line, footprint, 20.0, footprint * 0.8)
        run_ft = place.distance_to_house_ft if place else None
        spr = X.sprinkler(n_units)
        r = X.run("new_principal", per_unit_sqft, 2, stories=2, units=n_units, sprinkler_required=spr,
                  utility_run_ft=run_ft)
        cost, earn = r["cost"], r["earnings"]
        value = _value_added(cost, earn, A)
        reviews = list(ov_reviews) + (["sprinkler"] if spr else []) + ["site_plan"]
        conf = min(base_conf, FEASIBILITY["second_principal_fits" if pb_largest >= 2 * footprint else "second_principal_tight"])
        notes = [f"Priced as a new {n_units}-unit, two-story building ({per_unit_sqft:,.0f} sq ft per unit, 2BR) "
                 f"placed within principal-building setbacks; about {pb_sqft:,.0f} sq ft qualifies.",
                 "New 1-4 family construction over 1,000 sq ft is a minor site plan reviewed by city staff (Table 13-A), "
                 "not the Planning Board (state law bars Planning Board review solely for 4 or fewer units)."]
        cits = [cit("city_zone_max_units_per_lot"), cit("city_zone_permitted_dwelling_types"),
                cit("city_zone_side_setback_principal_ft"), cit("state_no_planning_board_adu")]
        units_added = n_units
        extra_cost = []
        if adus:
            extra_cost = [v for k, v in priced.items() if k in ("adu_detached", "adu_attached_or_internal")][:adus]
            if extra_cost:
                cost = _sum_rng(cost, *[c for c, _ in extra_cost])
                value = _sum_rng(value, *[_value_added(c, e, A) for c, e in extra_cost])
                units_added += len(extra_cost)
                notes.append(f"Plus {len(extra_cost)} ADU(s) priced as in the ADU options (if both fit beside the new building).")
            conf = min(conf, FEASIBILITY["max_units"])
        o = _option(oid, True if can.get("adu_allowed") is not None or kind == "vacant" else None, units_added,
                    footprint=_r(pb_largest), cost=cost, earn=earn, value=value, reviews=sorted(set(reviews)),
                    conf=conf, citations=cits, notes=notes,
                    extra={"fees_estimate": fees_from_cost(r["cost"]), "proposed_building": ({"geometry": to_geojson(place.geom), "footprint_sqft": _r(place.footprint_sqft),
                                                  "distance_to_house_ft": place.distance_to_house_ft} if place else None)})
        if adus and extra_cost:
            parts = [_lt(earn)] + [_lt(e) for _, e in extra_cost]
            noi = sum(x["annual_noi"] for x in parts)
            o["est_monthly_income"] = sum(x["monthly_income"] for x in parts)
            o["annual_net_cash_flow"] = sum(x["annual_net_cash_flow"] for x in parts)
            o["payback_years"] = round(cost["likely"] / noi, 1) if noi > 0 else None
        return o

    single_ok = _p(permitted, "single")
    small_types_ok = any(_p(permitted, t) for t in ("single", "two", "three", "four"))
    options.append(principal_option("second_principal_building", 1, SECOND_PRINCIPAL_SQFT, "single", 0)
                   if single_ok else
                   _option("second_principal_building", False, 0,
                           blockers=[f"Zone {zone or 'unknown'} does not permit new single-family dwellings (Table 6-A/6-B/6-C)."],
                           citations=[cit("city_zone_permitted_dwelling_types")]))
    n_max = add_p or 0
    btype = {1: "single", 2: "two", 3: "three", 4: "four"}.get(n_max, "four")
    if not small_types_ok:
        options.append(_option("max_units", False, 0,
                               blockers=[f"Zone {zone or 'unknown'} does not permit new 1-4 family dwellings; larger "
                                         "multi-family projects are outside this tool."],
                               citations=[cit("city_zone_permitted_dwelling_types")]))
    elif n_max >= 2:
        options.append(principal_option("max_units", n_max, MULTI_UNIT_SQFT, btype, min(max_adus, 2)))
    else:
        options.append(_option("max_units", False if add_p is not None else None, 0,
                               blockers=["Maximum build-out is the same as the options above (at most one more principal unit)."
                                         if add_p is not None else "We can't tell the principal-unit cap for this lot."],
                               citations=[cit("city_zone_max_units_per_lot")]))
    if lot.is_island and n_max >= 2:
        options[-1]["notes"].append("Island zones allow only single- and two-family dwelling types, so 3 units need two buildings.")

    # ---------------------------------------------------------------- recommendation
    ok_all = [o for o in options if o["allowed"] is True and o["confidence"] >= RECOMMEND_MIN_CONF
              and o["value_added_estimate"] is not None]
    ok = [o for o in ok_all if o["id"] in GEOMETRY_CONFIRMED]
    unverified = [o for o in ok_all if o["id"] not in GEOMETRY_CONFIRMED]

    # spec FR-F6: highest likely value added; ties -> fewer reviews, then fewer units
    def _rank(o):
        return (o["value_added_estimate"]["likely"], -len(o["reviews_triggered"]), -o["units_added"])

    rec = max(ok, key=_rank) if ok else None
    # audit: a layout-unverified option that would win on value is "worth checking on the site visit"
    sv = max(unverified, key=_rank) if unverified else None
    if sv is not None and rec is not None and _rank(sv) <= _rank(rec):
        sv = None
    sv_txt = ""
    if sv is not None:
        sv_txt = (f" Worth checking on the site visit: {sv['label'][0].lower() + sv['label'][1:]} (about "
                  f"${sv['est_cost']['likely']:,.0f}, value added about {_money(sv['value_added_estimate']['likely'])}) "
                  "could come out ahead if the house has convertible space, but the interior layout is unknown from our data.")
    n_allowed = sum(1 for o in options if o["allowed"] is True)
    caveats = [
        "Value added = long-term rent NOI / cap rate - project cost. The cap rate (5-7%) comes from secondary sources "
        "on Portland small multifamily; 1-4 unit homes usually sell on comparable sales, so treat it as a rough guide.",
        "Costs are mostly analyst estimates (see the cost section). Get builder quotes before deciding.",
        "Option confidence measures whether the option is allowed and fits, not how precise the dollars are.",
        "Only options we can check against the map and the rules (a drawn detached ADU, or a new building that passed a "
        "footprint check) are recommended. Attached/internal ADUs and duplex conversions depend on the inside of the "
        "house, which our data cannot see: verify them on the site visit.",
        "Owner-occupied use (owner moves into the ADU and rents the house) often pays better than long-term rent; "
        "see the earnings scenarios.",
    ]
    if rec:
        v = rec["value_added_estimate"]["likely"]
        how = (f"adds an estimated ${v:,.0f} of value at today's rents" if v >= 0 else
               f"is the best of the allowed options, but at today's estimated costs it does not pay for itself on "
               f"long-term rent alone (about ${-v:,.0f} short); owner-occupied use or lower builder pricing change this")
        lab = rec["label"][0].lower() + rec["label"][1:]
        summary = (f"Best use: {lab} - about ${rec['est_cost']['likely']:,.0f} for "
                   f"{rec['units_added']} unit{'s' if rec['units_added'] != 1 else ''}, which {how}.")
        others = sorted([o for o in ok if o is not rec], key=lambda o: -o["value_added_estimate"]["likely"])
        if others:
            o2 = others[0]
            summary += (f" Runner-up: {o2['label'][0].lower() + o2['label'][1:]} (about ${o2['est_cost']['likely']:,.0f}, "
                        f"value added about {_money(o2['value_added_estimate']['likely'])}).")
        summary += sv_txt + f" {n_allowed} of {len(options)} options are allowed."
        conf = rec["confidence"]
    else:
        unknown = [o["label"][0].lower() + o["label"][1:] for o in options if o["allowed"] is None]
        head = ("Needs info: no option whose fit we can confirm from the map and the rules is confident enough to "
                "recommend" if sv is not None else
                "Needs info: no option is both clearly allowed and confident enough to recommend")
        summary = (head
                   + (f" (open questions: {', '.join(unknown[:3])})" if unknown else "")
                   + f". {n_allowed} of {len(options)} options are allowed by our analysis, but with low confidence"
                   " (interior layout of the existing house, size cap or site data unknown)." if n_allowed else
                   head + (f" (open questions: {', '.join(unknown[:3])})" if unknown else "") + ".")
        summary += sv_txt
        conf = min(round(max((o["confidence"] for o in options), default=0.0), 2), 0.25)
    return {
        "summary": summary,
        "recommended_option_id": rec["id"] if rec else None,
        "site_visit_option_id": sv["id"] if sv else None,
        "options": options,
        "confidence": round(conf, 2),
        "confidence_label": confidence_label(round(conf, 2)),
        "caveats": caveats,
        "assumption_ids": ["cap_rate_small_residential"],
        "recommend_min_confidence": RECOMMEND_MIN_CONF,
    }
