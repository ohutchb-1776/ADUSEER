"""Validation: compare the rules engine against real ADU building permits (Portland, ME, issued 2022+).

Run:  uv run python validation/run_validation.py [--limit N] [--out-dir validation]

Inputs (read-only):
- data/raw/portland_permits/units_constructed_2015_2025.geojson  (city "Units Constructed (2015-2025)" layer)
- PostGIS loaded by `python -m lotcheck.pipeline load` (lc.* and raw.buildings)
- the engine (lotcheck.engine), called through its Python API, unchanged

Outputs:
- validation/results.csv   one row per ADU permit
- validation/accuracy.md   generated tables (agreement + Wilson 95% CI, by zone/overlay/confidence/type, disagreements,
                           footprint-in-buildable-area check)

Ground truth: a permit for an ADU was issued, so the city allowed an ADU on that lot. The engine "agrees" when
can_i.adu_allowed is True. A null ("we can't tell yet") or False is a disagreement. See docs/validation.md for the
method, the permit filter and its uncertainty.
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from shapely import wkb
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from lotcheck.engine.engine import evaluate, load_context  # noqa: E402
from lotcheck.engine.facts import load_lot  # noqa: E402
from lotcheck.pipeline.db import connect  # noqa: E402

PERMITS = REPO / "data" / "raw" / "portland_permits" / "units_constructed_2015_2025.geojson"
SINCE = date(2022, 1, 1)
RULES_CHANGE = date(2024, 12, 4)  # city ADU code rewrite effective date (rules YAML city_adu_* effective_date)
SRID = 26856

# --------------------------------------------------------------------------- permit selection

ADU_TEXT = re.compile(r"\bADUs?\b|accessory dwelling|accesory dwelling|accessary dwelling|accessory unit", re.I)
# Records that match the text filter or ADU flag but are not ADUs (reviewed by hand; see docs/validation.md).
EXCLUDE = {}

# ADU type, hand-coded from Permit_Description for the 2022+ records (2026-12-14 snapshot). Values:
#   detached_new        new detached ADU building
#   detached_conversion existing detached accessory building (garage, carriage house, shed) converted
#   attached_or_internal addition, attached garage, basement/attic/floor of the house
#   garage_unclear      "garage" without saying attached/detached -> decided from footprints (2+ buildings = detached)
#   unknown             legalization / after-the-fact with no physical description
# type_certainty: high (description says so) | medium (inferred) | low (contradictory record)
ADU_TYPE = {
    "BLDR2021-02512": ("attached_or_internal", "high"),   # 23 Alba: attached garage -> ADU
    "BLDR2021-02511": ("attached_or_internal", "high"),   # 369 Capisic: 2nd floor of house
    "BLDR2021-02427": ("detached_new", "medium"),          # 741 Stevens: rebuild garage with ADU
    "BLDR2021-02578": ("garage_unclear", "medium"),        # 716 Washington Ave: portion of garage
    "BLDC2022-02637": ("unknown", "low"),                  # 91 Forest Ave: after-the-fact ADU
    "BLDR2022-02828": ("attached_or_internal", "high"),   # 27 Pierce: addition
    "BLDR2022-02683": ("detached_new", "high"),           # 47 Bailey: detached ADU
    "BLDR2022-03062": ("detached_conversion", "high"),    # 107 Brackett Ave: shed -> ADU
    "BLDR2022-03008": ("detached_new", "low"),             # 454 Capisic: ADU flag, text says new SFD + garage
    "BLDC2022-02863": ("attached_or_internal", "medium"), # 161 Rowe: unpermitted 3rd unit -> ADU
    "BLDR2022-03154": ("detached_conversion", "high"),    # 63 Alba: detached garage
    "BLDR2022-03182": ("detached_new", "high"),           # 141 Dorothy: detached 729 sf
    "BLDR2022-03108": ("garage_unclear", "medium"),        # 10 Swan: garage -> ADU
    "BLDR2023-03355": ("garage_unclear", "medium"),        # 49 Hawthorne: upper floor of garage structure
    "BLDR2023-03359": ("detached_new", "high"),           # 97 Capisic: separate garage/ADU
    "BLDR2022-03219": ("detached_new", "high"),           # 24 Alderbrook: new ADU, primary to remain
    "BLDR2023-03503": ("attached_or_internal", "high"),   # 60 Garrison: attached ADU
    "BLDR2023-03713": ("unknown", "low"),                  # 211 Ocean: legalize existing ADU
    "BLDR2023-03736": ("attached_or_internal", "medium"), # 95 West St: change of use to 2-family
    "BLDR2024-04111": ("detached_conversion", "high"),    # 86 Morning: carriage house
    "BLDR2024-04230": ("detached_conversion", "medium"),  # 100 Pleasant: carriage house -> residence
    "BLDR2024-04153": ("detached_new", "medium"),          # 25 Motley: ADU on same parcel, New SF class
    "BLDR2024-04302": ("attached_or_internal", "high"),   # 92 Luther: attached via mudroom
    "BLDR2024-04540": ("detached_new", "high"),           # 70 Skylark: detached 799 sf
    "BLDR2024-04256": ("garage_unclear", "medium"),        # 6 Samuel: converted garage
    "BLDR2024-04586": ("detached_new", "high"),           # 234 Prospect: modular ADU on new foundation
    "BLDR2024-04696": ("detached_new", "high"),           # 42 Codman: detached 460 sf
    "BLDR2024-04592": ("attached_or_internal", "medium"), # 18 Central Ave: SFD + 2 ADUs as 3 townhomes
    "BLDR2024-04358": ("detached_conversion", "high"),    # 14 Orchard: detached garage
    "BLDR2024-04809": ("attached_or_internal", "high"),   # 36 Luther: addition
    "BLDR2025-05237": ("garage_unclear", "medium"),        # 186 Lane: space above garage
    "BLDR2025-05249": ("detached_new", "high"),           # 34 Revere: 12x20 ADU (2nd)
    "BLDR2025-05248": ("detached_new", "high"),           # 34 Revere: 12x20 ADU on slab
    "BLDR2025-05510": ("detached_new", "high"),           # 24 Pitt: detached ADU
    "BLDC2025-04988": ("detached_conversion", "high"),    # 170 State: carriage house
    "BLDR2025-05636": ("attached_or_internal", "medium"), # 118 Greenwood: legalize 2nd unit + basement
    "BLDC2025-04995": ("garage_unclear", "medium"),        # 75 Douglass: first-floor garage
    "BLDC2025-04834": ("attached_or_internal", "high"),   # 25 W Kidder: attic
}


def _type_from_text(txt: str) -> tuple[str, str]:
    """Fallback for records not in ADU_TYPE (future snapshots)."""
    t = txt.lower()
    if re.search(r"carriage house|detached garage|\bshed\b|barn", t):
        return "detached_conversion", "medium"
    if re.search(r"detached|separate", t):
        return "detached_new", "medium"
    if re.search(r"attached|addition|basement|attic|floor of|within|interior|existing (single|home|house)", t):
        return "attached_or_internal", "medium"
    if "garage" in t:
        return "garage_unclear", "low"
    return "unknown", "low"


def _first_date(s) -> date | None:
    if not s:
        return None
    for part in re.split(r"[;\n]", str(s)):
        part = part.strip()
        for fmt in ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d"):
            try:
                return datetime.strptime(part, fmt).date()
            except ValueError:
                pass
    return None


@dataclass
class Permit:
    permit_no: str
    address: str
    cbl: str | None
    lon: float
    lat: float
    issue_date: date | None
    issue_date_source: str
    adu_flag: int
    text_match: bool
    selection: str  # adu_flag+text | adu_flag_only | text_only
    adu_count: int
    adu_type: str
    type_certainty: str
    existing_units: int | None
    work_class: str
    status: str
    sqft: float | None
    zone_in_permit: str | None
    historic_in_permit: str | None
    description: str


def select_permits(path: Path = PERMITS, since: date = SINCE) -> list[Permit]:
    feats = json.loads(path.read_text())["features"]
    out = []
    for f in feats:
        p = f["properties"]
        desc = " ".join(str(p.get(k) or "") for k in ("Permit_Description", "F_Project_Name_or__Description", "Notes"))
        flag = int(p.get("ADU") or 0)
        text = bool(ADU_TEXT.search(desc))
        if not (flag or text):
            continue
        num = " ".join(str(p.get("Permit__Application__Number") or "").split())
        num = re.split(r"\s+Building", num)[0].strip()
        if num in EXCLUDE:
            continue
        d = _first_date(p.get("Permit_Issue_Date"))
        src = "Permit_Issue_Date"
        if d is None and p.get("Approval_Year"):
            d, src = date(int(p["Approval_Year"]), 1, 1), "Approval_Year"
        if d is None or d < since:
            continue
        typ, cert = ADU_TYPE.get(num) or _type_from_text(desc)
        g = f["geometry"]["coordinates"]
        sq = str(p.get("Square_Feet") or "").split(";")[0].replace(",", "").strip()
        try:
            sqft = float(sq) or None
        except ValueError:
            sqft = None
        out.append(Permit(
            permit_no=num, address=" ".join(str(p.get("Main_Address") or "").split()), cbl=p.get("CBL"),
            lon=g[0], lat=g[1], issue_date=d, issue_date_source=src, adu_flag=flag, text_match=text,
            selection="adu_flag+text" if flag and text else "adu_flag_only" if flag else "text_only",
            adu_count=max(flag, 1), adu_type=typ, type_certainty=cert,
            existing_units=p.get("Number_of_Existing_Units"), work_class=(p.get("Work_Class") or "").strip(),
            status=(p.get("Permit_Status") or "").strip(), sqft=sqft, zone_in_permit=p.get("ReCodeZone"),
            historic_in_permit=p.get("Historic_District"), description=" ".join((p.get("Permit_Description") or "").split())))
    out.sort(key=lambda x: (x.issue_date, x.permit_no))
    return out


# --------------------------------------------------------------------------- parcel match

_ADDR_ABBR = {"STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "LANE": "LN", "DRIVE": "DR", "COURT": "CT",
              "PLACE": "PL", "TERRACE": "TER", "BOULEVARD": "BLVD", "WEST": "W", "EAST": "E", "NORTH": "N", "SOUTH": "S"}


def normalize_address(a: str) -> str:
    a = re.sub(r"\(.*?\)", " ", a.upper())
    a = re.sub(r"[.,]", " ", a)
    return " ".join(_ADDR_ABBR.get(w, w) for w in a.split())


def match_parcel(conn, pm: Permit) -> tuple[str | None, str, str]:
    """Return (lot_id, method, note). Point-in-parcel in EPSG:26856, then CBL, then address."""
    rows = conn.execute(
        """SELECT p.lot_id, f.parcel_id FROM lc.parcels p JOIN lc.lot_facts f USING (lot_id)
           WHERE ST_Contains(p.geom, ST_Transform(ST_SetSRID(ST_MakePoint(%s,%s),4326),%s))
           ORDER BY ST_Area(p.geom) ASC""", (pm.lon, pm.lat, SRID)).fetchall()
    cbl = " ".join((pm.cbl or "").split())
    if rows:
        lot_id, pid = rows[0]
        note = ""
        if cbl and " ".join((pid or "").split()) != cbl:
            known = conn.execute("SELECT 1 FROM lc.lot_facts WHERE regexp_replace(parcel_id,'\\s+',' ','g') = %s",
                                 (cbl,)).fetchone()
            note = (f"point parcel {' '.join(pid.split())} != permit CBL {cbl}"
                    + ("" if known else " (permit CBL not in parcel layer)"))
        return lot_id, "point_in_parcel", note
    if cbl:
        r = conn.execute("SELECT lot_id FROM lc.lot_facts WHERE regexp_replace(parcel_id,'\\s+',' ','g') = %s",
                         (cbl,)).fetchone()
        if r:
            return r[0], "cbl", "point outside all parcels"
    a = normalize_address(pm.address)
    r = conn.execute("SELECT lot_id FROM lc.lot_facts WHERE upper(address) = %s ORDER BY area_sqft DESC LIMIT 1",
                     (a,)).fetchone()
    if r:
        return r[0], "address", "point outside all parcels; CBL not found"
    # nearest parcel within 50 ft as last resort
    r = conn.execute(
        """SELECT lot_id, ST_Distance(geom, pt) FROM lc.parcels,
                  ST_Transform(ST_SetSRID(ST_MakePoint(%s,%s),4326),%s) pt
           WHERE ST_DWithin(geom, pt, 50) ORDER BY 2 LIMIT 1""", (pm.lon, pm.lat, SRID)).fetchone()
    if r:
        return r[0], "nearest_50ft", f"{r[1]:.0f} ft from point"
    return None, "unmatched", ""


# --------------------------------------------------------------------------- footprints

def lot_footprints(conn, lot_id: str) -> list[dict]:
    """All mapped buildings with >= 50% of their area inside the lot, including 'proposed' ones the pipeline drops
    (new ADUs are often drawn as proposed). Demolished / canceled are excluded."""
    rows = conn.execute(
        """WITH p AS (SELECT geom FROM lc.parcels WHERE lot_id = %s),
           b AS (SELECT r.fid, coalesce(nullif(trim(r.props->>'BLDGSTATUS'),''),'existing') AS status,
                        lc.clean_poly(r.geom) AS g FROM raw.buildings r, p
                 WHERE ST_Intersects(ST_Transform(r.geom, %s), p.geom))
           SELECT b.fid, b.status, ST_AsBinary(b.g), ST_Area(b.g) FROM b, p
           WHERE b.g IS NOT NULL AND b.status IN ('existing','proposed')
             AND ST_Area(ST_Intersection(b.g, p.geom)) >= 0.5 * ST_Area(b.g)
           ORDER BY ST_Area(b.g) DESC""", (lot_id, SRID)).fetchall()
    return [{"fid": f, "status": s, "geom": wkb.loads(bytes(g)), "sqft": a} for f, s, g, a in rows]


def pick_adu_footprint(fps: list[dict], pm: Permit, taken: set[int]) -> tuple[dict | None, str]:
    """The ADU = a non-principal building (principal = largest). Prefer the one whose area is closest to the
    permit's square feet (or half of it, for two-story). Returns (footprint, note)."""
    cands = [f for f in fps[1:] if f["sqft"] >= 100 and f["fid"] not in taken]
    if not cands:
        return None, "no secondary building >= 100 sq ft mapped on the lot"
    if pm.sqft and pm.sqft > 50:
        best = min(cands, key=lambda f: min(abs(f["sqft"] - pm.sqft), abs(f["sqft"] - pm.sqft / 2)))
        note = f"closest to permit {pm.sqft:.0f} sq ft"
    else:
        best, note = cands[0], "largest secondary building"
    if len(cands) > 1:
        note += f" ({len(cands)} candidates)"
    return best, note


# --------------------------------------------------------------------------- engine

def overlay_tags(report: dict) -> list[str]:
    tags = sorted({o["type"] for o in report.get("overlays") or []})
    return tags


def classify_cant_tell(can_i: dict) -> tuple[str, str, str]:
    """Return (category, cause_detail, fix_owner) for a non-'yes' engine answer."""
    s = (can_i.get("summary") or "").lower()
    kind = can_i.get("principal_structure")
    if "zoning district" in s:
        return "data_zone_missing", "lot not matched to a zoning district", "pipeline/data"
    if kind == "condo":
        return "data_condo_land_use", "assessor land use is condominium -> engine stops at 'association approval'", "engine+rules"
    if "no residential use rules" in s:
        return "rule_missing_zone", "zone absent from city_zone_permitted_dwelling_types", "rules YAML"
    if kind in ("nonresidential", "unknown"):
        return "data_land_use", "assessor land use is not residential/unknown", "data (assessor) / engine"
    if any("shoreland" in c.lower() for c in can_i.get("caveats", [])) and can_i.get("adu_allowed") is None:
        # audit 2026-12-15: the rule now has a secondary DEP value; "can't tell" means the lot fails it while the
        # city/DEP conflict (conf_shoreland_per_unit, oq_10) is open
        return ("rule_conflict_shoreland", "shoreland_per_unit_lot_area_frontage: lot fails the secondary DEP per-unit "
                "minimum, but Portland Art. 11 has none (conflict open) -> can't tell", "rules YAML / city (oq_10)")
    if kind == "vacant":
        return "data_vacant_land_use", "assessor (2023) lists lot as vacant -> adu_allowed null", "engine / data"
    if can_i.get("adu_allowed") is False:
        return "engine_says_no", s[:120], "engine/rules"
    return "other_unknown", s[:120], "engine"


def soft_issues(can_i: dict, pm: Permit) -> list[str]:
    out = []
    cav = " ".join(can_i.get("caveats") or []).lower()
    if "does not permit new single- to four-family" in cav:
        out.append("zone_dwelling_type_oq4_cap")
    if "nonconforming" in cav or any("nonconforming" in (c.get("rule_id") or "") for c in can_i.get("citations") or []):
        out.append("nonconforming_lot")
    if can_i.get("max_adus") is not None and pm.adu_count > 1 and can_i["max_adus"] < pm.adu_count:
        out.append("max_adus_below_permit")
    return out


def where_check(conn, ctx, lot, pm: Permit, adu_fp: dict | None) -> dict:
    """Counterfactual buildable area with the ADU's own footprint removed, then % of the ADU inside it, and which
    constraints the ADU footprint violates (setback by lot-line kind, separation, front exclusion)."""
    out = {"fp_overlap_pct": None, "fp_violations": "", "fp_buildable_sqft": None}
    if adu_fp is None:
        return out
    g = adu_fp["geom"]
    lot2 = copy.deepcopy(lot)
    lot2.buildings = [b for b in lot2.buildings
                      if b.geom.intersection(g).area < 0.5 * min(b.geom.area, g.area)]
    res = evaluate(lot2, ctx)
    ba = res.buildable.area
    out["fp_buildable_sqft"] = round(ba.area) if ba is not None else 0
    inside = g.intersection(ba).area if ba is not None and not ba.is_empty else 0.0
    out["fp_overlap_pct"] = round(100 * inside / g.area, 1) if g.area else None
    viol = []
    for e in res.buildable.edges:
        if e.setback_ft:
            d = g.distance(e.geom)
            if d + 0.5 < e.setback_ft:
                viol.append(f"setback_{e.kind}({d:.0f}<{e.setback_ft:g})")
    if res.principal is not None and not res.principal.equals(g):
        sep = next((s for s in res.buildable.steps if s["key"] == "building_separation"), None)
        sep_ft = ctx.plan("planning_min_building_separation_ft") or 10
        d = g.distance(res.principal)
        if sep is not None and d + 0.5 < sep_ft:
            viol.append(f"separation({d:.0f}<{sep_ft:g})")
    fe = res.buildable.front_exclusion
    if fe is not None and not fe.is_empty and g.intersection(fe).area > 1:
        viol.append(f"front_exclusion({100 * g.intersection(fe).area / g.area:.0f}%)")
    if not viol and out["fp_overlap_pct"] is not None and out["fp_overlap_pct"] < 99:
        steps = [s["key"] for s in res.buildable.steps if s.get("removed_sqft", 0) > 1]
        viol.append("other_steps:" + "/".join(steps[-3:]))
    # dedupe keeping the first of each kind
    seen, v2 = set(), []
    for v in viol:
        k = v.split("(")[0]
        if k not in seen:
            seen.add(k)
            v2.append(v)
    out["fp_violations"] = ";".join(v2)
    return out


def evaluate_permit(conn, ctx, pm: Permit, taken: dict[str, set]) -> dict:
    row = {k: getattr(pm, k) for k in ("permit_no", "address", "cbl", "issue_date", "issue_date_source", "selection",
                                       "adu_count", "adu_type", "type_certainty", "existing_units", "work_class",
                                       "status", "sqft", "zone_in_permit", "historic_in_permit")}
    row["rules_era"] = "pre_2024-12-04" if pm.issue_date < RULES_CHANGE else "post_2024-12-04"
    row["description"] = pm.description[:200]
    lot_id, method, note = match_parcel(conn, pm)
    row.update(lot_id=lot_id, match_method=method, match_note=note)
    if lot_id is None:
        row.update(outcome="no_parcel", category="data_parcel_unmatched", fix_owner="data")
        return row
    lot = load_lot(conn, lot_id)
    try:
        rep = evaluate(lot, ctx).report
    except Exception as e:  # engine bug: record, keep going
        row.update(outcome="engine_error", category="engine_exception", cause=f"{type(e).__name__}: {e}"[:200],
                   fix_owner="engine")
        return row
    ci, wh = rep["answers"]["can_i"], rep["answers"]["where"]
    tags = overlay_tags(rep)
    row.update(
        engine_zone=rep["zone"]["code"], zone_share=rep["zone"].get("share_of_lot"),
        zone_matches_permit=(rep["zone"]["code"] or "").replace("-", "").upper() == (pm.zone_in_permit or "").replace("-", "").upper(),
        overlays="|".join(tags) or "none", land_use=lot.land_use, assessor_units=lot.living_units,
        lot_area_sqft=round(lot.area_sqft), is_corner=lot.is_corner,
        adu_allowed=ci["adu_allowed"], max_adus=ci["max_adus"], max_total_units=ci["max_total_units"],
        principal_structure=ci.get("principal_structure"), can_i_confidence=ci["confidence"],
        can_i_label=ci["confidence_label"], can_i_summary=ci["summary"][:200],
        where_buildable_sqft=wh.get("buildable_area_sqft"), where_max_footprint_sqft=wh.get("max_adu_footprint_sqft"),
        where_confidence=wh.get("confidence"), where_label=wh.get("confidence_label"),
        where_limited_by="|".join(wh.get("limiting_constraints") or []) if isinstance(wh.get("limiting_constraints"), list) else wh.get("limiting_constraints"),
    )
    shore = [o.geom for o in lot.overlays if o.type in ("shoreland", "resource_protection") and o.geom is not None]
    shore_u = unary_union(shore) if shore else None
    row["shoreland_pct_of_lot"] = round(100 * shore_u.area / lot.area_sqft, 1) if shore_u is not None else 0.0
    soft = soft_issues(ci, pm)
    row["soft_issues"] = "|".join(soft)
    if ci["adu_allowed"] is True:
        row.update(outcome="agree", category="agree", cause="", fix_owner="")
    else:
        cat, cause, owner = classify_cant_tell(ci)
        row.update(outcome="cant_tell" if ci["adu_allowed"] is None else "disagree", category=cat, cause=cause,
                   fix_owner=owner)
    # footprint check
    fps = lot_footprints(conn, lot_id)
    row["n_buildings_mapped"] = len(fps)
    eff_type = pm.adu_type
    if eff_type == "garage_unclear":
        # a second mapped building of garage size (>= 200 sq ft; sheds are smaller) -> treat the garage as detached
        eff_type = "detached_conversion" if len([f for f in fps if f["sqft"] >= 200]) >= 2 else "attached_or_internal"
    row["adu_type_effective"] = eff_type
    if eff_type.startswith("detached"):
        fp, fp_note = pick_adu_footprint(fps, pm, taken.setdefault(lot_id, set()))
        if fp is not None and pm.adu_type == "garage_unclear" and fps and fp["geom"].distance(fps[0]["geom"]) < 1.0:
            # the "garage" touches the house: it is an attached garage, so no detached footprint test
            row["adu_type_effective"] = "attached_or_internal"
            row["fp_note"] = "garage touches the principal building -> attached"
        elif fp is not None:
            taken[lot_id].add(fp["fid"])
            row.update(fp_sqft=round(fp["sqft"]), fp_status=fp["status"], fp_note=fp_note)
            if shore_u is not None:
                row["fp_in_shoreland_pct"] = round(100 * fp["geom"].intersection(shore_u).area / fp["geom"].area, 1)
            try:
                row.update(where_check(conn, ctx, lot, pm, fp))
            except Exception as e:
                row.update(fp_violations=f"engine_error:{type(e).__name__}: {e}"[:200])
        elif fp is None:
            row.update(fp_note=fp_note)
    return row


# --------------------------------------------------------------------------- stats + report

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def _rate(rows, key=lambda r: r.get("outcome") == "agree"):
    n = len(rows)
    k = sum(1 for r in rows if key(r))
    lo, hi = wilson(k, n)
    pct = f"{100 * k / n:.0f}%" if n else "–"
    ci = f"{100 * lo:.0f}–{100 * hi:.0f}%" if n else "–"
    return k, n, pct, ci


def _table(groups: dict[str, list[dict]], title: str) -> list[str]:
    out = [f"| {title} | n | agree | rate | 95% CI (Wilson) |", "|---|---|---|---|---|"]
    for g, rs in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        k, n, pct, ci = _rate(rs)
        out.append(f"| {g} | {n} | {k} | {pct} | {ci} |")
    return out


def write_accuracy(rows: list[dict], path: Path) -> None:
    ev = [r for r in rows if r["outcome"] in ("agree", "cant_tell", "disagree")]
    k, n, pct, ci = _rate(rows)
    kd, nd, pctd, cid = _rate([r for r in rows if r["outcome"] in ("agree", "disagree")])
    L = ["# Validation accuracy (generated by validation/run_validation.py; do not edit by hand)", "",
         f"Generated {datetime.now().isoformat(timespec='seconds')}. Permits: ADU / accessory-dwelling records in the "
         f"city 'Units Constructed (2015-2025)' layer issued on or after {SINCE}. Narrative and fixes: docs/validation.md.", "",
         "## Headline", "",
         f"- Permits in scope: **{len(rows)}** (distinct lots: {len({r.get('lot_id') for r in rows if r.get('lot_id')})}).",
         f"- Engine said ADU allowed (`can_i.adu_allowed = true`): **{k}/{n} = {pct}** (95% CI {ci}).",
         f"- Engine said 'no' (`false`): {sum(r['outcome'] == 'disagree' for r in rows)}; 'can't tell' (`null`): "
         f"{sum(r['outcome'] == 'cant_tell' for r in rows)}; no parcel: {sum(r['outcome'] == 'no_parcel' for r in rows)}; "
         f"engine error: {sum(r['outcome'] == 'engine_error' for r in rows)}.",
         f"- Among decisive answers (true/false only): {kd}/{nd} = {pctd} (95% CI {cid}).", "",
         "Small n: each permit moves the rate by several points, and the CI is wide. Treat sub-group rates as anecdotes.", ""]
    L += ["## Agreement by zone (engine zone)", ""] + _table(_group(ev, lambda r: r.get("engine_zone") or "none"), "zone") + [""]
    L += ["## Agreement by overlay", ""] + _table(_group(ev, lambda r: r.get("overlays") or "none"), "overlays") + [""]
    L += ["## Agreement by ADU type", ""] + _table(_group(ev, lambda r: r.get("adu_type_effective") or r["adu_type"]), "type") + [""]
    L += ["## Agreement by rules era (permit issued before/after the 2024-12-04 ADU code change)", ""] + \
         _table(_group(ev, lambda r: r["rules_era"]), "era") + [""]
    L += ["## Confidence calibration (can_i confidence label vs agreement)", "",
          "A well-calibrated engine agrees with the permit about 75-100% of the time when it says 'high', 50-75% at "
          "'medium', and under 50% at 'low'.", ""] + _table(_group(ev, lambda r: r.get("can_i_label") or "none"), "can_i label") + [""]
    L += ["## Outcome categories", "", "| category | n | fix owner | example permits |", "|---|---|---|---|"]
    for cat, rs in sorted(_group(rows, lambda r: r["category"]).items(), key=lambda kv: -len(kv[1])):
        L.append(f"| {cat} | {len(rs)} | {rs[0].get('fix_owner') or ''} | "
                 f"{', '.join(r['permit_no'] + ' ' + r['address'] for r in rs[:4])}{' …' if len(rs) > 4 else ''} |")
    L += ["", "## Disagreements and can't-tell cases", "",
          "| permit | address | engine zone | overlays (shoreland % of lot) | land use (assessor 2023) | category | cause |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["outcome"] != "agree":
            L.append(f"| {r['permit_no']} | {r['address']} | {r.get('engine_zone', '')} | {r.get('overlays', '')} ({r.get('shoreland_pct_of_lot', '')}%) | "
                     f"{r.get('land_use', '')} | {r['category']} | {r.get('cause', '')} |")
    soft = [r for r in ev if r.get("soft_issues")]
    L += ["", "## Agreed, with caveats worth checking", "",
          "| permit | address | zone | issues | can_i label |", "|---|---|---|---|---|"]
    for r in soft:
        L.append(f"| {r['permit_no']} | {r['address']} | {r.get('engine_zone')} | {r['soft_issues']} | {r.get('can_i_label')} |")
    fp = [r for r in rows if r.get("fp_overlap_pct") is not None]
    L += ["", "## Detached ADUs: is the mapped ADU footprint inside the engine's buildable area?", "",
          "Counterfactual: the ADU's own footprint is removed from the lot's buildings, the engine is re-run, and we "
          "measure the share of the ADU footprint inside `where.buildable_area`. Conversions of existing garages / "
          "carriage houses are legally nonconforming structures in many cases, so 'outside' is expected there and is "
          "not by itself an engine error. New detached ADUs are the real test.", "",
          "| permit | address | type | footprint sq ft (status) | % inside buildable | violated constraints |",
          "|---|---|---|---|---|---|"]
    for r in fp:
        L.append(f"| {r['permit_no']} | {r['address']} | {r['adu_type_effective']} | {r['fp_sqft']} ({r['fp_status']}) | "
                 f"{r['fp_overlap_pct']}% | {r.get('fp_violations') or ''} |")
    for t in ("detached_new", "detached_conversion"):
        sub = [r for r in fp if r["adu_type_effective"] == t]
        if sub:
            full = sum(1 for r in sub if r["fp_overlap_pct"] >= 95)
            med = sorted(r["fp_overlap_pct"] for r in sub)[len(sub) // 2]
            lo, hi = wilson(full, len(sub))
            L.append(f"\n{t}: {len(sub)} footprints; >=95% inside: {full}/{len(sub)} "
                     f"(95% CI {100 * lo:.0f}–{100 * hi:.0f}%); median overlap {med}%.")
    nofp = [r for r in rows if (r.get("adu_type_effective") or "").startswith("detached") and r.get("fp_overlap_pct") is None]
    if nofp:
        L += ["", "Detached ADUs with no usable footprint: " + "; ".join(
            f"{r['permit_no']} {r['address']} ({r.get('fp_note', '')})" for r in nofp)]
    viol = Counter(v.split("(")[0].split(":")[0] for r in fp for v in (r.get("fp_violations") or "").split(";") if v)
    if viol:
        L += ["", "Constraint counts (footprints that break it): " + ", ".join(f"{k} {v}" for k, v in viol.most_common())]
    path.write_text("\n".join(L) + "\n")


def _group(rows, key):
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return g


FIELDS = ["permit_no", "address", "cbl", "issue_date", "issue_date_source", "rules_era", "selection", "adu_count",
          "adu_type", "type_certainty", "adu_type_effective", "existing_units", "work_class", "status", "sqft",
          "zone_in_permit", "historic_in_permit", "lot_id", "match_method", "match_note", "engine_zone", "zone_share",
          "zone_matches_permit", "overlays", "shoreland_pct_of_lot", "land_use", "assessor_units", "lot_area_sqft", "is_corner", "adu_allowed",
          "max_adus", "max_total_units", "principal_structure", "can_i_confidence", "can_i_label", "outcome", "category",
          "cause", "fix_owner", "soft_issues", "can_i_summary", "where_buildable_sqft", "where_max_footprint_sqft",
          "where_confidence", "where_label", "where_limited_by", "n_buildings_mapped", "fp_sqft", "fp_status", "fp_note",
          "fp_in_shoreland_pct", "fp_buildable_sqft", "fp_overlap_pct", "fp_violations", "description"]


def run(limit: int | None = None, out_dir: Path | None = None, permits: list[Permit] | None = None) -> list[dict]:
    permits = permits if permits is not None else select_permits()
    if limit:
        permits = permits[:limit]
    ctx = load_context()
    rows, taken = [], {}
    with connect() as conn:
        for pm in permits:
            rows.append(evaluate_permit(conn, ctx, pm, taken))
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        with (out_dir / "results.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        write_accuracy(rows, out_dir / "accuracy.md")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out-dir", type=Path, default=REPO / "validation")
    a = ap.parse_args(argv)
    rows = run(a.limit, a.out_dir)
    k, n, pct, ci = _rate(rows)
    print(f"{n} permits; engine agreed ADU allowed on {k} ({pct}, 95% CI {ci}). "
          f"Wrote {a.out_dir / 'results.csv'} and {a.out_dir / 'accuracy.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
