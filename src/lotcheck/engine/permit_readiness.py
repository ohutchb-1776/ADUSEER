"""answers.permit_readiness (CONTRACT.md v1.1): how close is this lot to a permit-ready ADU design?

Inputs are the finished report answers (can_i, where, cost, best_use), the LotContext and the rules YAML.
- status: likely_blocked  - no option is allowed, or neither ADU type has room / is allowed;
          needs_info      - key rules unknown or weakly verified, or data gaps (shoreland, flood, historic,
                            island septic/well), or no option confident enough to recommend;
          ready_to_design - none of the above.
- permit_path: Portland steps in order, each with who does it, a typical duration (planning ESTIMATE from
  planning_defaults.yaml, labelled as such) and a citation where a rule exists.
- reviews_triggered: from overlays and state rules. Planning Board review is never listed for an ADU once
  `state_no_planning_board_adu` is in effect (effective_date <= report date). A sprinkler is listed only when
  the recommended option puts the ADU in/attached to a structure with more units than `state_adu_sprinklers`
  allows.
- checklist: what the builder/owner has, needs, or we can't tell, with the source of each status.
- fees_estimate: permit + impact/connection fee lines of the recommended option's cost (else the detached ADU).
- site_plan_pdf: filled in by the export step when src/lotcheck/siteplan produced a PDF.
"""

from __future__ import annotations

from datetime import date

from .best_use import fees_from_cost
from .rules import confidence_label

CHECKLIST_SOURCES = ("data", "rule", "owner", "builder")


def _as_of(report: dict) -> date:
    try:
        return date.fromisoformat(str(report.get("generated_at", ""))[:10])
    except ValueError:
        return date.today()


def _in_effect(book, rule_id: str, on: date) -> bool | None:
    r = book.get(rule_id)
    if r is None or r.value is None:
        return None
    eff = r.raw.get("effective_date")
    if eff is None:
        return None
    eff = eff if isinstance(eff, date) else date.fromisoformat(str(eff))
    return eff <= on


def answer_permit_readiness(report: dict, lc, ctx) -> dict:
    book = ctx.book
    cit = book.citation
    dur = (ctx.planning.get("planning_permit_durations") or {}).get("value") or {}
    a = report["answers"]
    can, where, bu = a["can_i"], a["where"], a.get("best_use") or {}
    lot = lc.lot
    on = _as_of(report)
    opts = {o["id"]: o for o in bu.get("options") or []}
    rec = opts.get(bu.get("recommended_option_id") or "")
    focus = rec or opts.get("adu_detached") or {}
    historic = bool(lot.overlay("historic_district") or lot.overlay("historic_landmark"))
    shoreland = bool(lot.overlay("shoreland") or lot.overlay("resource_protection"))
    flood = bool(lot.overlay("flood"))
    flood_build = "flood" in (focus.get("reviews_triggered") or [])
    island_septic = bool(lot.is_island and not lc.public_sewer)
    island_well = bool(lot.is_island and not lc.public_water)
    caveats: list[str] = []

    # ------------------------------------------------------------------ reviews triggered
    reviews = []
    if historic:
        lvl = book.value("historic_review_level") or {}
        adm = lvl.get("new_construction_admin_max_sqft") if isinstance(lvl, dict) else None
        size = (where.get("proposed_adu") or {}).get("footprint_sqft") or focus.get("size_sqft")
        board = adm is not None and size is not None and size > adm
        reviews.append({"type": "historic_coa", "why": (
            "Lot is in a historic district/landmark: new construction, additions and visible exterior changes need a "
            "Certificate of Appropriateness before the building permit"
            + (f" ({'Historic Preservation Board' if board else 'administrative staff'} review: the planned "
               f"{size:,.0f} sq ft is {'over' if board else 'at or under'} {adm:g} sq ft)." if adm and size else ".")
            + " Interior-only work and changes not visible from a public way are exempt."),
            "citation": cit("historic_review_level" if adm else "historic_approval_required")})
    if shoreland:
        reviews.append({"type": "shoreland", "why": "Lot is in the Shoreland Overlay: structure setback from the "
                        "high-water line/wetland edge, 20% non-vegetated cap and possibly per-unit lot area/frontage apply.",
                        "citation": cit("shoreland_structure_setback_ft")})
    if flood:
        reviews.append({"type": "flood", "why": (
            "Part of the lot is a FEMA Special Flood Hazard Area: building there needs a Flood Hazard Development Permit "
            "and elevated construction" + ("; the planned unit would be inside it." if flood_build else
                                            "; the drawn buildable area avoids it, but the permit file should show that.")),
            "citation": cit("flood_permit_required")})
    if "site_plan" in (focus.get("reviews_triggered") or []):
        reviews.append({"type": "site_plan", "why": "New 1-4 family construction over 1,000 sq ft is a minor site plan "
                        "reviewed by city staff (Table 13-A).", "citation": cit("state_no_planning_board_adu")})
    reviews.append({"type": "sewer_connection", "why": (
        "Before a certificate of occupancy the owner must show adequate wastewater disposal: "
        + ("a septic system designed by a licensed site evaluator (public sewer not confirmed on this island lot)."
           if island_septic else "sewer capacity and a connection (the city says an ADU may need its own sewer line).")),
        "citation": cit("state_adu_water_wastewater")})
    if "sprinkler" in (focus.get("reviews_triggered") or []):
        reviews.append({"type": "sprinkler", "why": "The planned unit is in or attached to a structure with more than "
                        "2 dwelling units, so state law requires a fire sprinkler.", "citation": cit("state_adu_sprinklers")})
    pb = _in_effect(book, "state_no_planning_board_adu", on)
    if pb is False:
        reviews.append({"type": "planning_board", "why": "The state bar on Planning Board review for ADUs is not yet in "
                        "effect on the report date; ask Permitting & Inspections.", "citation": cit("state_no_planning_board_adu")})
    elif pb:
        caveats.append("No Planning Board review: state law (in effect since "
                       f"{book.get('state_no_planning_board_adu').raw.get('effective_date')}) bars it for ADUs and 4-or-fewer-unit "
                       "projects; Portland permits ADUs with a building permit.")

    # ------------------------------------------------------------------ permit path
    path = [{"step": "Pre-application zoning check (confirm ADU rules, setbacks, separation and size cap for this lot)",
             "who": "Portland Permitting & Inspections (zoning staff)", "typical_duration": dur.get("pre_application", ""),
             "citation": cit("city_adu_permit")},
            {"step": "Boundary survey and site plan showing setbacks, the ADU and existing buildings",
             "who": "Licensed surveyor + designer (builder)", "typical_duration": dur.get("survey_site_plan", ""),
             "citation": cit("city_adu_detached_setbacks")}]
    if island_septic:
        path.append({"step": "Septic design (HHE-200) by a licensed site evaluator" + ("; well water test" if island_well else ""),
                     "who": "Licensed site evaluator (Maine)", "typical_duration": dur.get("septic_design", ""),
                     "citation": cit("state_adu_water_wastewater")})
    for r in reviews:
        if r["type"] == "historic_coa":
            board = "Board review" in r["why"]
            path.append({"step": "Certificate of Appropriateness (historic preservation approval)",
                         "who": "Historic Preservation Board" if board else "Historic Preservation staff",
                         "typical_duration": dur.get("historic_coa_board" if board else "historic_coa_admin", ""),
                         "citation": r["citation"]})
        elif r["type"] == "shoreland":
            path.append({"step": "Shoreland review (setback from the high-water line, vegetation and per-unit standards)",
                         "who": "Portland Permitting & Inspections (with Maine DEP shoreland standards)",
                         "typical_duration": dur.get("shoreland", ""), "citation": r["citation"]})
        elif r["type"] == "flood":
            path.append({"step": "Flood Hazard Development Permit and elevation certificate",
                         "who": "Portland Permitting & Inspections (floodplain administrator)",
                         "typical_duration": dur.get("flood", ""), "citation": r["citation"]})
        elif r["type"] == "site_plan":
            path.append({"step": "Minor site plan review", "who": "Portland Planning Authority (staff)",
                         "typical_duration": dur.get("site_plan", ""), "citation": r["citation"]})
    path += [{"step": "Building permit application and plan review (zoning, building, fire)",
              "who": "Portland Permitting & Inspections", "typical_duration": dur.get("building_permit", ""),
              "citation": cit("city_adu_permit")},
             {"step": ("Water and sewer connections: Portland Water District (water"
                       + ("" if not lot.is_island else "; sewer where PWD serves the island")
                       + ") and the city sewer connection; impact fees" if not island_septic else
                       "Septic installation and inspection; water service or well"),
              "who": "Portland Water District / Portland Public Works" if not island_septic else "Installer + Local Plumbing Inspector",
              "typical_duration": dur.get("utilities", ""), "citation": cit("state_adu_water_wastewater")},
             {"step": "Construction with required inspections", "who": "Builder + Portland Permitting & Inspections inspectors",
              "typical_duration": dur.get("construction", ""), "citation": cit("city_adu_permit")},
             {"step": "Certificate of occupancy (needs written proof of adequate water and wastewater)",
              "who": "Portland Permitting & Inspections", "typical_duration": dur.get("certificate_of_occupancy", ""),
              "citation": cit("state_adu_water_wastewater")}]

    # ------------------------------------------------------------------ checklist
    def item(id_, text, status, source, note="", rule=None):
        c = rule if isinstance(rule, dict) else (cit(rule) if rule else None)
        return {"id": id_, "item": text, "status": status, "source": source, "note": note, "citation": c}

    allowed = can.get("adu_allowed")
    zone_status = ("have" if allowed and can.get("confidence", 0) >= 0.5 else
                   "blocker" if allowed is False else "unknown")
    cl = [item("zoning_allows_adu", "Zoning allows an ADU on this lot", zone_status, "rule",
               can.get("summary", ""), (can.get("citations") or [{}])[0].get("rule_id") or "city_adu_allowed_lots"),
          item("lot_survey", "Boundary survey (lot lines, existing buildings, setbacks)", "needed", "builder",
               "Our lot lines come from the city parcel map, which is not a survey.", "city_adu_detached_setbacks"),
          item("existing_floor_area", "Existing building gross floor area (sets the 2/3 ADU size cap)", "unknown", "owner",
               ("We estimated it from footprint x stories; the assessor's floor area was not in our data."
                if where.get("max_adu_size_sqft") else "No floor-area data for this lot."), "city_adu_max_size"),
          item("owner_occupancy", "Owner occupancy", "have", "rule",
               "Not required: state law bars an owner-occupancy requirement for ADUs, and Portland has none.",
               "state_adu_no_owner_occupancy"),
          item("building_separation", "Required separation between the ADU and the house", "unknown", "rule",
               "No zoning separation found; we used a 10 ft planning assumption. Ask at the pre-application meeting.",
               "city_adu_separation_from_principal"),
          item("street_access", "Frontage on an accepted street of adequate width", "unknown", "data",
               "Accepted-street status is not in our data.", "city_adu_street_access")]
    ledge = (a.get("cost") or {}).get("ledge", {}).get("risk")
    if focus.get("id") not in ("adu_attached_or_internal", "convert_to_duplex"):
        cl.append(item("ledge_test_pit", "Test pit for ledge (bedrock) at the ADU spot",
                       "have" if ledge == "low" else "needed", "builder",
                       f"Soil-map ledge risk: {ledge}.",
                       {"rule_id": "data_ssurgo_depth_to_bedrock", "code_section": "USDA NRCS SSURGO depth to bedrock (1:24,000)",
                        "source_url": "https://sdmdataaccess.nrcs.usda.gov/", "verification": "data"}))
        crane = ((a.get("cost") or {}).get("access") or {}).get("crane_ok")
        cl.append(item("crane_access", "Crane/truck access to the ADU spot (modular)",
                       "have" if crane else ("needed" if crane is False else "unknown"), "data",
                       "From our clear-path and crane-reach check; overhead wires and trees not checked.",
                       {"rule_id": "planning_access_max_crane_reach_ft", "code_section": "Planning assumption (not a code rule)",
                        "source_url": "", "verification": "unverified"}))
    cl.append(item("utility_capacity", "Written verification of sewer capacity/connection and water supply", "needed",
                   "owner", "Required before the certificate of occupancy.", "state_adu_water_wastewater"))
    if historic:
        cl.append(item("historic_coa", "Certificate of Appropriateness drawings (massing, materials, windows)", "needed",
                       "builder", "", "historic_approval_required"))
    if shoreland:
        cl.append(item("shoreland_line", "Surveyed high-water line / wetland edge and shoreland per-unit standard",
                       "unknown", "rule",
                       "Portland's per-unit lot area/shore frontage rule in the shoreland zone is unresolved.",
                       "shoreland_per_unit_lot_area_frontage"))
    if flood:
        cl.append(item("base_flood_elevation", "Base flood elevation and elevation certificate",
                       "needed", "builder", "Needed for any structure in the flood zone; also confirms the ADU spot is outside it.",
                       "flood_residential_elevation"))
    if island_septic:
        cl.append(item("septic_design", "Septic design by a licensed site evaluator (public sewer not confirmed)",
                       "needed", "builder", "", "state_adu_water_wastewater"))
    if island_well:
        cl.append(item("well_test", "Potable water: public water connection or a well test", "unknown", "data",
                       "Public water is not mapped for this island lot.", "state_adu_water_wastewater"))
    if lc.principal_kind == "condo":
        cl.append(item("condo_approval", "Condominium association approval and declaration amendment", "blocker", "owner",
                       "", "city_adu_allowed_lots"))
    if any("nonconforming" in w for w in report.get("warnings") or []):
        cl.append(item("nonconformity", "Show the ADU does not increase the lot's nonconformity", "needed", "builder",
                       "Nonconforming lot (size or frontage).", "state_adu_nonconforming_lot"))

    # ------------------------------------------------------------------ status
    det, att = opts.get("adu_detached", {}), opts.get("adu_attached_or_internal", {})
    all_false = bool(opts) and all(o.get("allowed") is False for o in opts.values())
    no_adu = det.get("allowed") is False and att.get("allowed") is False
    gaps = []
    if allowed is None:
        gaps.append("whether an ADU is allowed at all")
    elif can.get("confidence", 0) < 0.5:
        gaps.append("key zoning rules are weakly verified or conflicting")
    if shoreland:
        gaps.append("shoreland setback line and per-unit standard")
    if flood:
        gaps.append("flood-zone limits and base flood elevation")
    if historic:
        gaps.append("historic review (Certificate of Appropriateness)")
    if island_septic or island_well:
        gaps.append("island septic/well")
    if any("nonconforming" in w for w in report.get("warnings") or []):
        gaps.append("nonconforming lot (the city must agree the project does not increase the nonconformity)")
    if not rec:
        gaps.append("no option is confident enough to recommend")
    if all_false or no_adu:
        status = "likely_blocked"
        why = ("Neither a detached nor an attached/internal ADU looks possible here"
               + (": " + "; ".join((det.get("blockers") or [])[:1] + (att.get("blockers") or [])[:1]) if det or att else "")
               + ". Talk to Permitting & Inspections before paying for design.")
    elif gaps:
        status = "needs_info"
        why = "Needs info before design: " + "; ".join(gaps) + "."
    else:
        status = "ready_to_design"
        why = (f"Ready to design: the recommended option ({rec['label'][0].lower() + rec['label'][1:]}) is allowed and fits by our analysis. "
               "Start with a survey and a pre-application check with Permitting & Inspections.")

    fees = focus.get("fees_estimate") or fees_from_cost(a.get("cost"))
    fees_out = {"low": fees["low"], "likely": fees["likely"], "high": fees["high"],
                "assumption_ids": fees["assumption_ids"]} if fees else None
    if fees_out:
        caveats.append("Fees: building permit (2014 Portland fee formula, inflated) plus impact/connection fees "
                       "(2018 base amounts; whether an ADU pays them is an open question). Estimates.")
    caveats.append("Typical durations are planning estimates, not published city review times.")
    conf = float(can.get("confidence") or 0.0)
    if status != "ready_to_design":
        conf = min(conf, 0.49)
    conf = min(conf, float(bu.get("confidence") or conf)) if status == "ready_to_design" else conf
    return {
        "summary": why,
        "status": status,
        "permit_path": path,
        "reviews_triggered": reviews,
        "checklist": cl,
        "fees_estimate": fees_out,
        "fees_for_option": focus.get("id"),
        "site_plan_pdf": None,
        "confidence": round(conf, 2),
        "confidence_label": confidence_label(round(conf, 2)),
        "caveats": caveats,
    }
