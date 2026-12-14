"""Paths, DB connection settings and the raw-layer catalog for the pipeline.

Everything that names an input file lives here so the founder can repoint a layer without
touching SQL. All raw GeoJSON is EPSG:4326 (ArcGIS REST exports, see each *.meta.json);
the pipeline stores analysis tables in EPSG:26856 (NAD83(HARN) / Maine West, US survey feet).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
SQL_DIR = Path(__file__).resolve().parent / "sql"

ANALYSIS_SRID = 26856  # NAD83(HARN) / Maine West (ftUS) per CONTRACT.md
SOURCE_SRID = 4326

DEFAULT_DB_URL = "postgresql://lotcheck:lotcheck@localhost:5433/lotcheck"


def db_url() -> str:
    return os.environ.get("LOTCHECK_DB_URL", DEFAULT_DB_URL)


@dataclass(frozen=True)
class RawLayer:
    table: str  # staging table name in schema `raw`
    path: str  # relative to data/raw
    has_geometry: bool = True
    required: bool = True


# Order does not matter; each becomes raw.<table>(fid, props jsonb, geom geometry(Geometry,4326)).
RAW_LAYERS: list[RawLayer] = [
    RawLayer("parcels", "portland_parcels/parcels.geojson"),
    RawLayer("assessor", "portland_assessor_2023/parcel_list_assessor_10182023.geojson", has_geometry=False),
    RawLayer("zoning", "portland_zoning_parcel/base_zoning_2026_08_18.geojson"),
    RawLayer("buildings", "portland_buildings/buildings.geojson"),
    RawLayer("flood_sfha", "portland_fema_sfha/portland_sfha_revised.geojson"),
    RawLayer("flood_lomr", "portland_fema_lomr/fema_lomr_2024.geojson", required=False),
    RawLayer("shoreland", "portland_zoning_overlays/shoreland_overlay.geojson", required=False),
    RawLayer("cfroz", "portland_zoning_overlays/coastal_flood_resilience_overlay.geojson", required=False),
    RawLayer("historic_districts", "portland_historic/historic_districts.geojson"),
    RawLayer("historic_landmarks", "portland_historic/historic_landmarks.geojson", required=False),
    RawLayer("boundary", "portland_boundary/city_boundary.geojson"),
    RawLayer("address_points", "portland_address_points/address_points.geojson"),
    RawLayer("streets", "portland_streets/road_centerlines.geojson"),
    RawLayer("sewer_area", "pwd_service_areas/pwd_wastewater_service_area.geojson", required=False),
    RawLayer("water_area", "pwd_service_areas/pwd_water_service_area.geojson", required=False),
    RawLayer("impervious", "portland_impervious/impervious_surface.geojson", required=False),
    RawLayer("soil_polygons", "usda_ssurgo/ssurgo_mupolygon_portland_bbox.geojson"),
]

# SSURGO tabular exports (JSON arrays of row objects) -> raw.<table>(props jsonb)
RAW_TABLES: dict[str, str] = {
    "ssurgo_mapunit": "usda_ssurgo/ssurgo_mapunit.json",
    "ssurgo_muaggatt": "usda_ssurgo/ssurgo_muaggatt.json",
    "ssurgo_component": "usda_ssurgo/ssurgo_component.json",
    "ssurgo_corestrictions": "usda_ssurgo/ssurgo_corestrictions.json",
    "ssurgo_chorizon_bedrock": "usda_ssurgo/ssurgo_chorizon_bedrock.json",
}
