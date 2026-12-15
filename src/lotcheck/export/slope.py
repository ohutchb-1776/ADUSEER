"""Slope of the buildable area for every lot, from the USGS 3DEP 1 m lidar DEM (ME SouthCoastal 2020).

  uv run --with rasterio python -m lotcheck.export.slope --src <dir with lots/*.json>

Reads the five Cloud-Optimized GeoTIFF tiles that cover Portland straight from USGS over HTTP, at the 2 m
overview (no 2 GB download), computes slope in percent, and summarises it inside each lot's buildable area
(the whole lot when there is none). Writes data/derived/slope_by_lot.json, which the packer adds to each
report as `site.slope`. rasterio is only needed for this step, not for the rest of the pipeline.

Risk levels (planning thresholds, not code) use the overall grade of a plane fitted to the area, which retaining
walls and cuts barely move: flat < 5 %, gentle 5-10 %, moderate 10-15 %, steep > 15 % (or > 10 % with more than
half of the 2 m cells steeper than 15 %). The median of the 2 m cell slopes is kept as detail. Steep sites usually need a stepped or
engineered foundation, retaining walls or a walk-out design, which adds cost the cost model does not include.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import numpy as np

from lotcheck.pipeline.config import REPO_ROOT

log = logging.getLogger("lotcheck.export.slope")
OUT = REPO_ROOT / "data" / "derived" / "slope_by_lot.json"
BASE = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/ME_SouthCoastal_2020_A20/TIFF/"
TILES = ["x39y484", "x39y485", "x40y484", "x40y485", "x41y484"]
SOURCE = "USGS 3DEP 1 m DEM, ME SouthCoastal 2020 lidar (read at 2 m)"
NODATA = -999999.0
M_TO_FT = 3.28084


def risk_level(grade_pct: float, share_steep: float) -> str:
    """grade_pct: overall grade from a plane fitted to the area (robust to walls and cuts)."""
    if grade_pct > 15 or (grade_pct > 10 and share_steep > 0.5):
        return "steep"
    if grade_pct > 10:
        return "moderate"
    if grade_pct > 5:
        return "gentle"
    return "flat"


def plane_grade_pct(xs, ys, zs) -> float:
    """Percent grade of the least-squares plane z = a*x + b*y + c (x, y, z in metres)."""
    A = np.column_stack([xs - xs.mean(), ys - ys.mean(), np.ones_like(xs)])
    (a, b, _), *_ = np.linalg.lstsq(A, zs, rcond=None)
    return float(np.hypot(a, b) * 100.0)


NOTES = {
    "flat": "Mostly flat: a standard slab or frost-wall foundation should work.",
    "gentle": "Gentle slope: expect some grading; a frost-wall foundation can step with the grade.",
    "moderate": "Moderate slope: plan for a stepped foundation and some retaining; get a site survey early. "
                "Lidar can read retaining walls and cuts as slope, so confirm on site.",
    "steep": "Steep: likely needs an engineered or walk-out foundation and retaining walls, which add cost "
             "the estimate above does not include. A walk-out ADU can also turn the slope into an advantage. Lidar can read retaining walls and cuts as slope, so confirm on site.",
}


def slope_pct(elev, res: float):
    """Percent slope from a 2D elevation array (metres) with square pixels of `res` metres."""
    dzdy, dzdx = np.gradient(elev, res)
    return np.hypot(dzdx, dzdy) * 100.0


def summarise(slope_vals, elev_vals, xs=None, ys=None) -> dict | None:
    ok = np.isfinite(slope_vals) & np.isfinite(elev_vals)
    s, e = slope_vals[ok], elev_vals[ok]
    if s.size < 4:
        return None
    med = float(np.median(s))
    share = float((s > 15).mean())
    grade = plane_grade_pct(xs[ok], ys[ok], e) if xs is not None else med
    level = risk_level(grade, share)
    return {
        "grade_pct": round(grade, 1),
        "median_pct": round(med, 1),
        "p90_pct": round(float(np.percentile(s, 90)), 1),
        "share_over_15_pct": round(share * 100),
        "relief_ft": round(float(e.max() - e.min()) * M_TO_FT, 1),
        "risk": level,
    }


def _area_geom(r: dict):
    where = (r.get("answers") or {}).get("where") or {}
    g = where.get("buildable_area")
    basis = "buildable_area"
    if not g or not where.get("buildable_area_sqft"):
        g, basis = (r.get("lot") or {}).get("geometry"), "lot"
    if isinstance(g, dict) and g.get("type") == "Feature":
        g = g.get("geometry")
    return g, basis


def main(argv: list[str] | None = None) -> int:
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_bounds, transform_geom
    from rasterio.windows import from_bounds

    ap = argparse.ArgumentParser(prog="python -m lotcheck.export.slope", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    ca = "/root/.ccr/ca-bundle.crt"
    if os.path.exists(ca):
        os.environ.setdefault("CURL_CA_BUNDLE", ca)

    lots = {}
    for f in sorted((args.src / "lots").glob("*.json")):
        r = json.loads(f.read_text())
        if r.get("fixture"):
            continue
        g, basis = _area_geom(r)
        if g:
            lots[r["lot_id"]] = (g, basis)
    log.info("%d lots with a geometry", len(lots))

    results: dict[str, dict] = {}
    for tile in TILES:
        url = f"/vsicurl/{BASE}USGS_1M_19_{tile}_ME_SouthCoastal_2020_A20.tif"
        with rasterio.open(url, OVERVIEW_LEVEL=0) as ds:  # overview 0 = 2 m pixels
            crs = ds.crs
            left, bottom, right, top = transform_bounds(crs, "EPSG:4326", *ds.bounds)
            todo = {}
            for lid, (g, basis) in lots.items():
                if lid in results:
                    continue
                pts = [c for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]) for c in poly[0]]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if left <= min(xs) and max(xs) <= right and bottom <= min(ys) and max(ys) <= top:
                    todo[lid] = (g, basis)
            if not todo:
                continue
            log.info("tile %s: reading %s at %.0f m for %d lots", tile, ds.shape, ds.res[0], len(todo))
            elev = ds.read(1, masked=False).astype("float64")
            elev[elev <= NODATA / 2] = np.nan
            res = ds.res[0]
            slope = slope_pct(elev, res)
            for lid, (g, basis) in todo.items():
                gu = transform_geom("EPSG:4326", crs, g)
                pts = [c for poly in (gu["coordinates"] if gu["type"] == "MultiPolygon" else [gu["coordinates"]]) for c in poly[0]]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                win = from_bounds(min(xs) - res, min(ys) - res, max(xs) + res, max(ys) + res, ds.transform).round_offsets().round_lengths()
                r0, c0 = max(int(win.row_off), 0), max(int(win.col_off), 0)
                r1, c1 = min(r0 + int(win.height) + 1, elev.shape[0]), min(c0 + int(win.width) + 1, elev.shape[1])
                if r1 - r0 < 2 or c1 - c0 < 2:
                    continue
                wt = rasterio.windows.transform(rasterio.windows.Window(c0, r0, c1 - c0, r1 - r0), ds.transform)
                inside = ~geometry_mask([gu], out_shape=(r1 - r0, c1 - c0), transform=wt, all_touched=False)
                if inside.sum() < 4:
                    inside = ~geometry_mask([gu], out_shape=(r1 - r0, c1 - c0), transform=wt, all_touched=True)
                rows, cols = np.nonzero(inside)
                s = summarise(slope[r0:r1, c0:c1][inside], elev[r0:r1, c0:c1][inside],
                              cols.astype("float64") * res, -rows.astype("float64") * res)
                if s:
                    results[lid] = {**s, "basis": basis}
            del elev, slope
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"source": SOURCE, "lots": results}, separators=(",", ":"), sort_keys=True) + "\n")
    counts: dict[str, int] = {}
    for v in results.values():
        counts[v["risk"]] = counts.get(v["risk"], 0) + 1
    log.info("slope for %d of %d lots: %s", len(results), len(lots), counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
