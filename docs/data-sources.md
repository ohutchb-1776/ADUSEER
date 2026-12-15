# Data sources: Lot Check Portland (Portland, Maine)

The machine-readable catalog is `data/sources.yaml`. To re-download everything into `data/raw/`, run `uv run python -m lotcheck.fetch` (see docs/pipeline.md, step 0). Each downloaded layer also has a `*.meta.json` next to it in `data/raw/<source_id>/`, with the endpoint, query, timestamp, server count and field list. Data was retrieved on 2026-12-14.

**CRS conventions**
- All downloaded vector layers are GeoJSON in **EPSG:4326**, requested from ArcGIS with `outSR=4326`. Pipeline code should reproject them for analysis.
- The city's native CRS is **EPSG:26856**, NAD83(HARN) / Maine West (ftUS).
- Portland (Cumberland County) is in the Maine **West** state-plane zone. The contract's EPSG:26847 is Maine **East**. See `docs/integration-notes.md`.
- The DEM is in EPSG:26919 (UTM 19N), with NAVD88 elevations in metres.

Most city layers come from one ArcGIS Online org: `https://services1.arcgis.com/Z84SVYy1QoXoOXkk/arcgis/rest/services/` (abbreviated `CITY/` below). Several of the most complete layers sit inside a service called `Energov_Update_TestServer`, described as a "copy of Energov data published to AGOL for testing". It is complete and recent (2025-12-01), but its name could change. Pin the endpoint and watch for drift.

## Source table

| id | What | Endpoint | Format / CRS | Update | License | Status | Count |
|---|---|---|---|---|---|---|---|
| portland_parcels | Tax parcels + assessor attrs (LAND_USE, SQFT, UNITS, STORIES, YRBLT, owner + owner mailing addr) | CITY/Energov_Update_TestServer/FeatureServer/1 | GeoJSON 4326 (native 26856) | irregular, last edit 2025-12-01 | City public GIS, no explicit license | downloaded | 25,500 (25,274 unique ids) |
| portland_zoning_parcel | Post-ReCode base zoning per parcel (`zone_recod`, `zon_popup` = all zones on split lots, `shoreland`, `cfroz`, `overlayzoning`) | CITY/Base_Zoning_2026_08_18/FeatureServer/0 | GeoJSON 4326 (26856) | edited 2026-12-14 | same | downloaded | 25,792 |
| portland_zoning_overlays | Shoreland Zone + RP (resource protection), Coastal Flood Resilience, Institutional overlays | CITY/City_of_Portland_Zoning_Map__Updated_January_21__2025__WFL1/FeatureServer/{14,11,3} | GeoJSON 4326 (26856) | 2026-04-21 | same | downloaded | 3 / 1 / 6 |
| portland_buildings | Building footprints | CITY/Energov_Update_TestServer/FeatureServer/3 | GeoJSON 4326 (26856) | 2025-12-01 | same | downloaded | 30,691 |
| portland_address_points | Address points | CITY/Address_Points/FeatureServer/0 | GeoJSON 4326 (26856) | edited 2026-12-14 | same | downloaded | 22,140 |
| portland_historic | Historic districts (13) + landmarks (90) | CITY/Historic_Districts_Direct/FeatureServer/0; CITY/Energov_Update_TestServer/FeatureServer/15 | GeoJSON 4326 (26856) | rare | same | downloaded | 13 + 90 |
| portland_fema_sfha | FEMA SFHA (DFIRM fields: FLD_ZONE, SFHA_TF, STATIC_BFE), city copy; + LOMR 2024-06-21 | CITY/Portland_SFHA_revised/FeatureServer/0; CITY/FEMA_Approved_LOMR__June_21__2024_/FeatureServer/0 | GeoJSON 4326 (3857 / 26856) | 2024 | FEMA public domain | downloaded | 552 + 354 |
| fema_nfhl | FEMA NFHL authoritative (layer 28) | hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28 | Esri JSON | continuous | public domain | **blocked** (connection reset) | – |
| usda_ssurgo | SSURGO ME005 map unit polygons in city bbox + muaggatt (brockdepmin), component, corestrictions, chorizon (R/Cr), mapunit | sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest (SQL) | GeoJSON 4326 + JSON | annual (saverest 2026-09-15) | public domain | downloaded | 3,518 polys / 70 map units |
| usgs_3dep_dem | 1 m DEM, ME SouthCoastal 2020 lidar, windowed clip of tile x39y484 over the peninsula | tnmaccess.nationalmap.gov/api/v1/products → prd-tnm.s3.amazonaws.com/.../USGS_1M_19_x39y484_ME_SouthCoastal_2020_A20.tif | GeoTIFF 26919, m NAVD88 | per project | public domain | downloaded (27 MB clip) | 2947×3240 px |
| pwd_service_areas | Portland Water District water + wastewater service areas | services1.arcgis.com/O7L67TWzb121qzGk/.../PWD_Water_Service_Area/FeatureServer/0, .../PWD_Wastewater_Service_Area/FeatureServer/0 | GeoJSON 4326 (26856) | ~annual export | PWD "preliminary study only" | downloaded | 14 + 10 |
| portland_streets | Road centerlines (no width attribute) | CITY/Energov_Update_TestServer/FeatureServer/14 | GeoJSON 4326 (26856) | 2025-12-01 | city | downloaded | 4,015 |
| portland_impervious | Impervious surfaces incl. 1,535 `Road` pavement polygons (street-width proxy), driveways | CITY/Energov_Update_TestServer/FeatureServer/42 | GeoJSON 4326 (26856) | unknown capture date | city | downloaded | 32,816 |
| portland_permits | Housing units constructed 2015–2025 (permit #, type, units) + demolitions 2015–2025 | CITY/Units_Constructed/FeatureServer/125; CITY/Demolitions_of_Primary_Structures/FeatureServer/0 | GeoJSON 4326 | annual | city | downloaded | 692 + 255 |
| portland_assessor_2023 | Assessor table (assessed values, LIVING_UNITS, mailing address) | CITY/parcel_list_assessor_10182023/FeatureServer/0 | table | snapshot 2023-10-18 | city | downloaded | 24,727 |
| portland_boundary | City boundary incl. islands (Mainland, Peaks, Cliff, ...) | CITY/Energov_Update_TestServer/FeatureServer/51 | GeoJSON 4326 (26856) | rare | city | downloaded | 29 |
| portland_coastal_bluffs | MGS coastal bluff stability | CITY/Coastal_Bluffs/FeatureServer/3 | GeoJSON 4326 (26856) | rare | city/MGS | downloaded | 86 |
| maine_parcels_state | Maine GeoLibrary parcels (geometry + map-bk-lot only) | services1.arcgis.com/RbMX0mRVOFNTdLzd/.../Maine_Parcels_Organized_Towns/FeatureServer/10 | FeatureServer | periodic | GeoLibrary | not downloaded (fallback) | 31,388 in Portland |
| assessor_homestead | Homestead exemption / owner-occupancy | assessors.portlandmaine.gov (web app) | – | – | – | **not found** | – |
| portland_permit_history | Full permit history (Energov CSS) | none public | – | – | – | **not found** | – |
| osm_geofabrik_maine | OSM Maine PBF | download.geofabrik.de/north-america/us/maine-latest.osm.pbf | PBF 4326 | daily | ODbL | **blocked** (connection reset) | – |
| overture_buildings_addresses | Overture buildings/addresses 2026-11-18.0 | s3://overturemaps-us-west-2/release/2026-11-18.0/ | GeoParquet 4326 | monthly | ODbL / CDLA | **blocked** (DuckDB extension host) | – |

These city layers were found but not downloaded. They are documented for later use:
- `CITY/Parcels_with_Access_to_Sewer/FeatureServer/423` (22,801 parcels). A parcel-level sewer proxy.
- `CITY/City_of_Portland_Zoning_Map__Updated_January_21__2025__WFL1/FeatureServer/0`. Parcel × zone split polygons (55,258).
- `CITY/Existing_Land_Use_Map_2026_06_03/FeatureServer/1`.
- `CITY/Residential_Land_Use/FeatureServer/45`.
- `CITY/Energov_Update_TestServer/FeatureServer/40`. City contours (324,540 lines; use LiDAR instead).
- `gis.portlandmaine.gov/maps/rest/services` (the city's on-prem ArcGIS Server, e.g. `planningCadastre/Tax_Parcels`). **Blocked by proxy.**

## Samples and test addresses
- `data/samples/` holds the 200 parcels nearest Munjoy Hill (-70.2505, 43.6640). It also holds the matching zoning records, footprints, address points, centerlines and impervious surfaces, plus the overlays and SSURGO polygons that intersect the area. 50 Peaks Island parcels are included too. See `samples_manifest.json` for details.
- `data/test_addresses.csv` lists 10 real addresses, chosen by script from the downloaded layers:

| Category | Address | Zone |
|---|---|---|
| Typical single-family | 46 Birchvale Dr | RN-1 |
| Typical single-family | 83 Columbia Rd | RN-3 |
| Corner lot (Berkshire Rd / St Jude St) | 37 Berkshire Rd | RN-3 |
| West End historic district | 29 Bowdoin St | RN-2 |
| Shoreland | 3 Helene St | – |
| Small peninsula lot (966 sq ft) | 16 Ponce St | RN-4 |
| Large lot (19,099 sq ft) | 1563 Westbrook St | – |
| Two-family | 46 Carriage Ln | – |
| Partial AE flood (13%) | 16 Levia St | – |
| Peaks Island | 13 Elizabeth St | IR-2 |

  - Lot areas are geometry areas in EPSG:26856.
  - `parcel_id` is copied verbatim from `IAS_PARCEL_ID` and contains an internal double space, e.g. `272  O006001`.

## Gaps

| # | Gap | Impact on engine | Fix |
|---|---|---|---|
| 1 | **No owner-occupancy / homestead field** in any public layer | Rules that depend on owner occupancy can't be evaluated. This includes owner-swap rent scenarios and any owner-occupancy condition. | Proxy for now: owner mailing address (`OWN_ADDR`) matches the site address. Label it low confidence. Ask the Assessor's Office for a bulk export of the homestead-exemption list, or allow host `assessors.portlandmaine.gov` to evaluate its web app. |
| 2 | **Depth to bedrock is weak** | Only 8 of 70 SSURGO map units have `muaggatt.brockdepmin` (values 0, 15 and 46 cm). The peninsula is mostly "Urban land" units with no data. | Use `corestrictions` "Lithic bedrock" `resdept_r`, weighted by `comppct_r` (65 rows). Mark urban-land units `unknown`. Consider adding Maine Geological Survey bedrock/surficial maps; host to identify on maine.gov. |
| 3 | **FEMA NFHL REST unreachable** (`hazards.fema.gov` resets the connection) | We rely on the city's copy (2024-02-26) plus the 2024-06-21 LOMR, so newer LOMRs could be missed. | Fix proxy/TLS for `hazards.fema.gov`, or allow `msc.fema.gov` for the NFHL county download. |
| 4 | **No street-width attribute** | Crane/access estimates and frontage checks have to be inferred. | Estimate width from the city impervious `Road` polygons: area divided by centerline length per segment. Capture date is unknown. OSM `width` tags are sparse; to use them anyway, allow `download.geofabrik.de`, which currently resets. |
| 5 | **No full building-permit history** | Can't detect existing ADUs/permits per lot, and the validation workstream has only 692 unit-producing projects plus 255 demolitions (2015–2025). | Submit a public-records request to Permitting & Inspections for an Energov export (permit #, type, work class, address/CBL, dates), or find the Energov CSS host and allow it. |
| 6 | **No building gross floor area** (parcels have STORIES and UNITS, not sq ft) | ADU size limits that depend on primary-dwelling size are uncertain. | Estimate as footprint area × STORIES (low confidence). Request assessor building-area fields. |
| 7 | **Sewer/water is coarse** (PWD polygons are whole-town) | Can't tell sewered from septic for island lots. | Use the city layer `Parcels_with_Access_to_Sewer` (endpoint above, 22,801 parcels; not yet downloaded). |
| 8 | **Shoreland overlay geometry is invalid** (2 of 3 features), and 4 SFHA features are too | Without `make_valid`, naive overlays mark all of Peaks Island as shoreland. | The pipeline must run `ST_MakeValid` before overlay. Cross-check against the parcel-level `shoreland` field in the zoning layer. |
| 9 | Zoning ↔ parcel key mismatch | 2.7% of parcel IDs have no zoning record (12 of the 200 sample parcels). Split-zoned lots carry one `zone_recod`. | Fall back to a spatial join on parcel × zone. Download the Jan-2025 split layer if split lots matter. |
| 10 | LiDAR coverage is limited to the peninsula clip | Slope can only be computed on the peninsula. | Fetch more `ME_SouthCoastal_2020_A20` tiles through the TNM API (about 436 MB each) or use the 1/3 arc-second seamless DEM. |
| 11 | Overture and OSM not obtained | Low impact, because city footprints and addresses are better. | Allow `extensions.duckdb.org` for DuckDB httpfs/spatial, and fix `download.geofabrik.de`. |
| 12 | City on-prem GIS (`gis.portlandmaine.gov`) blocked | Low impact, because AGOL mirrors cover the needs. | Allow `gis.portlandmaine.gov` if AGOL copies go stale. |
| 13 | Licensing | City AGOL services carry no explicit license. | Ask City GIS to confirm reuse terms before publishing derived lot reports. |
