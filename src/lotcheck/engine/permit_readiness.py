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
    # Spec FR-G4: planning_board is never emitted; the checklist says it is not required (with the effective date).
    pb = _in_effect(book, "state_no_planning_board_adu", on)
    if book.verification("state_no_planning_board_adu") == "conflicting":
        caveats.append("Sources disagree on the state bar on Planning Board review; confirm with the city.")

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
    ov_names = ", ".join(sorted({o["type"] for o in report.get("overlays") or []})) or "none"
    bsq = where.get("buildable_area_sqft") or 0
    gfa_known = bool(where.get("max_adu_size_sqft"))
    sewer_status = "unknown" if (lot.is_island and not lc.public_sewer) else "needed"
    cl = [item("zone_confirmed", "Zoning allows an ADU on this lot (zone " + str(lot.zone_code) + ")", zone_status, "rule",
               can.get("summary", ""), (can.get("citations") or [{}])[0].get("rule_id") or "city_adu_allowed_lots"),
          item("overlays_checked", "Overlays checked (historic, shoreland, flood, island)", "have", "data",
               f"Found: {ov_names}. From city/FEMA layers; wetlands and streams are not mapped in our data.",
               "shoreland_extent"),
          item("buildable_area", "Buildable area for the planned unit",
               "have" if (bsq > 0 and where.get("buildable_area_status") == "estimated") else
               ("unknown" if bsq > 0 else ("needed" if focus.get("id") in ("adu_attached_or_internal", "convert_to_duplex") else "blocker")),
               "data", where.get("summary", ""), "city_adu_detached_setbacks"),
          # spec AC-38 (coordinator decision 2026-12-15): floor area is never in our data, so it is a normal
          # "needed" item from the owner/builder, not a status gap; the size cap is shown as an estimate.
          item("principal_gfa", "Existing building gross floor area (sets the 2/3 ADU size cap)", "needed", "owner",
               ("Owner or builder to measure. Until then the ADU size cap is an ESTIMATE from footprint x stories; "
                "the assessor's floor area was not in our data." if gfa_known else
                "Owner or builder to measure: no floor-area data for this lot, so the ADU size cap is unknown."),
               "city_adu_max_size"),
          item("existing_units", "Existing dwelling units", "have" if lc.existing_units is not None else "unknown", "data",
               f"Assessor: {lc.existing_units} unit(s), land use '{(lot.land_use or 'unknown').lower()}'.",
               "city_zone_max_units_per_lot"),
          item("street_access", "Frontage on an accepted street of adequate width", "unknown", "data",
               "Accepted-street status is not in our data.", "city_adu_street_access"),
          item("sewer_available", "Sewer available (capacity + connection), written verification before the CO",
               sewer_status, "owner", "Public sewer not confirmed on this island lot: septic design needed."
               if sewer_status == "unknown" else "Mainland lots are assumed sewered; the city may require a new lateral.",
               "state_adu_water_wastewater"),
          item("water_service", "Water service (Portland Water District) or a well test",
               "unknown" if (lot.is_island and not lc.public_water) else "needed", "owner",
               "Public water is not mapped for this island lot." if (lot.is_island and not lc.public_water) else
               "Branch or new service; check PWD fees.", "state_adu_water_wastewater"),
          item("boundary_survey", "Boundary survey (lot lines, existing buildings, setbacks)", "needed", "builder",
               "Our lot lines come from the city parcel map, which is not a survey.", "city_adu_detached_setbacks"),
          item("site_plan_preliminary", "Preliminary site plan (PDF)", "needed", "data",
               "Generated by Lot Check at export; becomes 'have' once the PDF exists.", None),
          item("floor_plans_elevations", "Floor plans and elevations", "needed", "builder", "Designer/builder.", "city_adu_permit"),
          item("owner_authorization", "Owner authorization to apply", "needed", "owner", "", "city_adu_permit"),
          item("owner_occupancy", "Owner occupancy", "have", "rule",
               "Not required: state law bars an owner-occupancy requirement for ADUs, and Portland has none.",
               "state_adu_no_owner_occupancy"),
          item("building_separation", "Required separation between the ADU and the house", "unknown", "rule",
               f"No zoning separation found; we used a {ctx.plan('planning_min_building_separation_ft') or 0:g} ft planning "
               "assumption (built ADUs in Portland sit 2.7-6 ft from other buildings). Ask at the pre-application meeting.",
               "city_adu_separation_from_principal")]
    pbr = book.get("state_no_planning_board_adu")
    if pbr is not None:
        eff = pbr.raw.get("effective_date")
        cl.append(item("planning_board_not_required", "Planning Board review not required", "have", "rule",
                       f"State law bars Planning Board review for ADUs and for 4 or fewer units in one structure (in effect "
                       f"{eff}; the c.733 ADU-specific wording applies from 2027-07-01). Portland permits ADUs with a "
                       "building permit." + ("" if pb else " Effective date is after the report date; ask the city."),
                       "state_no_planning_board_adu"))
    ledge = (a.get("cost") or {}).get("ledge", {}).get("risk")
    if focus.get("id") in ("adu_attached_or_internal", "convert_to_duplex"):
        cl.append(item("ledge", "Ledge (bedrock) at the building spot", "have", "data",
                       "Not applicable: the planned unit is inside or attached to the existing house (an attached addition "
                       "still needs footings; check ledge if you add on).", None))
        cl.append(item("crane_access", "Crane/truck access to the building spot (modular)", "have", "data",
                       "Not applicable: no modular box is set for an interior/attached unit.", None))
    else:
        cl.append(item("ledge", "Ledge (bedrock) at the building spot",
                       "have" if ledge == "low" else "needed", "builder",
                       f"Soil-map ledge risk: {ledge}." + ("" if ledge == "low" else " A test pit is advised."),
                       {"rule_id": "data_ssurgo_depth_to_bedrock", "code_section": "USDA NRCS SSURGO depth to bedrock (1:24,000)",
                        "source_url": "https://sdmdataaccess.nrcs.usda.gov/", "verification": "data"}))
        crane = ((a.get("cost") or {}).get("access") or {}).get("crane_ok")
        cl.append(item("crane_access", "Crane/truck access to the building spot (modular)",
                       "have" if crane else ("needed" if crane is False else "unknown"), "data",
                       "From our clear-path and crane-reach check; overhead wires and trees not checked.",
                       {"rule_id": "planning_access_max_crane_reach_ft", "code_section": "Planning assumption (not a code rule)",
                        "source_url": "", "verification": "unverified"}))
    if historic:
        cl.append(item("historic_coa_application", "Certificate of Appropriateness application (massing, materials, windows)",
                       "needed", "builder", "Interior-only work not visible from a public way is exempt.",
                       "historic_approval_required"))
    if shoreland:
        cl.append(item("shoreland_permit", "Shoreland review: surveyed high-water line / wetland edge and per-unit standard",
                       "unknown", "rule",
                       "Portland's per-unit lot area/shore frontage rule in the shoreland zone is unresolved.",
                       "shoreland_per_unit_lot_area_frontage"))
    if flood:
        cl.append(item("flood_permit_and_elevation_certificate", "Flood Hazard Development Permit and elevation certificate",
                       "needed", "builder", "Needed for any structure in the flood zone; also confirms the ADU spot is outside it.",
                       "flood_permit_required"))
    if island_septic:
        cl.append(item("septic_design", "Septic design by a licensed site evaluator (public sewer not confirmed)",
                       "needed", "builder", "", "state_adu_water_wastewater"))
    sv = opts.get(bu.get("site_visit_option_id") or "")
    if sv or focus.get("feasibility_basis") == "layout_unverified":
        cl.append(item("interior_layout_site_visit", "Site visit: check the house for convertible space (basement, attic, "
                       "garage), egress, stairs and headroom", "needed", "builder",
                       "Our data cannot see inside the house. " + (f"'{sv['label']}' may beat the recommendation if the "
                       "layout works." if sv else "The evaluated option depends on the interior layout."), "city_adu_forms"))
    if lc.principal_kind == "condo":
        cl.append(item("condo_association_approval", "Condominium association approval and declaration amendment",
                       "blocker", "owner", "", "city_adu_allowed_lots"))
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
        gaps.append("no option is confident enough to recommend" + (
            f" ({sv['label'][0].lower() + sv['label'][1:]} is worth checking on a site visit)" if sv else ""))
    blockers_cl = [c for c in cl if c["status"] == "blocker" and c["id"] != "buildable_area"]
    if all_false or no_adu or blockers_cl:
        status = "likely_blocked"
        if blockers_cl and not (all_false or no_adu):
            why = ("Likely blocked: " + "; ".join(c["item"].lower() for c in blockers_cl)
                   + ". Resolve this before paying for design.")
        else:
            why = ("Neither a detached nor an attached/internal ADU looks possible here"
                   + (": " + "; ".join((det.get("blockers") or [])[:1] + (att.get("blockers") or [])[:1]) if det or att else "")
                   + ". Talk to Permitting & Inspections before paying for design.")
    elif gaps:
        status = "needs_info"
        why = "Needs info before design: " + "; ".join(gaps) + "."
        if not rec:
            why += " (Checklist and fees shown for a detached ADU.)"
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
    # spec FR-G8: min(evaluated option confidence, rules behind triggered reviews); not-ready statuses capped low
    conf = float(focus.get("confidence") if focus.get("confidence") is not None else (can.get("confidence") or 0.0))
    for r in reviews:
        rid = (r.get("citation") or {}).get("rule_id")
        if rid and book.get(rid) is not None:
            conf = min(conf, book.conf(rid))
    if status != "ready_to_design":
        conf = min(conf, 0.49)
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
