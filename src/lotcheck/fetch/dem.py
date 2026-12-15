"""USGS 3DEP 1 m DEM: windowed clip of one tile over the Portland peninsula.

Mirrors data/raw/usgs_3dep_dem/dem.meta.json: the tile is found through the TNM products API,
then read remotely (HTTP range requests via GDAL /vsicurl/, so the 436 MB tile is not
downloaded whole), clipped to the WGS84 box below with no resampling, and re-written as a
tiled, deflate-compressed GeoTIFF. Needs rasterio, which is not a project dependency:

    uv run --with rasterio python -m lotcheck.fetch --only usgs_3dep_dem
"""

from __future__ import annotations

import urllib.parse
from pathlib import Path

from .common import FileResult, now_iso, write_json
from .http import FetchError, Http

TNM_API = "https://tnmaccess.nationalmap.gov/api/v1/products"
TNM_PARAMS = {"datasets": "Digital Elevation Model (DEM) 1 meter", "bbox": "-70.255,43.660,-70.245,43.668"}
TILE_URL = ("https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/ME_SouthCoastal_2020_A20/"
            "TIFF/USGS_1M_19_x39y484_ME_SouthCoastal_2020_A20.tif")
CLIP_WGS84 = (-70.280, 43.645, -70.238, 43.672)  # lon/lat min, max
DIR = "usgs_3dep_dem"
OUT_FILE = f"{DIR}/USGS_1M_19_x39y484_ME_SouthCoastal_2020_A20_peninsula_clip.tif"
META_FILE = f"{DIR}/dem.meta.json"
OUTPUTS = [OUT_FILE]


def discover(http: Http) -> dict:
    """Ask the TNM API for the tile; returns its record (or {} if the pinned tile is not listed)."""
    doc = http.get_json(TNM_API, params=TNM_PARAMS)
    for item in doc.get("items") or []:
        if item.get("downloadURL") == TILE_URL:
            return item
    return {}


def fetch_dem(http: Http, dest: Path) -> list[FileResult]:
    try:
        import numpy as np
        import rasterio
        from rasterio.warp import transform
        from rasterio.windows import Window, from_bounds
    except ImportError as e:
        raise FetchError("the DEM clip needs rasterio, which is not installed. Run: "
                         "uv run --with rasterio python -m lotcheck.fetch --only usgs_3dep_dem") from e

    try:
        item = discover(http)
    except FetchError as e:  # discovery is informational; the tile URL is pinned
        print(f"  warning: TNM API lookup failed ({e}); using the pinned tile URL")
        item = {}
    discovered_via = f"{TNM_API}?{urllib.parse.urlencode(TNM_PARAMS, quote_via=urllib.parse.quote)}"

    out = dest / OUT_FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        try:
            src = rasterio.open(f"/vsicurl/{TILE_URL}")
        except Exception as e:
            raise FetchError(f"could not open {TILE_URL} remotely: {e}") from e
        with src:
            # Same window as the original clip: transform the SW and NE corners only,
            # floor the offsets, round the lengths, then intersect with the tile.
            xs, ys = transform("EPSG:4326", src.crs, [CLIP_WGS84[0], CLIP_WGS84[2]], [CLIP_WGS84[1], CLIP_WGS84[3]])
            win = from_bounds(xs[0], ys[0], xs[1], ys[1], transform=src.transform).round_offsets().round_lengths()
            win = win.intersection(Window(0, 0, src.width, src.height))
            data = src.read(1, window=win)
            profile = src.profile.copy()
            profile.update(width=int(win.width), height=int(win.height), transform=src.window_transform(win),
                           tiled=True, blockxsize=512, blockysize=512, compress="deflate")
            with rasterio.open(tmp, "w", **profile) as dst:
                dst.write(data, 1)
            nodata = src.nodata
    tmp.replace(out)

    valid = data != nodata if nodata is not None else np.ones(data.shape, bool)
    fetched_at = now_iso()
    write_json(dest / META_FILE, {
        "source_url": TILE_URL,
        "discovered_via": discovered_via,
        "full_tile_bytes": http.head_length(TILE_URL),
        "tnm_publication_date": item.get("publicationDate"),
        "processing": "Windowed read (no resampling) of the full tile over WGS84 bbox "
                      f"{CLIP_WGS84[0]:.4f},{CLIP_WGS84[1]:.4f},{CLIP_WGS84[2]:.4f},{CLIP_WGS84[3]:.4f} "
                      "(Portland peninsula incl. Munjoy Hill/West End); re-written as tiled deflate GeoTIFF. "
                      "Pixel values untouched.",
        "crs": "EPSG:26919 (NAD83 / UTM 19N), vertical NAVD88 meters, 1 m pixels",
        "shape": [int(win.height), int(win.width)],
        "nodata": nodata,
        "valid_fraction": round(float(valid.mean()), 4),
        "elev_range_m": [round(float(data[valid].min()), 1), round(float(data[valid].max()), 1)] if valid.any() else None,
        "downloaded_at": fetched_at,
    }, indent=1)
    return [FileResult(OUT_FILE, TILE_URL, None, {"fetched_at": fetched_at, "shape": [int(win.height), int(win.width)]})]
