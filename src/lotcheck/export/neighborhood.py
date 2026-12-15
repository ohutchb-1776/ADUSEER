"""Neighborhood context added to every report at pack time (spec FR-A7 "ADUs on your street").

Computed from the whole set of exported reports plus the city's "Units Constructed (2015-2025)" layer:

  neighborhood.street        how this lot compares with the other residential lots on its front street
  neighborhood.nearby_adus   ADU permits in the city layer within NEARBY_FT of the lot, nearest first

Everything here is descriptive context, not a rule: it never changes can_i/where/best_use.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path

from lotcheck.pipeline.config import REPO_ROOT

PERMITS = REPO_ROOT / "data" / "raw" / "portland_permits" / "units_constructed_2015_2025.geojson"
NEARBY_FT = 2640  # half a mile
MAX_LISTED = 5
ADU_TEXT = re.compile(r"\bADUs?\b|accessory dwelling|accesory dwelling|accessary dwelling|accessory unit", re.I)
SOURCE = "City of Portland, Units Constructed (2015-2025) layer"


def _num(v) -> float | None:
    s = str(v or "").split(";")[0].replace(",", "").replace("$", "").strip()
    try:
        x = float(s)
    except ValueError:
        return None
    return x or None


def _date(v):
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(v or ""))
    return date(int(m.group(3)), int(m.group(1)), int(m.group(2))) if m else None


def load_adu_permits(path: Path = PERMITS) -> list[dict]:
    """ADU records (ADU flag or ADU wording), one per permit number."""
    if not path.exists():
        return []
    out, seen = [], set()
    for f in json.loads(path.read_text())["features"]:
        p = f["properties"]
        desc = " ".join(str(p.get(k) or "") for k in ("Permit_Description", "F_Project_Name_or__Description", "Notes"))
        if not (int(p.get("ADU") or 0) or ADU_TEXT.search(desc)):
            continue
        num = " ".join(str(p.get("Permit__Application__Number") or "").split())
        if num in seen or not f.get("geometry"):
            continue
        seen.add(num)
        lon, lat = f["geometry"]["coordinates"][:2]
        year = str(p.get("Completion_Year") or "").strip()
        applied, issued = _date(p.get("Permit_Apply_Date")), _date(p.get("Permit_Issue_Date"))
        out.append({
            "address": " ".join(str(p.get("Main_Address") or "").split()).title(),
            "year": int(year) if year.isdigit() else (int(p["Approval_Year"]) if p.get("Approval_Year") else None),
            "year_kind": "completed" if year.isdigit() else "approved",
            "sqft": _num(p.get("Square_Feet")),
            "status": (p.get("Permit_Status") or "").strip() or None,
            "neighborhood": (p.get("Neighborhood") or "").strip().title() or None,
            "permit_days": (issued - applied).days if applied and issued and issued >= applied else None,
            "lon": lon, "lat": lat,
        })
    return out


def _dist_ft(lon1, lat1, lon2, lat2) -> float:
    k = math.cos(math.radians((lat1 + lat2) / 2))
    dx = (lon2 - lon1) * 111_320 * k
    dy = (lat2 - lat1) * 110_574
    return math.hypot(dx, dy) * 3.28084


def _pct_rank(values: list[float], v: float) -> int:
    """Share of values strictly below v, as a whole percent (0-100)."""
    if len(values) <= 1:
        return 100
    below = sum(1 for x in values if x < v)
    return round(100 * below / (len(values) - 1))


def _lot_facts(r: dict) -> dict:
    a = r.get("answers") or {}
    where = a.get("where") or {}
    opts = {o.get("id"): o for o in (a.get("best_use") or {}).get("options") or []}
    fronts = (r.get("lot") or {}).get("front_streets") or []
    return {
        "street": (fronts[0].get("street") if fronts else None) or where.get("front_street"),
        "buildable": where.get("buildable_area_sqft") or 0,
        "lot_area": (r.get("lot") or {}).get("area_sqft") or 0,
        "detached_ok": (opts.get("adu_detached") or {}).get("allowed") is True,
        "adu_allowed": (a.get("can_i") or {}).get("adu_allowed") is True,
    }


def add_neighborhood(reports: dict[str, dict], coords: dict[str, tuple[float, float]],
                     permits: list[dict] | None = None) -> None:
    """Add report["neighborhood"] in place. coords: lot_id -> (lon, lat)."""
    permits = load_adu_permits() if permits is None else permits
    facts = {lid: _lot_facts(r) for lid, r in reports.items()}
    by_street: dict[str, list[str]] = {}
    for lid, f in facts.items():
        if f["street"]:
            by_street.setdefault(f["street"], []).append(lid)

    for lid, r in reports.items():
        f = facts[lid]
        street = None
        if f["street"]:
            peers = by_street[f["street"]]
            areas = [facts[p]["buildable"] for p in peers]
            sizes = [facts[p]["lot_area"] for p in peers]
            street = {
                "name": f["street"].title(),
                "residential_lots": len(peers),
                "lots_where_detached_adu_fits": sum(1 for p in peers if facts[p]["detached_ok"]),
                "lots_allowing_adus": sum(1 for p in peers if facts[p]["adu_allowed"]),
                "buildable_area_percentile": _pct_rank(areas, f["buildable"]) if len(peers) > 1 else None,
                "lot_size_percentile": _pct_rank(sizes, f["lot_area"]) if len(peers) > 1 else None,
                "median_buildable_area_sqft": sorted(areas)[len(areas) // 2],
            }
        nearby = []
        if lid in coords and permits:
            lon, lat = coords[lid]
            for p in permits:
                d = _dist_ft(lon, lat, p["lon"], p["lat"])
                if d <= NEARBY_FT:
                    nearby.append({**{k: v for k, v in p.items() if k not in ("lon", "lat")},
                                   "distance_ft": round(d / 10) * 10})
            nearby.sort(key=lambda x: x["distance_ft"])
        r["neighborhood"] = {
            "street": street,
            "nearby_adus": {
                "radius_ft": NEARBY_FT,
                "count": len(nearby),
                "nearest": nearby[:MAX_LISTED],
                "source": SOURCE,
                "note": "Permits the city recorded as ADUs, 2015-2025. Some may be unfinished or recorded under another address.",
            },
        }
