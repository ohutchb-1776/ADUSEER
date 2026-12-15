"""USDA NRCS Soil Data Access (SDA) SQL queries -> data/raw/usda_ssurgo/.

Mirrors data/raw/usda_ssurgo/ssurgo.meta.json: map-unit polygons of survey area ME005 that
intersect the city bbox (whole polygons, not clipped), then five tabular queries over the
map units found (mukeys sorted as strings).
"""

from __future__ import annotations

import json
from pathlib import Path

from shapely import wkt
from shapely.geometry import mapping

from .common import FileResult, now_iso, write_atomic, write_json
from .http import FetchError, Http

SDA_URL = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"
AREASYMBOL = "ME005"
BBOX_WKT = "POLYGON((-70.36 43.53, -70.08 43.53, -70.08 43.73, -70.36 43.73, -70.36 43.53))"
DIR = "usda_ssurgo"
POLYGON_FILE = f"{DIR}/ssurgo_mupolygon_portland_bbox.geojson"
META_FILE = f"{DIR}/ssurgo.meta.json"

MUPOLYGON_SQL = (
    "SELECT mukey, musym, areasymbol, mupolygongeo.STAsText() AS wkt FROM mupolygon "
    f"WHERE areasymbol='{AREASYMBOL}' AND mupolygongeo.STIntersects(geometry::STGeomFromText('{BBOX_WKT}',4326))=1"
)

# table name -> SQL template; {mukeys} is a quoted, comma-separated list. Output: ssurgo_<name>.json
TABLE_SQL = {
    "muaggatt": "SELECT mukey, musym, muname, brockdepmin, wtdepannmin, wtdepaprjunmin, slopegradwta, drclassdcd, "
                "hydgrpdcd FROM muaggatt WHERE mukey IN ({mukeys})",
    "component": "SELECT mukey, cokey, compname, comppct_r, majcompflag, slope_l, slope_r, slope_h, drainagecl, "
                 "hydgrp, taxclname FROM component WHERE mukey IN ({mukeys})",
    "corestrictions": "SELECT c.mukey, r.cokey, r.corestrictkey, r.reskind, r.reshard, r.resdept_l, r.resdept_r, "
                      "r.resdept_h, r.resthk_r FROM corestrictions r JOIN component c ON c.cokey=r.cokey "
                      "WHERE c.mukey IN ({mukeys})",
    "chorizon_bedrock": "SELECT c.mukey, h.cokey, h.hzname, h.desgnmaster, h.hzdept_r, h.hzdepb_r FROM chorizon h "
                        "JOIN component c ON c.cokey=h.cokey WHERE c.mukey IN ({mukeys}) AND "
                        "(h.desgnmaster='R' OR h.hzname LIKE '%R%' OR h.hzname LIKE 'Cr%')",
    "mapunit": "SELECT mukey, musym, muname, mukind, farmlndcl FROM mapunit WHERE mukey IN ({mukeys})",
}

OUTPUTS = [POLYGON_FILE] + [f"{DIR}/ssurgo_{t}.json" for t in TABLE_SQL]


def sda_query(http: Http, sql: str) -> list[dict]:
    """Run one SQL query; returns rows as dicts (SDA returns all values as strings or null)."""
    doc = http.post_json(SDA_URL, {"query": sql, "format": "JSON+COLUMNNAME"})
    table = (doc or {}).get("Table") or []
    if not table:
        return []
    cols, rows = table[0], table[1:]
    return [dict(zip(cols, r)) for r in rows]


def fetch_ssurgo(http: Http, dest: Path) -> list[FileResult]:
    polys = sda_query(http, MUPOLYGON_SQL)
    if not polys:
        raise FetchError("SDA returned no map-unit polygons for the Portland bbox")
    feats = [{"type": "Feature", "geometry": mapping(wkt.loads(p.pop("wkt"))), "properties": p} for p in polys]
    mukeys = sorted({p["mukey"] for p in polys})
    in_list = ",".join(f"'{k}'" for k in mukeys)
    fetched_at = now_iso()
    tables: dict[str, list[dict]] = {}
    queries = {}
    for name, tmpl in TABLE_SQL.items():
        queries[name] = tmpl.format(mukeys=in_list)
        tables[name] = sda_query(http, queries[name])
    # write only after every query succeeded, so the set is consistent
    write_atomic(dest / POLYGON_FILE, json.dumps({"type": "FeatureCollection", "features": feats}))
    results = [FileResult(POLYGON_FILE, SDA_URL, len(feats), {"fetched_at": fetched_at, "query": MUPOLYGON_SQL})]
    for name, rows in tables.items():
        rel = f"{DIR}/ssurgo_{name}.json"
        write_json(dest / rel, rows, indent=0)
        results.append(FileResult(rel, SDA_URL, len(rows), {"fetched_at": fetched_at}))
    write_json(dest / META_FILE, {
        "source": SDA_URL,
        "areasymbol": AREASYMBOL,
        "bbox_wgs84": BBOX_WKT,
        "queries": {"mupolygon": MUPOLYGON_SQL, **queries},
        "downloaded_at": fetched_at,
        "polygons": len(feats),
        "mukeys": len(mukeys),
    }, indent=1)
    return results
