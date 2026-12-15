"""What to download for each source id in data/sources.yaml, and where it goes.

Output paths are relative to data/raw and must match what the pipeline reads
(src/lotcheck/pipeline/config.py). Endpoints are those recorded in each *.meta.json.
Note: the 2024 FEMA LOMR belongs to source `portland_fema_sfha` in sources.yaml but lives in
data/raw/portland_fema_lomr/, which is where the pipeline expects it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import dem, ssurgo
from .arcgis import fetch_layer
from .common import FileResult
from .http import Http

CITY = "https://services1.arcgis.com/Z84SVYy1QoXoOXkk/arcgis/rest/services"
PWD = "https://services1.arcgis.com/O7L67TWzb121qzGk/arcgis/rest/services"
ZONING_MAP = f"{CITY}/City_of_Portland_Zoning_Map__Updated_January_21__2025__WFL1/FeatureServer"
ENERGOV = f"{CITY}/Energov_Update_TestServer/FeatureServer"


@dataclass(frozen=True)
class Job:
    source_id: str
    outputs: tuple[str, ...]  # files (relative to dest) this job writes, besides its .meta.json
    url: str
    run: Callable[[Http, Path], list[FileResult]]


def _arcgis(source_id: str, rel: str, url: str) -> Job:
    return Job(source_id, (rel,), url, lambda http, dest: fetch_layer(http, url, dest, rel))


# (source id, output path relative to data/raw, layer URL)
ARCGIS_LAYERS: list[tuple[str, str, str]] = [
    ("portland_parcels", "portland_parcels/parcels.geojson", f"{ENERGOV}/1"),
    ("portland_zoning_parcel", "portland_zoning_parcel/base_zoning_2026_08_18.geojson",
     f"{CITY}/Base_Zoning_2026_08_18/FeatureServer/0"),
    ("portland_zoning_overlays", "portland_zoning_overlays/shoreland_overlay.geojson", f"{ZONING_MAP}/14"),
    ("portland_zoning_overlays", "portland_zoning_overlays/coastal_flood_resilience_overlay.geojson", f"{ZONING_MAP}/11"),
    ("portland_zoning_overlays", "portland_zoning_overlays/institutional_overlays.geojson", f"{ZONING_MAP}/3"),
    ("portland_buildings", "portland_buildings/buildings.geojson", f"{ENERGOV}/3"),
    ("portland_address_points", "portland_address_points/address_points.geojson",
     f"{CITY}/Address_Points/FeatureServer/0"),
    ("portland_historic", "portland_historic/historic_districts.geojson",
     f"{CITY}/Historic_Districts_Direct/FeatureServer/0"),
    ("portland_historic", "portland_historic/historic_landmarks.geojson", f"{ENERGOV}/15"),
    ("portland_fema_sfha", "portland_fema_sfha/portland_sfha_revised.geojson",
     f"{CITY}/Portland_SFHA_revised/FeatureServer/0"),
    ("portland_fema_sfha", "portland_fema_lomr/fema_lomr_2024.geojson",
     f"{CITY}/FEMA_Approved_LOMR__June_21__2024_/FeatureServer/0"),
    ("pwd_service_areas", "pwd_service_areas/pwd_water_service_area.geojson",
     f"{PWD}/PWD_Water_Service_Area/FeatureServer/0"),
    ("pwd_service_areas", "pwd_service_areas/pwd_wastewater_service_area.geojson",
     f"{PWD}/PWD_Wastewater_Service_Area/FeatureServer/0"),
    ("portland_streets", "portland_streets/road_centerlines.geojson", f"{ENERGOV}/14"),
    ("portland_impervious", "portland_impervious/impervious_surface.geojson", f"{ENERGOV}/42"),
    ("portland_permits", "portland_permits/units_constructed_2015_2025.geojson",
     f"{CITY}/Units_Constructed/FeatureServer/125"),
    ("portland_permits", "portland_permits/demolitions_2015_2025.geojson",
     f"{CITY}/Demolitions_of_Primary_Structures/FeatureServer/0"),
    ("portland_assessor_2023", "portland_assessor_2023/parcel_list_assessor_10182023.geojson",
     f"{CITY}/parcel_list_assessor_10182023/FeatureServer/0"),
    ("portland_boundary", "portland_boundary/city_boundary.geojson", f"{ENERGOV}/51"),
    ("portland_coastal_bluffs", "portland_coastal_bluffs/coastal_bluffs.geojson", f"{CITY}/Coastal_Bluffs/FeatureServer/3"),
]

JOBS: list[Job] = [_arcgis(*row) for row in ARCGIS_LAYERS] + [
    Job("usda_ssurgo", tuple(ssurgo.OUTPUTS), ssurgo.SDA_URL, ssurgo.fetch_ssurgo),
    Job("usgs_3dep_dem", tuple(dem.OUTPUTS), dem.TILE_URL, dem.fetch_dem),
]


def jobs_for(source_id: str) -> list[Job]:
    return [j for j in JOBS if j.source_id == source_id]
