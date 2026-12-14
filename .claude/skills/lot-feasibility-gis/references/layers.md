# Layers in data/raw (as downloaded 2026-12-14)

All of these are stored as GeoJSON in EPSG:4326. "Native" is the server CRS. Source host: `services1.arcgis.com/Z84SVYy1QoXoOXkk` (City of Portland ArcGIS Online) unless noted.

| source_id / file | Native | Count | Key fields | Gotchas |
|---|---|---|---|---|
| `portland_parcels/parcels` | 26856 | 25,500 | `IAS_PARCEL_ID`, `ST_NUM`, `ST_NAME`, `UNIT_NUM`, `LAND_USE`, `SQFT` (string), `UNITS`, `STORIES`, `YRBLT` | 500 MultiPolygons, 5 null geometries. The ids have internal double spaces (`"001  A001001"`). `OWN*` fields are personal data: never put owner names in lot JSON (spec FR-A7) |
| `portland_zoning_parcel/base_zoning_2026_08_18` | 26856 | 25,792 | `zone_recod`, `ias_parcel_id`, `zon_popup` (all zones, `;`-separated), `shoreland`, `cfroz` (coastal flood), `overlayzoning`, `fs`, `ioz`, `its`, `usm`, `waynflete` | Parcel-based zoning. Zone codes include RN-1…RN-6, IR-1/IR-2(/IR-3?), B-*, TOD-*, contract zones `C##`, `ROW`. Includes a `ROW` zone |
| `portland_zoning_overlays/shoreland_overlay` | 26856 | 3 | `zone_` | From the Jan 21, 2025 zoning map service. Compare with the parcel-layer `shoreland` flag |
| `portland_zoning_overlays/coastal_flood_resilience_overlay` | 26856 | 1 | | |
| `portland_zoning_overlays/institutional_overlays` | 26856 | 6 | `zoning` | |
| `portland_historic/historic_districts` | 26856 | 13 | `DISTRICT`, `Name` | Local districts → Certificate of Appropriateness (EC-2) |
| `portland_historic/historic_landmarks` | 26856 | 90 | `Landmark`, `Address` | |
| `portland_fema_sfha/portland_sfha_revised` | **102100** | 552 | `FLD_ZONE`, `ZONE_SUBTY`, `SFHA_TF`, `STATIC_BFE` | Web Mercator source; check vintage vs. the LOMR |
| `portland_fema_lomr/fema_lomr_2024` | 26856 | 354 | same FIRM fields | LOMR approved June 21, 2024 |
| `portland_coastal_bluffs/coastal_bluffs` | 26856 | 86 | `stability`, `hazard` | Maine Geological Survey data |
| `portland_buildings/buildings` | 26856 | 30,691 | `CBL`, `ADDRESS`, `BLDGSTATUS` | Footprint date unknown, so check the dq rule. Sheds may be missing |
| `portland_streets/road_centerlines` | 26856 | 4,015 | `NAME`, `ST_NAME`, `ST_TYPE`, `NotBuilt` | No ROW polygons, so front-line detection uses centerlines + width. Exclude `NotBuilt` paper streets with care |
| `portland_address_points/address_points` | 26856 | 22,140 | `ADDRESS`, `UNIT`, `CBL`, `LEAD_CBL`, `ZIP` | Address → parcel via the CBL ↔ parcel id format (normalize spaces) or point-in-polygon |
| `portland_assessor_2023/parcel_list_assessor_10182023` | — | 24,727 | `PARCEL_ID`, `LIVING_UNITS`, `LAND_USE_CODE`, `ZONING` (pre-ReCode codes?), `LOT_ACRES` | 2023 vintage, so zoning codes may be pre-ReCode R-zones. No gross floor area here (needed for the ADU size cap) |
| `portland_permits/units_constructed_2015_2025` | **102100** | 692 | `Permit_Type`, `Work_Class`, `Permit_Description`, `Main_Address` | For validation (§13.2) and "ADUs on your street" |
| `portland_permits/demolitions_2015_2025` | 26856 | 255 | | |
| `portland_impervious/impervious_surface` | 26856 | 32,816 | CAD-export fields | Possible alternative for coverage checks |
| `pwd_service_areas/*` | 26856 | 10 / 14 | `TOWN` | Portland Water District (`services1.arcgis.com/O7L67TWzb121qzGk`); island sewer status (EC-1) |
| `portland_boundary/city_boundary` | 26856 | 29 | `Name` | Mainland + islands |
| `usda_ssurgo/*` | — | 3,518 polygons, 70 mukeys | `brockdepmin` (muaggatt), `corestrictions.reskind`/`resdept_r`, component `comppct_r` | Area symbol ME005 (Cumberland). The bbox clip may cut the islands, so check coverage |
| `usgs_3dep_dem/*.tif` | | | 1 m DEM, peninsula clip | `.tif` is gitignored |
