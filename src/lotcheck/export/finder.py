"""City-wide lot finder table (web /builders/find), written at pack time.

One row per lot with the fields a builder filters and sorts on. Columnar JSON keeps it small (~2 MB, ~0.4 MB
gzipped by the CDN), so all filtering runs in the browser: no query ever leaves the visitor's machine (NFR-4).

  {"format": 1, "generated_at": ..., "columns": [...], "rows": [[...], ...]}
"""

from __future__ import annotations

import json
from pathlib import Path

FORMAT_VERSION = 1
# Overlay and review flags worth filtering on (sewer_connection is on nearly every lot, so it is left out).
FLAGS = ("shoreland", "historic", "flood", "island", "resource_protection", "site_plan")
COLUMNS = (
    "lot_id", "address", "lon", "lat", "zone", "land_use", "land_area", "lot_sqft", "buildable_sqft",
    "max_adu_footprint_sqft", "adu_allowed", "max_adus", "additional_units", "recommended", "detached_ok",
    "detached_cost", "detached_payback_yrs", "detached_rent", "permit_status", "flags", "corner", "ledge",
    "crane_ok", "nearby_adus", "street_buildable_pct", "confidence", "slope",
)


def _r(x, nd=0):
    if x is None:
        return None
    return round(x) if nd == 0 else round(x, nd)


def row(r: dict, lon: float | None, lat: float | None) -> list:
    a = r.get("answers") or {}
    can_i, where, cost = a.get("can_i") or {}, a.get("where") or {}, a.get("cost") or {}
    bu, pr = a.get("best_use") or {}, a.get("permit_readiness") or {}
    det = next((o for o in bu.get("options") or [] if o.get("id") == "adu_detached"), {})
    lot = r.get("lot") or {}
    flags = {o.get("type") for o in r.get("overlays") or []} | {x.get("type") for x in pr.get("reviews_triggered") or []}
    if flags & {"historic_coa"}:
        flags.add("historic")
    hood = r.get("neighborhood") or {}
    return [
        r["lot_id"], r.get("address"), _r(lon, 6), _r(lat, 6),
        (r.get("zone") or {}).get("code"), lot.get("land_use"), lot.get("land_area"),
        _r(lot.get("area_sqft")), _r(where.get("buildable_area_sqft")), _r(where.get("max_adu_footprint_sqft")),
        can_i.get("adu_allowed"), can_i.get("max_adus"), can_i.get("additional_units"),
        bu.get("recommended_option_id"), det.get("allowed"),
        _r((det.get("est_cost") or {}).get("likely")), _r(det.get("payback_years"), 1), _r(det.get("est_monthly_income")),
        pr.get("status"), sorted(f for f in flags if f in FLAGS), lot.get("is_corner"),
        (cost.get("ledge") or {}).get("risk"), (cost.get("access") or {}).get("crane_ok"),
        ((hood.get("nearby_adus") or {}).get("count")),
        ((hood.get("street") or {}).get("buildable_area_percentile")),
        bu.get("confidence_label"),
        (((r.get("site") or {}).get("slope")) or {}).get("risk"),
    ]


def write_finder(path: Path, reports: dict[str, dict], coords: dict[str, tuple[float, float]], generated_at: str) -> int:
    rows = []
    for lid in sorted(reports):
        lon, lat = coords.get(lid, (None, None))
        rows.append(row(reports[lid], lon, lat))
    rows.sort(key=lambda x: (x[1] or "", x[0]))
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"format": FORMAT_VERSION, "generated_at": generated_at, "columns": list(COLUMNS), "rows": rows},
                      separators=(",", ":"), ensure_ascii=False)
    path.write_text(text + "\n")
    return len(rows)
