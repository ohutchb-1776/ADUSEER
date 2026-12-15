"""Rules engine: LotFacts + rules YAML (+ cost model) -> CONTRACT.md lot report.

Design
- Every rule value comes from RuleBook (rules/portland-maine-adu-rules.yaml); planning defaults from
  planning_defaults.yaml (labelled as such); dollar figures from lotcheck.costmodel.
- Each answer has a Tracker that records which rules were used / limiting, caveats and caps, and
  computes confidence = min(rule_conf of limiting rules) x data-quality factor (spec §4.3).
- A null limiting rule -> the dependent field is null, confidence <= 0.25, "We can't tell yet".
- Geometry is computed in EPSG:26856 feet and converted to EPSG:4326 GeoJSON only for output.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pyproj import Transformer
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry
import numpy as np
import shapely
from shapely.ops import unary_union

from lotcheck.costmodel import CostInputs, load_assumptions
from lotcheck.costmodel import run as run_costmodel

from .facts import LotFacts
from .geometry import (Constraint, Edge, as_polygonal, intersection, classify_edges, clear_path_width, compute_buildable,
                       centerline_fronts, corner_from_fronts, front_exclusion, largest_component, limiting_keys,
                       place_adu)
from .rules import REPO_ROOT, RuleBook, Tracker, confidence_label

ANALYSIS_SRID = 26856
DISCLAIMER = "Estimate only. Verify with the City of Portland Permitting & Inspections office before building."
PLANNING_PATH = Path(__file__).with_name("planning_defaults.yaml")
RAW_DIR = REPO_ROOT / "data" / "raw"

UNITS_BY_LAND_USE = {"SINGLE FAMILY": 1, "TWO FAMILY": 2, "THREE FAMILY": 3, "FOUR FAMILY": 4, "SEASONAL": 1,
                     "VACANT LAND": 0}
MULTI_LAND_USES = {"5 TO 10 FAMILY", "11 TO 20 FAMILY", "21 PLUS FAMILY", "MULTI-USE RESIDENTIAL",
                   "APARTMENT ROOMS", "ROOMING HOUSES"}
CONDO_LAND_USES = {"CONDOMINIUMS", "CONDO MASTER / COMMON ELEMENT"}
RESIDENTIAL_LAND_USES = set(UNITS_BY_LAND_USE) | MULTI_LAND_USES | CONDO_LAND_USES

# geometry step key -> rule id(s) behind it (for citations / limiting)
STEP_RULES = {
    "setback_front": ["city_zone_front_setback_ft"],
    "setback_side": ["city_zone_side_setback_accessory_small_ft", "city_adu_detached_setbacks"],
    "setback_rear": ["city_zone_rear_setback_accessory_small_ft", "city_adu_detached_setbacks"],
    "setback_corner_side": ["city_zone_corner_side_setback_ft"],
    "setback_through_rear": ["city_zone_rear_setback_accessory_small_ft", "city_zone_front_setback_ft"],
    "building_separation": ["city_adu_separation_from_principal"],
    "front_exclusion": ["city_adu_no_front_placement"],
    "shoreland_setback": ["shoreland_structure_setback_ft"],
    "resource_protection": ["shoreland_extent"],
    "shoreland_unconfirmed": ["shoreland_structure_setback_ft"],
    "flood_hazard": ["flood_permit_required", "flood_residential_elevation"],
}

_to_wgs84 = Transformer.from_crs(ANALYSIS_SRID, 4326, always_xy=True)


# --------------------------------------------------------------------------- context


@dataclass
class EngineContext:
    book: RuleBook
    planning: dict[str, dict]
    assumptions: Any
    data_versions: dict[str, str]

    def plan(self, pid: str) -> float | None:
        p = self.planning.get(pid)
        return None if p is None or p.get("value") is None else float(p["value"])


def load_context(rules_path: Path | str | None = None) -> EngineContext:
    book = RuleBook.load(rules_path) if rules_path else RuleBook.load()
    planning = {p["id"]: p for p in yaml.safe_load(PLANNING_PATH.read_text())}
    return EngineContext(book=book, planning=planning, assumptions=load_assumptions(),
                         data_versions=_data_versions(book))


@lru_cache(maxsize=1)
def _raw_versions() -> tuple[tuple[str, str], ...]:
    out = {}
    for meta in sorted(RAW_DIR.glob("*/*.meta.json")):
        try:
            d = json.loads(meta.read_text())
        except Exception:
            continue
        ts = d.get("downloaded_at") or d.get("retrieved_at")
        if ts:
            out.setdefault(meta.parent.name, str(ts)[:10])
    return tuple(sorted(out.items()))


def _data_versions(book: RuleBook) -> dict[str, str]:
    dv = dict(_raw_versions())
    dv["rules_yaml"] = str(book.meta.get("as_of", ""))
    try:
        cm = yaml.safe_load((REPO_ROOT / "config" / "cost_assumptions.yaml").read_text()).get("meta", {})
        dv["cost_assumptions"] = str(cm.get("as_of", ""))
    except Exception:
        pass
    return dv


# --------------------------------------------------------------------------- helpers


def to_geojson(g: BaseGeometry | None, ndigits: int = 7) -> dict | None:
    if g is None or g.is_empty:
        return None
    gj = mapping(shapely.transform(g, lambda xy: np.column_stack(_to_wgs84.transform(xy[:, 0], xy[:, 1]))))
    return _round_coords(gj, ndigits)


def _round_coords(obj, nd):
    if isinstance(obj, dict):
        return {k: _round_coords(v, nd) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round_coords(v, nd) for v in obj]
    if isinstance(obj, float):
        return round(obj, nd)
    return obj


def _r(x: float | None, nd: int = 0):
    if x is None:
        return None
    return int(round(x)) if nd == 0 else round(x, nd)


@dataclass
class EngineResult:
    report: dict
    buildable: Any  # BuildableResult
    principal: BaseGeometry | None
    lot_geom: BaseGeometry
    limiting_steps: list[str] = field(default_factory=list)
    debug: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- lot context


@dataclass
class LotContext:
    lot: LotFacts
    zone: str | None
    variant: str | None
    island_small_lot: bool
    principal_kind: str  # single|two|three|four|multi|condo|vacant|nonresidential|unknown
    existing_units: int | None
    public_water: bool | None
    public_sewer: bool | None
    dq: dict[str, float]
    warnings: list[str]
    land_use_note: str | None = None  # v1.1: principal kind inferred from living units (odd assessor class)


def _principal_kind(lot: LotFacts) -> tuple[str, int | None]:
    lu = (lot.land_use or "").upper()
    units = int(lot.living_units) if lot.living_units is not None else None
    if lu in CONDO_LAND_USES:
        return "condo", units
    if lu in MULTI_LAND_USES:
        return "multi", units
    if lu in UNITS_BY_LAND_USE:
        n = UNITS_BY_LAND_USE[lu]
        if lu == "VACANT LAND":
            return "vacant", 0
        return {1: "single", 2: "two", 3: "three", 4: "four"}[n], units if units else n
    if not lu:
        return "unknown", units
    return "nonresidential", units


def build_lot_context(lot: LotFacts, ctx: EngineContext) -> LotContext:
    book = ctx.book
    warnings: list[str] = []
    kind, units = _principal_kind(lot)
    land_use_note = None
    if kind == "nonresidential" and units and units > 0:
        # Assessor classes such as BENEVOLENT & CHARITABLE (a tax-exempt owner class) or RETAIL SERVICES on a
        # mixed-use building say little about the use; living units on record mean there is a residential use.
        n = int(units)
        kind = {1: "single", 2: "two", 3: "three", 4: "four"}.get(n, "multi")
        land_use_note = (f"The assessor lists this lot as '{(lot.land_use or '').lower()}' but records {n} living unit"
                         f"{'s' if n != 1 else ''}; we treated it as a {n}-unit residential lot. Confirm the legal use "
                         "with the city.")
        warnings.append(land_use_note)
    zone = lot.zone_code
    small = False
    variant = None
    small_rule = book.value("island_small_lots")
    if zone == "IR-2" and lot.land_area == "Peaks Island" and isinstance(small_rule, dict):
        # Existing IR-2 Peaks lots under 20,000 sf use the small-island-lot standards (Sec. 7.6.4(A)).
        std_min = book.zone_number("city_zone_min_lot_area_sqft", "IR-2", "standard")
        if std_min is not None and lot.area_sqft < std_min:
            small, variant = True, "small_island_lot"
    # public water / sewer
    if lot.is_island:
        public_water = lot.in_pwd_water_area
        public_sewer = True if lot.in_pwd_sewer_area else None  # outside the layer = unknown, not "no"
    else:
        public_water = True if lot.in_pwd_water_area or lot.in_pwd_water_area is None else lot.in_pwd_water_area
        public_sewer = True  # mainland: city collection system assumed (PWD layer is partial)
    # v1.1 corner fallback: street lines missed by the ROW-polygon test (paper streets, fabric gaps)
    if not lot.is_corner and lot.nearby_streets:
        lot.edges, notes = centerline_fronts(lot.geom, lot.edges, lot.nearby_streets, lot.neighbor_lines)
        lot.corner_notes = notes
        added = [e for e in lot.edges if e.front_source == "centerline"]
        if added:
            for e in added:
                lot.frontage_ft += e.geom.length
            streets = {}
            for e in lot.edges:
                if e.is_front and e.street:
                    streets[e.street] = streets.get(e.street, 0.0) + e.geom.length
            lot.front_streets = [{"street": k, "frontage_ft": round(v, 1)} for k, v in sorted(streets.items())]
            if corner_from_fronts(lot.edges):
                lot.is_corner = True
                warnings.append("Corner lot inferred from street centerlines (" + ", ".join(sorted({e.street.title() for e in added}))
                                + " has no mapped right-of-way polygon next to the lot): check which lot line the city "
                                "treats as the front.")
            elif len(streets) >= 2:
                lot.is_through = True
    # data-quality factors (spec 4.2)
    dq = {}
    if lot.assessor_sqft and lot.assessor_sqft > 0:
        mism = abs(lot.area_sqft - lot.assessor_sqft) / lot.assessor_sqft
        dq["parcel"] = 1.0 if mism <= 0.05 else 0.8 if mism <= 0.15 else 0.6
        if mism > 0.15:
            warnings.append(f"Mapped lot area ({lot.area_sqft:,.0f} sq ft) differs from the assessor's "
                            f"({lot.assessor_sqft:,.0f} sq ft) by {100 * mism:.0f}%.")
    else:
        dq["parcel"] = 0.8
    if lot.n_parts > 1:
        dq["parcel"] = min(dq["parcel"], 0.6)
        warnings.append("The parcel is drawn in more than one piece; check the lot lines with the city.")
    dq["zoning"] = 0.7 if lot.zone_share < 0.95 else 1.0
    if lot.zone_share < 0.95:
        others = ", ".join(f"{z['code']}" for z in lot.zones[1:])
        warnings.append(f"Split-zoned lot: {zone} covers {100 * lot.zone_share:.0f}% of the lot (also {others}). "
                        f"We used {zone}.")
    partial = [o for o in lot.overlays if 0 < o.sqft < 0.98 * lot.area_sqft]
    dq["overlay"] = 0.8 if partial else 1.0
    if not lot.buildings and kind not in ("vacant",):
        dq["buildings"] = 0.5
        warnings.append("No building footprints were found on this lot in the city layer.")
    else:
        dq["buildings"] = 1.0
    dq["streets"] = 1.0 if any(e.is_front for e in lot.edges) else 0.6
    if dq["streets"] < 1:
        warnings.append("We could not find which lot line faces a street (no abutting mapped street); "
                        "setbacks were applied as side setbacks.")
    if lot.address is None:
        warnings.append("No street address on record for this parcel.")
    return LotContext(lot=lot, zone=zone, variant=variant, island_small_lot=small, principal_kind=kind,
                      existing_units=units, public_water=public_water, public_sewer=public_sewer, dq=dq,
                      warnings=warnings, land_use_note=land_use_note)


def _dq(lc: LotContext, *keys: str) -> float:
    v = 1.0
    for k in keys:
        v *= lc.dq.get(k, 1.0)
    return max(0.3, v)


# --------------------------------------------------------------------------- overlays


def build_overlays(lc: LotContext, ctx: EngineContext) -> list[dict]:
    book, lot = ctx.book, lc.lot
    out = []

    def add(type_, name, effect, rule_id, geom=None, sqft=None):
        e = {"type": type_, "name": name, "effect": effect, "citation": book.citation(rule_id)}
        if sqft is not None:
            e["pct_of_lot"] = round(100 * sqft / lot.area_sqft, 1) if lot.area_sqft else None
        if geom is not None:
            e["geometry"] = to_geojson(geom)
        out.append(e)

    for o in lot.overlay("historic_district") + lot.overlay("historic_landmark"):
        label = "historic district" if o.type == "historic_district" else "historic landmark"
        add("historic", f"{o.name} ({label})",
            "Certificate of Appropriateness (historic preservation approval) required for a detached ADU or "
            "exterior changes; review is administrative up to 500 sq ft of new construction, Historic "
            "Preservation Board above that.", "historic_approval_required", o.geom, o.sqft)
    for o in lot.overlay("flood"):
        ve = o.name.upper().startswith("V")
        add("flood", f"FEMA flood zone {o.name}",
            ("Coastal high-hazard (VE) area: new construction must be elevated on posts/columns, landward of mean "
             "high tide, no structural fill, plus a V-Zone certificate. Not subtracted from the buildable area, "
             "but a very costly place to build." if ve else
             "Special Flood Hazard Area: a Flood Hazard Development Permit is required and the lowest floor must be "
             "at least 2 ft above base flood elevation. Shown hatched, not subtracted."),
            "flood_ve_coastal_ae" if ve else "flood_permit_required", o.geom, o.sqft)
    for o in lot.overlay("coastal_flood_resilience"):
        add("flood", "Coastal Flood Resilience Overlay (CFROZ)",
            "ADUs are 'critical uses' here: design flood elevation at least 1 ft above the sea-level-rise base "
            "flood elevation.", "flood_cfroz_adu_critical", o.geom, o.sqft)
    for o in lot.overlay("shoreland"):
        add("shoreland", "Shoreland Overlay",
            "Shoreland rules apply: structure setback from the water/wetland edge, 20% cap on non-vegetated "
            "surfaces in the shoreland part of the lot, and possibly per-unit lot area/shore frontage (unresolved).",
            "shoreland_structure_setback_ft", o.geom, o.sqft)
    for o in lot.overlay("resource_protection"):
        add("resource_protection", "Resource Protection subdistrict",
            "Resource Protection area: treated as unbuildable for a new ADU (subtracted). Confirm with the city.",
            "shoreland_extent", o.geom, o.sqft)
    if lot.is_island:
        sewer = ("inside the Portland Water District wastewater service area" if lc.public_sewer
                 else "public sewer not confirmed (may need a septic system)")
        add("island", lot.land_area or "Island",
            f"Island lot: island unit cap and island zone standards apply; {sewer}; "
            f"{'public water mapped' if lc.public_water else 'public water not confirmed (may need a well)'}; "
            "construction logistics by barge/ferry.", "island_max_units_per_lot")
    return out


# --------------------------------------------------------------------------- (a) can I build?


def answer_can_i(lc: LotContext, ctx: EngineContext, shoreland_site_clear: bool = False) -> dict:
    """shoreland_site_clear: the suggested detached-ADU spot lies outside the shoreland/RP part of the lot (from
    answer_where); then the unresolved shoreland per-unit question does not block the answer (validation fix 2)."""
    book, lot = ctx.book, lc.lot
    t = Tracker(book)
    zone = lc.zone
    adu_allowed: bool | None = None
    max_adus = max_total = None
    summary = None
    permitted = book.zone_raw("city_zone_permitted_dwelling_types", zone)
    kind = lc.principal_kind

    if zone is None:
        t.unknown = True
        t.use("city_adu_allowed_lots", True)
        summary = "We can't tell yet: we could not match this lot to a zoning district."
    elif kind == "condo":
        t.unknown = True
        t.use("city_adu_allowed_lots", True)
        t.caveat("Condominium: an added unit needs the condo association's approval and a change to the condo "
                 "declaration (spec EC-5). The paid report is not offered for condo lots.")
        summary = ("This lot is a condominium. Adding a unit needs the association's approval and changes to the "
                   "condo declaration, so we can't tell yet.")
    elif permitted is None:
        t.unknown = True
        t.use("city_zone_permitted_dwelling_types", True)
        t.use("city_adu_allowed_lots")
        summary = (f"We can't tell yet: zone {zone} has no residential use rules in our rules file "
                   "(it may be a contract, industrial, open-space or waterfront zone).")
    elif kind in ("nonresidential", "unknown"):
        t.unknown = True
        t.use("city_adu_allowed_lots", True)
        summary = (f"We can't tell yet: ADUs are accessory to a legal residential use, and the assessor lists this "
                   f"lot as '{(lot.land_use or 'unknown use').lower()}'.")
    else:
        if lc.land_use_note:
            t.caveat(lc.land_use_note)
            t.cap(0.74, "land use inferred from living units")
        # --- city ADU rules
        allowed_rule = book.value("city_adu_allowed_lots")
        t.use("city_adu_allowed_lots", True)
        cnt = book.value("city_adu_max_count")
        t.use("city_adu_max_count", True)
        if allowed_rule is None or cnt is None:
            t.unknown = True
            t.caveat("The city ADU rule value is missing in the rules file.")
        else:
            adu_allowed = bool(allowed_rule) if kind != "vacant" else None
            max_adus = int(cnt)
        # --- state floor for ADUs on 1-3 unit lots
        if kind in ("single", "two", "three") and book.value("state_adu_required") is not None:
            t.use("state_adu_required", True)
            max_adus = max(max_adus or 0, int(book.value("state_adu_required")))
            if adu_allowed is None and kind != "vacant":
                adu_allowed = True
        # --- dwelling types: RN-5/RN-6/B/TOD don't permit new 1-4 family
        single_ok = str(permitted.get("single", "")).startswith("P") or str(permitted.get("two", "")).startswith("P")
        if not single_ok:
            t.use("city_zone_permitted_dwelling_types", True)
            t.cap(0.49, "dwelling type")
            t.caveat(f"Zone {zone} does not permit new single- to four-family dwellings; whether an existing house "
                     "here can add units or ADUs is an open question for the city (rules oq_4).")
        # --- principal unit cap
        city_cap = book.zone_number("city_zone_max_units_per_lot", zone)
        if lot.is_island and book.value("island_max_units_per_lot") is not None and zone in (book.value("island_zones") or []):
            t.use("island_max_units_per_lot", True)
            city_cap = min(city_cap, float(book.value("island_max_units_per_lot"))) if city_cap else float(book.value("island_max_units_per_lot"))
        if city_cap is not None:
            t.use("city_zone_max_units_per_lot", True)
        else:
            t.caveat(f"No per-lot unit cap for zone {zone} in the rules file; total units can't be computed.")
        floor_v = book.value("state_min_units_per_lot")
        state_floor = None
        if isinstance(floor_v, dict):
            key = "growth_area_or_public_water_and_sewer" if (lc.public_water and lc.public_sewer) else "base"
            state_floor = floor_v.get(key)
            t.use("state_min_units_per_lot")
        if city_cap is not None and max_adus is not None:
            max_total = int(city_cap) + max_adus
            if state_floor and state_floor > max_total:
                max_total = int(state_floor)
                t.use("state_min_units_per_lot", True)
                t.caveat("The state minimum (30-A M.R.S. sec. 4364-A) allows more units than the city cap here; "
                         "state law governs.")
        # --- vacant lot
        if kind == "vacant":
            t.caveat("Vacant lot: an ADU is accessory to a principal home, so it can be added with or after a "
                     "principal dwelling. Totals below count all homes allowed on the lot.")
        # --- nonconforming lot (EC-4)
        _nonconforming(lc, ctx, t)
        # --- shoreland per-unit rule (EC-3)
        if (lot.overlay("shoreland") or lot.overlay("resource_protection")) and shoreland_site_clear:
            t.use("state_adu_shoreland")
            t.cap(0.74, "shoreland lot")
            t.caveat("Part of the lot is in the shoreland zone. The suggested ADU spot is outside it, so the unresolved "
                     "shoreland per-unit lot area/frontage question (rules oq_10) should not apply; an ADU inside the "
                     "shoreland part would need that answered first.")
        elif lot.overlay("shoreland") or lot.overlay("resource_protection"):
            t.use("state_adu_shoreland")
            r = book.get("shoreland_per_unit_lot_area_frontage")
            t.promote("shoreland_per_unit_lot_area_frontage")
            if r is None or r.value is None:
                adu_allowed, max_adus, max_total = None, None, None
                t.unknown = True
                t.caveat("Shoreland lot: state rules may require a minimum lot area and shore frontage PER dwelling "
                         "unit (DEP Ch. 1000), counted only inside the shoreland zone. Portland's code has no such "
                         "standard and the DEP rule could not be read, so we can't tell yet (rules oq_10). State law "
                         "says ADUs cannot be banned outright in the shoreland zone, but they must meet shoreland rules.")
                if lot.overlay("resource_protection"):
                    t.caveat("Part of the lot is in the Resource Protection subdistrict, where new structures are "
                             "generally not allowed.")
            else:
                # audit 2026-12-15: rule filled from secondary sources ({tidal|non_tidal: {lot_area_sqft_per_unit,
                # shore_frontage_ft_per_unit}}). Only the lot area on the shoreland portion is checked; tidal vs
                # non-tidal and shore frontage are not in our data.
                v = r.value if isinstance(r.value, dict) else {}
                tid = (v.get("tidal") or {}).get("lot_area_sqft_per_unit")
                non = (v.get("non_tidal") or {}).get("lot_area_sqft_per_unit") or tid
                ftid = (v.get("tidal") or {}).get("shore_frontage_ft_per_unit")
                shore_sqft = sum(o.sqft for o in lot.overlay("shoreland")) or sum(o.sqft for o in lot.overlay("resource_protection"))
                units_after = (lc.existing_units or 1) + 1
                conflicted = bool(book.conflicts_for(["shoreland_per_unit_lot_area_frontage"]))
                vals = (f"{r.code_section}: {tid:,.0f} sq ft and {ftid or 0:g} ft of shore frontage per dwelling unit "
                        f"next to tidal water ({non:,.0f} sq ft non-tidal), per a secondary source") if tid else ""
                if tid is None:
                    adu_allowed, max_adus, max_total = None, None, None
                    t.unknown = True
                    t.caveat("A shoreland per-unit rule exists but its value has no lot area per unit.")
                elif shore_sqft < units_after * tid:
                    if conflicted:
                        adu_allowed, max_adus, max_total = None, None, None
                        t.unknown = True
                        t.caveat(f"Shoreland lot: {vals}, would need {units_after * tid:,.0f} sq ft in the shoreland zone "
                                 f"for {units_after} units; this lot has about {shore_sqft:,.0f} sq ft there. But Portland's "
                                 "own shoreland article (Ch. 14 Art. 11) has no per-unit standard, and the city has issued "
                                 "ADU permits on shoreland lots this small, so the sources disagree and we can't tell yet "
                                 "(rules oq_10). State law says ADUs cannot be banned outright in the shoreland zone.")
                    else:
                        adu_allowed, max_adus = False, 0
                        max_total = lc.existing_units
                        summary = (f"An ADU is likely not allowed here: the shoreland rule ({vals}) needs "
                                   f"{units_after * tid:,.0f} sq ft of lot inside the shoreland zone for {units_after} "
                                   f"units, and this lot has about {shore_sqft:,.0f} sq ft. State law bars an outright "
                                   "ban on shoreland ADUs, but an ADU must still meet the shoreland rules.")
                elif shore_sqft < units_after * non:
                    adu_allowed, max_adus, max_total = None, None, None
                    t.unknown = True
                    t.caveat(f"Shoreland lot: {vals}. The lot's shoreland area ({shore_sqft:,.0f} sq ft) meets the tidal "
                             "minimum but not the non-tidal one, and our data can't tell which applies here (rules oq_10).")
                else:
                    t.cap(0.74, "shoreland lot")
                    t.caveat(f"Shoreland lot: the shoreland part ({shore_sqft:,.0f} sq ft) meets the per-unit lot area "
                             f"minimum ({vals}) for {units_after} units. Shore frontage per unit was not checked (no "
                             "shoreline frontage data).")
                if lot.overlay("resource_protection"):
                    t.caveat("Part of the lot is in the Resource Protection subdistrict, where new structures are "
                             "generally not allowed.")
        # --- historic (EC-2)
        if lot.overlay("historic_district") or lot.overlay("historic_landmark"):
            t.use("historic_approval_required")
            t.use("historic_review_level")
            t.cap(0.74, "historic review")
            t.caveat("Historic district/landmark: a Certificate of Appropriateness is required before a detached "
                     "ADU or exterior changes (administrative review up to 500 sq ft, Historic Preservation Board "
                     "above). This adds review time; it does not by itself prohibit an ADU.")
        # --- flood (EC-10)
        floods = lot.overlay("flood")
        if floods:
            t.use("flood_permit_required")
            t.use("flood_residential_elevation")
            zones_ = sorted({o.name for o in floods})
            t.caveat(f"Part of the lot ({100 * sum(o.sqft for o in floods) / lot.area_sqft:.0f}%) is in FEMA flood "
                     f"zone {', '.join(zones_)}: a Flood Hazard Development Permit and elevated construction are needed "
                     "there. The city could also exempt flood-zone lots from the state ADU mandate (not adopted as of "
                     "the rules file date).")
            t.use("state_adu_flood_exemption_option")
            if any(z.upper().startswith("V") for z in zones_):
                t.use("flood_ve_coastal_ae")
                t.cap(0.74, "VE zone")
        if lot.overlay("coastal_flood_resilience"):
            t.use("flood_cfroz_adu_critical")
        # --- island (EC-1)
        if lot.is_island:
            t.cap(0.74, "island")
            t.use("state_adu_water_wastewater")
            t.use("island_unsewered_lot_size")
            if not lc.public_sewer:
                t.caveat("Island lot: public sewer is not confirmed here. An ADU may need a septic system designed by "
                         "a licensed site evaluator, and the lot must meet the state minimum lot size law if unsewered.")
            else:
                t.caveat("Island lot inside the Portland Water District wastewater service area; confirm a sewer "
                         "connection is available at this street.")
            if not lc.public_water:
                t.caveat("Public water is not confirmed for this island lot; a well test may be needed.")
            if lc.island_small_lot:
                t.use("island_small_lots")
        # --- state flood/no-owner-occupancy notes
        t.use("city_adu_owner_occupancy")
        principal_cap = int(city_cap) if city_cap is not None else None
        if summary is None:
            summary = _can_i_summary(lc, adu_allowed, max_adus, max_total, t, principal_cap)

    existing = lc.existing_units
    additional = None
    if max_total is not None and existing is not None:
        additional = max(0, max_total - existing)
    if zone is None or kind in ("condo", "nonresidential", "unknown") or permitted is None:
        principal_cap = None
    add_principal = None
    if principal_cap is not None and existing is not None and max_total is not None:
        add_principal = max(0, principal_cap - existing)
    conf = t.confidence(_dq(lc, "parcel", "zoning", "overlay"))
    if t.unknown and "can't tell" not in summary.lower():
        summary = "We can't tell yet: " + summary[0].lower() + summary[1:]
    return {
        "summary": summary,
        "adu_allowed": adu_allowed,
        "max_adus": max_adus,
        "max_total_units": max_total,
        "existing_units": existing,
        "additional_units": additional,
        # v1.1: split of additional_units (the principal-unit cap excludes ADUs, Sec. 6.2.3(B))
        "max_principal_units": principal_cap if max_total is not None else None,
        "additional_principal_units": add_principal,
        "additional_adus": max_adus if max_total is not None else None,
        "principal_structure": kind,
        "confidence": conf,
        "confidence_label": confidence_label(conf),
        "citations": t.citations(),
        "caveats": t.caveats,
    }


def _can_i_summary(lc, adu_allowed, max_adus, max_total, t, principal_cap=None) -> str:
    if adu_allowed is None and lc.principal_kind == "vacant" and max_total:
        return (f"This vacant lot likely allows up to {max_total} homes in total, including up to {max_adus} ADUs "
                "once there is a principal home (estimate).")
    if adu_allowed is None:
        return "We can't tell yet whether an ADU is allowed here."
    if not adu_allowed:
        return "An ADU is likely not allowed on this lot."
    rng = f"1–{max_adus} ADUs" if max_adus and max_adus > 1 else "1 ADU"
    if not max_total:
        return f"Yes, your lot likely allows {rng}."
    if principal_cap is not None and lc.existing_units is not None and principal_cap + (max_adus or 0) == max_total:
        add_p = max(0, principal_cap - lc.existing_units)
        more = (f"up to {add_p} more principal home{'s' if add_p != 1 else ''} plus " if add_p else "no more principal homes, but ")
        return (f"Yes, your lot likely allows {rng}. The lot is capped at {principal_cap} principal homes (ADUs are not "
                f"counted); with {lc.existing_units} on record, that means {more}up to {max_adus} "
                f"ADU{'s' if (max_adus or 0) != 1 else ''} ({max_total} homes in total).")
    tot = f" (up to {max_total} homes in total"
    if lc.existing_units is not None:
        tot += f", so about {max(0, max_total - lc.existing_units)} more than the {lc.existing_units} on record)"
    else:
        tot += ")"
    return f"Yes, your lot likely allows {rng}{tot}."


def _nonconforming(lc: LotContext, ctx: EngineContext, t: Tracker) -> None:
    book, lot, zone = ctx.book, lc.lot, lc.zone
    v = lc.variant
    if zone == "IR-1":
        v = "public_water" if lc.public_water else "no_public_water"
    elif zone == "IR-2":
        v = "small_island_lot_peaks" if lc.island_small_lot else "standard"
    elif zone == "I-B":
        v = "public_water_and_sewer" if (lc.public_water and lc.public_sewer) else "no_public_water_and_sewer"
    min_area = book.zone_number("city_zone_min_lot_area_sqft", zone, v)
    fv = "small_island_lot" if lc.island_small_lot else ("standard" if zone == "IR-2" else None)
    min_front = book.zone_number("city_zone_min_street_frontage_ft", zone, fv)
    reasons = []
    if min_area is not None and lot.area_sqft < min_area:
        reasons.append(f"lot area {lot.area_sqft:,.0f} sq ft is below the zone minimum of {min_area:,.0f} sq ft")
        t.use("city_zone_min_lot_area_sqft")
    if min_front is not None and lot.frontage_ft and lot.frontage_ft < min_front:
        reasons.append(f"street frontage {lot.frontage_ft:.0f} ft is below the zone minimum of {min_front:.0f} ft")
        t.use("city_zone_min_street_frontage_ft")
    if reasons:
        lc.warnings.append("nonconforming lot: " + "; ".join(reasons) + ".")
        t.use("state_adu_nonconforming_lot")
        t.caveat("Nonconforming lot (" + "; ".join(reasons) + "). State law allows an ADU on a nonconforming lot "
                 "if it does not make the nonconformity worse; the city decides.")
        for c in book.conflicts_for(["city_zone_min_lot_area_sqft"]):
            if zone in ("RN-1", "RN-2") and lot.area_sqft >= 5000:
                t.caveat(f"Sources disagree ({c['id']}): the state may cap minimum lot size at 5,000 sq ft for lots on "
                         "public water and sewer, which would make this lot conforming; confirm with the city.")


# --------------------------------------------------------------------------- (b) where?


def _setbacks(lc: LotContext, ctx: EngineContext, t: Tracker) -> dict[str, float | None]:
    book, zone, v = ctx.book, lc.zone, lc.variant
    detached_rule = book.get("city_adu_detached_setbacks")
    use_small = detached_rule is not None and book.applies_to_zone("city_adu_detached_setbacks", zone)
    front = book.zone_number("city_zone_front_setback_ft", zone, v)
    if use_small:
        side = book.zone_number("city_zone_side_setback_accessory_small_ft", zone, v)
        rear = book.zone_number("city_zone_rear_setback_accessory_small_ft", zone, v)
    else:
        side = book.zone_number("city_zone_side_setback_principal_ft", zone, (v + "_each") if v else None)
        rear = book.zone_number("city_zone_rear_setback_principal_ft", zone, v)
    corner = book.zone_number("city_zone_corner_side_setback_ft", zone, v)
    return {"front": front, "side": side, "rear": rear, "corner_side": corner, "use_small_accessory": use_small}


def answer_where(lc: LotContext, ctx: EngineContext, can_i: dict) -> tuple[dict, Any, list[str], BaseGeometry | None, dict]:
    book, lot = ctx.book, lc.lot
    t = Tracker(book)
    sb = _setbacks(lc, ctx, t)
    STEP_RULES = dict(globals()["STEP_RULES"])  # per-call copy; adjusted below
    if not sb["use_small_accessory"]:
        STEP_RULES["setback_side"] = ["city_zone_side_setback_principal_ft"]
        STEP_RULES["setback_rear"] = ["city_zone_rear_setback_principal_ft"]
    else:
        STEP_RULES["setback_side"] = ["city_zone_side_setback_accessory_small_ft", "city_adu_detached_setbacks"]
        STEP_RULES["setback_rear"] = ["city_zone_rear_setback_accessory_small_ft", "city_adu_detached_setbacks"]

    # --- classify lot lines and assign setbacks
    frontage = {}
    for e in lot.edges:
        if e.is_front and e.street:
            frontage[e.street] = frontage.get(e.street, 0.0) + e.geom.length
    edges = [Edge(geom=e.geom, is_front=e.is_front, street=e.street, front_source=e.front_source) for e in lot.edges]
    edges, front_street = classify_edges(lot.geom, edges, lot.street_name, lot.is_corner, frontage)
    unknown_setbacks = []
    for name in ("front", "side", "rear"):
        if sb[name] is None:
            unknown_setbacks.append(name)
    corner_note = None
    for e in edges:
        if e.kind == "front":
            e.setback_ft = sb["front"] or 0.0
        elif e.kind == "corner_side":
            if sb["corner_side"] is not None:
                e.setback_ft = sb["corner_side"]
            else:
                e.setback_ft = sb["front"] or 0.0
                corner_note = ("corner-lot rule not verified: no corner-side setback is listed for this zone, so we "
                               "applied the front setback on both street sides (conservative).")
        elif e.kind == "through_rear":
            e.setback_ft = sb["rear"] or 0.0
        elif e.kind == "rear":
            e.setback_ft = sb["rear"] or 0.0
        else:
            e.setback_ft = sb["side"] or 0.0
    if corner_note:
        t.caveat(corner_note)
        STEP_RULES["setback_corner_side"] = ["city_zone_corner_side_setback_ft", "city_zone_front_setback_ft"]
    else:
        STEP_RULES["setback_corner_side"] = ["city_zone_corner_side_setback_ft"]
    if sb["front"] is None:
        t.caveat(f"No numeric front setback for zone {lc.zone} in the rules file (e.g. a build-to zone); none was "
                 "applied, but a detached ADU still cannot sit in front of the house.")
    if sb["side"] is None or sb["rear"] is None:
        t.unknown = True
        t.caveat(f"Side/rear setbacks for zone {lc.zone} are not in the rules file, so we can't draw the buildable area reliably.")
    if lc.dq["streets"] < 1:
        t.caveat("No street-facing lot line was found, so all lot lines got side setbacks; the front-yard rule could "
                 "not be applied.")

    # --- principal building, separation
    principal = lot.buildings[0].geom if lot.buildings else None
    if len(lot.buildings) >= 2:
        t.caveat(f"{len(lot.buildings)} buildings on this lot; we assumed the largest "
                 f"({lot.buildings[0].footprint_sqft:,.0f} sq ft) is your main house. All are kept clear of.")
    sep_rule = book.get("city_adu_separation_from_principal")
    sep = sep_rule.value if sep_rule is not None else None
    planning_sep = False
    if sep is None:
        sep = ctx.plan("planning_min_building_separation_ft") or 0.0
        planning_sep = True
    constraints: list[Constraint] = []
    if lot.buildings:
        geom = unary_union([b.geom.buffer(float(sep)) for b in lot.buildings])
        constraints.append(Constraint("building_separation", f"existing buildings + {float(sep):g} ft separation", geom,
                                      STEP_RULES["building_separation"]))
    # --- front-yard exclusion
    fx = None
    if book.value("city_adu_no_front_placement"):
        fronts = [e for e in edges if e.kind in ("front", "through_rear")]
        fx = front_exclusion(lot.geom, principal, fronts)
        if fx is not None and not fx.is_empty:
            constraints.append(Constraint("front_exclusion", "between the house and the front lot line", fx,
                                          STEP_RULES["front_exclusion"]))
    elif book.get("city_adu_no_front_placement") is not None:
        t.caveat("The 'not in front of the house' rule value is missing; the front-yard area is not excluded.")
    # --- overlays
    if lot.overlay("resource_protection"):
        rp = unary_union([o.geom for o in lot.overlay("resource_protection") if o.geom is not None])
        constraints.append(Constraint("resource_protection", "Resource Protection area", rp, STEP_RULES["resource_protection"]))
    if lot.overlay("shoreland"):
        sv = book.value("shoreland_structure_setback_ft")
        ssb = None
        if isinstance(sv, dict):
            ssb = sv.get(lc.zone, sv.get("default"))
        elif isinstance(sv, (int, float)):
            ssb = sv
        if ssb and lot.shoreline is not None and not lot.shoreline.is_empty:
            constraints.append(Constraint("shoreland_setback", f"{float(ssb):g} ft shoreland setback from the water's edge",
                                          intersection(lot.shoreline.buffer(float(ssb)), lot.geom),
                                          STEP_RULES["shoreland_setback"]))
            t.caveat(f"Shoreland setback ({float(ssb):g} ft) measured from an approximate water line (soil-survey water "
                     "polygons / island coastline), not a surveyed high-water line or wetland edge.")
        elif ssb:
            # The setback line can't be drawn. The shoreland part is NOT subtracted (validation: approved ADUs sit
            # there); it is flagged as 'needs shoreland review' and the ADU is placed outside it when possible.
            t.use("shoreland_structure_setback_ft")
            t.caveat(f"Shoreland lot: a {float(ssb):g} ft setback from the high-water line / wetland edge applies, but "
                     "no water line was found near this lot in our data. The shoreland part of the buildable area is "
                     "marked 'needs shoreland review' (a surveyor must locate that line).")
    if lot.overlay("flood"):
        fl = unary_union([o.geom for o in lot.overlay("flood") if o.geom is not None])
        constraints.append(Constraint("flood_hazard", "FEMA flood zone (left out of the drawn area)", fl,
                                      STEP_RULES["flood_hazard"]))
        t.use("flood_permit_required")
        t.caveat("FEMA flood-zone areas are left out of the drawn buildable area and shown hatched. Building there is "
                 "not banned, but needs a Flood Hazard Development Permit and elevated, flood-resistant construction "
                 "(lowest floor at least 2 ft above base flood elevation).")
    if lot.overlay("historic_district") or lot.overlay("historic_landmark"):
        t.use("historic_approval_required")
        t.caveat("Historic district: placement, size and design need a Certificate of Appropriateness.")

    min_w = ctx.plan("planning_min_adu_width_ft")
    min_sqft = book.value("state_adu_min_size")
    t.use("state_adu_min_size")
    res = compute_buildable(lot.geom, edges, constraints, min_w, min_sqft)
    lim = limiting_keys(lot.geom, edges, constraints, min_w, min_sqft, res)
    for k in lim:
        for rid in STEP_RULES.get(k, []):
            t.use(rid, True)
    for s in res.steps:
        for rid in STEP_RULES.get(s["key"], []):
            t.use(rid)
    if planning_sep and lot.buildings:
        t.use("city_adu_separation_from_principal", "building_separation" in lim, planning_default=True)
        t.cap(0.49, "planning separation")
        t.caveat(f"Building separation of {float(sep):g} ft is a planning assumption, not a code rule (the city's "
                 "required separation is unknown; rules oq_7).")
    t.caveat(f"Parts narrower than {min_w:g} ft are dropped (planning assumption, not a code rule).")
    if fx is not None and not fx.is_empty:
        t.caveat("The area between the house and the front lot line is excluded (Sec. 6.6.2(A)(9)); exactly how the "
                 "city draws 'between' is an open question (rules oq_6).")

    # --- numbers shown, not drawn
    height = book.value("city_adu_detached_max_height")
    max_height = None
    if isinstance(height, dict):
        max_height = height.get("default_ft")
    elif isinstance(height, (int, float)):
        max_height = height
    t.use("city_adu_detached_max_height")
    cov = book.zone_number("city_zone_max_lot_coverage_pct", lc.zone, lc.variant)
    t.use("city_zone_max_lot_coverage_pct")
    exempt = book.value("city_adu_coverage_density_exempt")
    cov_exempt = isinstance(exempt, dict) and "max_lot_coverage" in (exempt.get("exempt_from") or [])
    if cov_exempt:
        t.use("city_adu_coverage_density_exempt")
    # ADU size cap: ratio x largest principal unit GFA (GFA estimated from footprint x stories / units)
    ratio_v = book.value("city_adu_max_size")
    ratio = ratio_v.get("ratio_of_largest_principal_unit_gfa") if isinstance(ratio_v, dict) else None
    gfa = None
    size_dq = 1.0
    if principal is not None and lot.stories:
        units = max(1, lc.existing_units or 1)
        gfa = lot.buildings[0].footprint_sqft * lot.stories / units
        size_dq = 0.6
    max_size = None
    if ratio is not None and gfa is not None:
        max_size = ratio * gfa
        agg = book.value("city_adu_detached_aggregate_max")
        if isinstance(agg, dict) and agg.get("max_ratio_of_principal_structure_gfa"):
            max_size = min(max_size, agg["max_ratio_of_principal_structure_gfa"] * lot.buildings[0].footprint_sqft * lot.stories)
            t.use("city_adu_detached_aggregate_max")
        t.caveat(f"ADU size cap = {ratio:.2f} x the largest home's floor area. We estimated that floor area as "
                 f"{gfa:,.0f} sq ft (footprint x {lot.stories:g} stories"
                 + (f" / {lc.existing_units} units" if (lc.existing_units or 1) > 1 else "") + "); the assessor's "
                 "real floor area may differ.")
    else:
        t.caveat("We can't tell the ADU size cap yet: it is 2/3 of the main home's floor area, and the floor area "
                 "(or number of stories) for this lot is not in our data.")
    t.use("city_adu_max_size")
    # landscaped open space (ADUs are NOT exempt)
    os_pct = book.zone_number("city_zone_min_landscaped_open_space_pct", lc.zone, lc.variant)
    os_allow = None
    if os_pct is not None:
        used = sum(b.footprint_sqft for b in lot.buildings) + lot.impervious_sqft
        os_allow = max(0.0, lot.area_sqft * (1 - os_pct / 100.0) - used)
        t.use("city_zone_min_landscaped_open_space_pct")
    terms = {
        "largest_buildable_component_sqft": res.largest_component_sqft,
        "max_adu_size_sqft_one_story": _r(max_size),
        "open_space_allowance_sqft": _r(os_allow),
        "lot_coverage_allowance_sqft": None if cov_exempt else (_r(cov / 100 * lot.area_sqft - sum(b.footprint_sqft for b in lot.buildings)) if cov is not None else None),
    }
    cands = {k: v for k, v in terms.items() if v is not None}
    max_fp = min(cands.values()) if cands else None
    limiting_term = min(cands, key=cands.get) if cands else None
    if limiting_term == "max_adu_size_sqft_one_story":
        t.use("city_adu_max_size", True)
    if limiting_term == "open_space_allowance_sqft":
        t.use("city_zone_min_landscaped_open_space_pct", True)
        t.caveat("Landscaped open space limits the ADU footprint here (ADUs are exempt from lot coverage but not from "
                 "open space). Paved/gravel areas come from 2010 aerial mapping and may be out of date.")
    if res.area_sqft <= 0:
        max_fp = 0
    if t.unknown:
        max_fp = None if max_fp else max_fp
    # v1.1: the drawn area is only "estimated" when can_i is known; otherwise it is "unconfirmed"
    status = "unconfirmed" if can_i.get("adu_allowed") is None else "estimated"
    if status == "unconfirmed":
        t.cap(0.25, "can_i unknown")
        t.caveat("We can't tell yet whether an ADU is allowed on this lot at all (see 'Can I build?'), so the drawn area "
                 "is unconfirmed: it shows where an ADU could go only if the open question is answered favourably.")
    # v1.1: proposed ADU placement - rear part of the buildable area, as close to the house as allowed
    ref = ctx.plan("planning_reference_adu_sqft") or 600
    fronts_line = unary_union([e.geom for e in edges if e.kind == "front"]) if any(e.kind == "front" for e in edges) else None
    placement = None
    shore = unary_union([o.geom for o in lot.overlay("shoreland") + lot.overlay("resource_protection")
                         if o.geom is not None]) if (lot.overlay("shoreland") or lot.overlay("resource_protection")) else None
    in_shore = None
    if res.area_sqft > 0 and max_fp and min_sqft and max_fp >= min_sqft:
        size = min(float(max_fp), ref)
        if shore is not None and not shore.is_empty:
            outside = as_polygonal(res.area.difference(shore.buffer(0.5)))
            placement = place_adu(outside, principal, fronts_line, size, min_w or 12.0, min_sqft) if outside.area >= (min_sqft or 0) else None
            in_shore = False if placement is not None else None
        if placement is None:
            placement = place_adu(res.area, principal, fronts_line, size, min_w or 12.0, min_sqft)
            if placement is not None and shore is not None:
                in_shore = placement.geom.intersection(shore).area > 1.0
    proposed = None
    if placement is not None:
        proposed = {
            "geometry": to_geojson(placement.geom),
            "footprint_sqft": _r(placement.footprint_sqft),
            "width_ft": placement.width_ft, "depth_ft": placement.depth_ft,
            "distance_to_house_ft": placement.distance_to_house_ft,
            "distance_to_front_line_ft": placement.distance_to_front_ft,
            "behind_house": placement.behind_house,
            "in_shoreland": in_shore,
            "utility_run_ft": placement.distance_to_house_ft,
            "method": ("Planning sketch, not a design: a rectangle (about 1:1.5) inside the buildable area, behind the "
                       "house where possible and as close to it as the separation allows, to keep the utility trench "
                       "short. Utility run = straight-line distance house wall to ADU wall."),
        }
    dq = _dq(lc, "parcel", "streets", "buildings", "overlay") * (size_dq if limiting_term == "max_adu_size_sqft_one_story" else 1.0)
    conf = t.confidence(dq)

    biggest = max(res.steps, key=lambda s: s["removed_sqft"]) if res.steps else None
    if res.area_sqft <= 0:
        summary = (f"We found no spot for a detached ADU that meets the setbacks and rules; the biggest constraint is "
                   f"{biggest['label'] if biggest else 'the lot size'}. An attached or internal ADU may still be "
                   "possible: ask the city.")
    else:
        lim_txt = {"largest_buildable_component_sqft": "the shape of the open area",
                   "max_adu_size_sqft_one_story": "the ADU size cap (2/3 of the main home)",
                   "open_space_allowance_sqft": "the landscaped open-space minimum",
                   "lot_coverage_allowance_sqft": "lot coverage"}.get(limiting_term, "")
        fp = f"; a one-story ADU footprint of up to about {max_fp:,.0f} sq ft likely fits (limited by {lim_txt})" if max_fp else ""
        out = [s_["label"] for s_ in res.steps if s_["key"] in ("flood_hazard", "shoreland_unconfirmed", "shoreland_setback",
                                                                 "resource_protection") and s_["removed_sqft"] > 1]
        excl = f" Left out of the drawn area: {', '.join(out)}." if out else ""
        if shore is not None and res.area_sqft > 0:
            sh = intersection(res.area, shore).area
            if sh > 1:
                excl += (f" About {sh:,.0f} sq ft of it is in the shoreland zone and needs shoreland review"
                         + ("; the suggested ADU spot is outside it." if in_shore is False else "."))
        if status == "unconfirmed":
            summary = (f"Unconfirmed: if an ADU is allowed here at all (we can't tell yet), about {res.area_sqft:,.0f} sq ft "
                       f"of the lot could be buildable for a detached ADU{fp}.{excl}")
        else:
            summary = f"About {res.area_sqft:,.0f} sq ft of the lot is likely buildable for a detached ADU{fp}.{excl}"
    where = {
        "summary": summary,
        "buildable_area": to_geojson(res.area) if res.area_sqft > 0 else None,
        "buildable_area_sqft": _r(res.area_sqft) if res.area_sqft > 0 else 0,
        "max_adu_footprint_sqft": _r(max_fp),
        "setbacks_ft": {"front": sb["front"], "side": sb["side"], "rear": sb["rear"], "corner_side": sb["corner_side"]},
        "max_lot_coverage_pct": cov,
        "max_lot_coverage_applies_to_adu": not cov_exempt,
        "max_height_ft": max_height,
        "max_adu_size_sqft": _r(max_size),
        # AC-38 decision: floor area is never in our data, so a non-null cap is always an estimate
        "max_adu_size_is_estimate": max_size is not None,
        "footprint_terms": terms,
        "footprint_limited_by": limiting_term,
        "removed_by_step": res.steps,
        "limiting_constraints": lim,
        "front_street": front_street,
        "front_exclusion_area": to_geojson(fx) if fx is not None and not fx.is_empty else None,
        "buildable_area_status": status,
        "shoreland_review_area": (to_geojson(intersection(res.area, shore)) if shore is not None and res.area_sqft > 0
                                  and intersection(res.area, shore).area > 1 else None),
        "shoreland_review_sqft": (_r(intersection(res.area, shore).area) if shore is not None and res.area_sqft > 0 else None),
        "proposed_adu": proposed,
        "confidence": conf,
        "confidence_label": confidence_label(conf),
        "citations": t.citations(),
        "caveats": t.caveats,
    }
    access = _access(lot, edges, res.area, ctx)
    access["constraints"] = constraints  # reused by best_use (second principal building)
    access["min_w"], access["min_sqft"] = min_w, min_sqft
    return where, res, lim, principal, access


def _access(lot: LotFacts, edges: list[Edge], buildable: BaseGeometry, ctx: EngineContext) -> dict:
    """Spec FR-D4 access check: truck path width from the street and crane reach to the buildable area."""
    fronts = unary_union([e.geom for e in edges if e.is_front]) if any(e.is_front for e in edges) else None
    note_tail = " Overhead wires, trees and street width were not checked."
    if fronts is None or buildable is None or buildable.is_empty:
        return {"crane_ok": None, "side_yard_clearance_ft": None,
                "note": "Access could not be checked (no street-facing lot line or no buildable area)." + note_tail}
    bldgs = unary_union([b.geom for b in lot.buildings]) if lot.buildings else None
    width = clear_path_width(lot.geom, bldgs, fronts, buildable)
    reach = ctx.plan("planning_access_max_crane_reach_ft")
    min_path = ctx.assumptions.scalar("modular_min_side_clearance_ft")
    dist = buildable.distance(fronts)
    path_ok = width is not None and width >= min_path
    reach_ok = reach is not None and dist <= reach
    crane_ok = bool(path_ok or reach_ok)
    note = (f"Clear path from the street about {width:g} ft wide (truck needs {min_path:g} ft); buildable area starts "
            f"{dist:.0f} ft from the street (crane reach assumed {reach:g} ft). "
            + ("Crane/truck access looks possible." if crane_ok else "Neither a truck path nor crane reach looks possible; "
               "a larger crane over the house or site-built construction is likely.") + note_tail)
    return {"crane_ok": crane_ok, "side_yard_clearance_ft": width, "distance_to_street_ft": round(dist, 1), "note": note}


# --------------------------------------------------------------------------- (c-e) cost and earnings


def rules_notes(lc: LotContext, ctx: EngineContext) -> dict[str, list[str]]:
    b = ctx.book
    notes: dict[str, list[str]] = {"all": [], "long_term": [], "mid_term": [], "voucher": [], "owner_swap": []}
    str_ids = ["str_definition", "str_adu_counts_noo", "str_new_adu_cap_exemption", "str_tenant_occupied_moratorium"]
    str_ids += ["str_peaks_island"] if lc.lot.land_area == "Peaks Island" else (["str_noo_mainland_cap", "str_single_family_rule"] if not lc.lot.is_island else [])
    notes["all"].append("Short-term rentals (under 30 days) are not modelled. Current rules: "
                        + " | ".join(b.note(i) for i in str_ids if b.get(i)))
    rent = [b.note("rent_exempt_categories", "Rent control: ADUs and units in owner-occupied 2-4 unit buildings are "
                   "exempt from rent-increase limits but must still register"),
            b.note("rent_registration"), b.note("rent_tenant_protections")]
    if lc.principal_kind in ("two", "three") or (lc.existing_units or 0) in (2, 3):
        rent.append("This lot already has 2-3 units: the owner-occupied 2-4 unit exemption may apply to the main "
                    "building if the owner lives there"
                    + (f" (our owner-occupancy proxy from the tax mailing address says {'yes' if lc.lot.owner_occupied_proxy else 'no'}; "
                       "verify)" if lc.lot.owner_occupied_proxy is not None else "") + ".")
    notes["long_term"] += rent
    notes["mid_term"] += [b.note("str_definition", "Furnished stays of 30+ days are long-term rentals, outside the STR "
                                 "ordinance"), "Whether rent control covers furnished 30+ day stays is not verified."] + rent[:1]
    notes["voucher"] += [b.note("rent_exempt_categories", "Publicly subsidized rents are exempt from rent-increase limits; "
                                "whether a tenant-based voucher counts is an open question (rules oq_17)"),
                         b.note("rent_tenant_protections")]
    notes["owner_swap"] += [b.note("state_adu_no_owner_occupancy"), b.note("str_adu_counts_noo"), rent[0]]
    return notes


def site_premiums(lc: LotContext, where: dict | None = None) -> dict:
    """Cost-model site premium flags from lot facts (v1.1)."""
    lot = lc.lot
    flood_build = False
    if where is not None and lot.overlay("flood"):
        steps = {s["key"]: s for s in where.get("removed_by_step") or []}
        flood_build = (where.get("buildable_area_sqft") or 0) <= 0 and (steps.get("flood_hazard", {}).get("removed_sqft") or 0) > 0
    return dict(island=bool(lot.is_island), island_septic=bool(lot.is_island and not lc.public_sewer),
                island_well=bool(lot.is_island and not lc.public_water),
                historic=bool(lot.overlay("historic_district") or lot.overlay("historic_landmark")),
                flood_zone_build=flood_build)


def answer_cost_and_earnings(lc: LotContext, ctx: EngineContext, where: dict, access: dict) -> tuple[dict, dict]:
    ref = ctx.plan("planning_reference_adu_sqft") or 600
    fp = where.get("max_adu_footprint_sqft")
    min_size = ctx.book.value("state_adu_min_size") or 190
    caveats = []
    if fp and fp >= min_size:
        sqft = min(float(fp), ref)
    else:
        sqft = ref
        caveats.append(f"No detached ADU footprint fits by our analysis; costs are shown for a reference "
                       f"{ref:g} sq ft unit only.")
    bedrooms = 1 if sqft >= 450 else 0
    spr = ctx.book.value("state_adu_sprinklers")
    sprinkler = False if isinstance(spr, dict) and spr.get("required_if_structure_units_gt", 0) >= 1 else None
    nb = rules_notes(lc, ctx)
    common = dict(adu_sqft=sqft, bedrooms=bedrooms, depth_to_bedrock_in=lc.lot.depth_to_bedrock_in,
                  crane_ok=access.get("crane_ok"), side_yard_clearance_ft=access.get("side_yard_clearance_ft"),
                  sprinkler_required=sprinkler, **site_premiums(lc, where))
    prop = where.get("proposed_adu") or {}
    if prop.get("utility_run_ft") is not None:
        common["utility_run_ft"] = prop["utility_run_ft"]
    runs = {bt: run_costmodel(CostInputs(build_type=bt, **common), ctx.assumptions, rules_notes=nb)
            for bt in ("site_built", "modular")}
    best = min(runs, key=lambda k: runs[k]["cost"]["likely"])
    cost = dict(runs[best]["cost"])
    earnings = dict(runs[best]["earnings"])
    other = "modular" if best == "site_built" else "site_built"
    cost["alternatives"] = [{"build_type": other, "low": runs[other]["cost"]["low"],
                             "likely": runs[other]["cost"]["likely"], "high": runs[other]["cost"]["high"]}]
    cost["access"] = {**cost.get("access", {}), "crane_ok": access.get("crane_ok"),
                      "note": access["note"] + " " + cost.get("access", {}).get("note", "")}
    if sprinkler is False:
        cost["citations"] = cost.get("citations", []) + [ctx.book.citation("state_adu_sprinklers")]
    # ledge context from SSURGO
    soils = lc.lot.soils
    if lc.lot.depth_to_bedrock_in is None:
        names = ", ".join(sorted({s.get("muname") or "" for s in soils if (s.get("pct") or 0) >= 15})) or "no soil map unit"
        if any(("urban" in (s.get("muname") or "").lower() or "made land" in (s.get("muname") or "").lower()
                or "cut and fill" in (s.get("muname") or "").lower()) for s in soils):
            caveats.append("Soil maps don't cover your lot well (urban/made land). A test pit or a local builder's "
                           "knowledge is the best check for ledge.")
        else:
            caveats.append(f"SSURGO records no bedrock depth for the soils mapped here ({names}); we treat ledge as "
                           "unknown rather than assume none. A test pit is the best check.")
    lot = lc.lot
    if lot.is_island:
        caveats.append("Island lot: barge/ferry logistics" + (", a septic system" if common.get("island_septic") else "")
                       + (" and a well" if common.get("island_well") else "") + " are included as analyst estimates.")
    if lot.overlay("historic_district") or lot.overlay("historic_landmark"):
        caveats.append("Historic review (Certificate of Appropriateness) design and materials are included as an analyst "
                       "estimate; review time is not priced.")
    if lot.overlay("flood") and not common.get("flood_zone_build"):
        caveats.append("The ADU is assumed outside the FEMA flood zone (flood areas are left out of the drawn buildable "
                       "area); building inside it would add elevated, flood-resistant construction.")
    elif common.get("flood_zone_build"):
        caveats.append("No buildable area remains outside the FEMA flood zone, so flood-resistant construction is included "
                       "(analyst estimate).")
    cost["caveats"] = caveats + list(cost.get("caveats", []))
    if caveats and cost.get("confidence") is not None and (lot.is_island or lot.overlay("flood")):
        cost["confidence"] = round(min(cost["confidence"], 0.49), 2)
        cost["confidence_label"] = confidence_label(cost["confidence"])
    cost["reference_adu_sqft"] = sqft
    return cost, earnings


# --------------------------------------------------------------------------- entry point


def evaluate(lot: LotFacts, ctx: EngineContext, generated_at: str | None = None) -> EngineResult:
    lc = build_lot_context(lot, ctx)
    can_i = answer_can_i(lc, ctx)
    where, res, lim, principal, access = answer_where(lc, ctx, can_i)
    if can_i["adu_allowed"] is None and (lot.overlay("shoreland") or lot.overlay("resource_protection")) \
            and (where.get("proposed_adu") or {}).get("in_shoreland") is False:
        can_i = answer_can_i(lc, ctx, shoreland_site_clear=True)
        where, res, lim, principal, access = answer_where(lc, ctx, can_i)
    cost, earnings = answer_cost_and_earnings(lc, ctx, where, access)
    if can_i["adu_allowed"] is False:
        cost["caveats"].insert(0, "An ADU is likely not allowed here; costs are for reference only.")
    zone_name = None
    zone_cit = ctx.book.citation("city_zone_permitted_dwelling_types")
    report = {
        "lot_id": lot.lot_id,
        "address": lot.address,
        "parcel_id": lot.parcel_id,
        "lot": {"geometry": to_geojson(lot.geom), "area_sqft": _r(lot.area_sqft), "frontage_ft": _r(lot.frontage_ft, 1),
                "is_corner": lot.is_corner, "is_through": lot.is_through, "land_use": lot.land_use,
                "land_area": lot.land_area, "front_streets": lot.front_streets,
                "lot_lines": [{"kind": e.kind, "street": e.street, "setback_ft": e.setback_ft, "length_ft": round(e.geom.length, 1),
                               "is_street": bool(e.is_front), "street_source": ("centerline" if e.front_source == "centerline"
                                                                               else "row_polygon" if e.is_front else None),
                               "geometry": to_geojson(e.geom)}
                              for e in res.edges],
                "corner_notes": lot.corner_notes},
        "zone": {"code": lot.zone_code, "name": zone_name or (lot.zone_code or "unknown"),
                 "share_of_lot": round(lot.zone_share, 3), "other_zones": [z["code"] for z in lot.zones[1:]],
                 "citation": zone_cit},
        "overlays": build_overlays(lc, ctx),
        "existing_buildings": [{"geometry": to_geojson(b.geom), "footprint_sqft": _r(b.footprint_sqft),
                                "is_principal": i == 0} for i, b in enumerate(lot.buildings)],
        "answers": {"can_i": can_i, "where": where, "cost": cost, "earnings": earnings,
                    "best_use": None, "permit_readiness": None},  # v1.1, filled in below
        "warnings": lc.warnings,
        "disclaimer": DISCLAIMER,
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_versions": ctx.data_versions,
    }
    # v1.1 answers (CONTRACT.md scope change): separate modules over the finished report
    from .best_use import answer_best_use
    from .permit_readiness import answer_permit_readiness

    report["answers"]["best_use"] = answer_best_use(report, lc, ctx, res, access, principal)
    report["answers"]["permit_readiness"] = answer_permit_readiness(report, lc, ctx)
    return EngineResult(report=report, buildable=res, principal=principal, lot_geom=lot.geom, limiting_steps=lim,
                        debug={"access": {k: v for k, v in access.items() if k != "constraints"}})
