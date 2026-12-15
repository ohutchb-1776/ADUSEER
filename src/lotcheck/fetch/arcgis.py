"""ArcGIS REST FeatureServer layer -> GeoJSON (EPSG:4326) + .meta.json, as originally downloaded.

Mirrors the original download (see any data/raw/*/*.meta.json): `where=1=1`, `outFields=*`,
`outSR=4326`, `f=geojson`, paged with resultOffset/resultRecordCount ordered by the object-id
field, all pages concatenated into one `{"type": "FeatureCollection", "features": [...]}`.
The feature count must equal the server's `returnCountOnly` count, or the job fails.
"""

from __future__ import annotations

import json
from pathlib import Path

from .common import FileResult, meta_path_for, now_iso, write_atomic, write_json
from .http import FetchError, Http


def layer_info(http: Http, url: str) -> dict:
    return http.get_json(url, params={"f": "json"})


def server_count(http: Http, url: str, where: str = "1=1") -> int:
    doc = http.get_json(f"{url}/query", params={"where": where, "returnCountOnly": "true", "f": "json"})
    if "count" not in doc:
        raise FetchError(f"no count in response from {url}/query: {str(doc)[:200]}")
    return int(doc["count"])


def _oid_field(info: dict) -> str | None:
    if info.get("objectIdField"):
        return info["objectIdField"]
    for f in info.get("fields") or []:
        if f.get("type") == "esriFieldTypeOID":
            return f["name"]
    return None


def query_all(http: Http, url: str, info: dict, where: str = "1=1", page_size: int | None = None) -> list[dict]:
    """Page through every feature. Stops on an empty page, or on a short page that the server
    does not flag with exceededTransferLimit."""
    page = page_size or min(int(info.get("maxRecordCount") or 1000), 2000)
    has_geom = info.get("type") != "Table" and bool(info.get("geometryType", True))
    oid = _oid_field(info)
    feats: list[dict] = []
    offset = 0
    while True:
        params = {"where": where, "outFields": "*", "returnGeometry": "true" if has_geom else "false",
                  "f": "geojson", "resultOffset": offset, "resultRecordCount": page}
        if has_geom:
            params["outSR"] = 4326
        if oid:
            params["orderByFields"] = f"{oid} ASC"
        doc = http.get_json(f"{url}/query", params=params)
        batch = doc.get("features") or []
        feats.extend(batch)
        exceeded = bool((doc.get("properties") or {}).get("exceededTransferLimit") or doc.get("exceededTransferLimit"))
        if not batch or (len(batch) < page and not exceeded):
            break
        offset += len(batch)
    return feats


def fetch_layer(http: Http, url: str, dest: Path, rel_path: str, where: str = "1=1") -> list[FileResult]:
    info = layer_info(http, url)
    expected = server_count(http, url, where)
    feats = query_all(http, url, info, where)
    if len(feats) != expected:
        raise FetchError(f"{url}: got {len(feats)} features but the server reports {expected}")
    write_atomic(dest / rel_path, json.dumps({"type": "FeatureCollection", "features": feats}))
    has_geom = info.get("type") != "Table"
    sr = (info.get("extent") or {}).get("spatialReference") or info.get("sourceSpatialReference")
    fetched_at = now_iso()
    meta = {
        "source_url": url,
        "where": where,
        "downloaded_at": fetched_at,
        "feature_count": len(feats),
        "server_count": expected,
        "native_wkid": sr if has_geom else None,
        "output_crs": "EPSG:4326" if has_geom else None,
        "layer_name": info.get("name"),
        "editingInfo": info.get("editingInfo"),
        "fields": [{k: f.get(k) for k in ("name", "type", "alias")} for f in info.get("fields") or []],
        "description": info.get("description"),
        "copyrightText": info.get("copyrightText"),
    }
    write_json(dest / meta_path_for(rel_path), meta, indent=1)
    return [FileResult(rel_path, url, len(feats), {"fetched_at": fetched_at})]
