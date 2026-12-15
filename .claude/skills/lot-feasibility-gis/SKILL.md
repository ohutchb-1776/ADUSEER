---
name: lot-feasibility-gis
description: Lot Check Portland's parcel-to-buildable-area GIS workflow. Covers loading parcels, zoning, overlays, buildings, streets, flood, historic, shoreland and SSURGO data; reprojecting to the project CRS (EPSG:26856, NAD83(HARN) / Maine West, US survey feet); the parcel ↔ zoning and overlay joins; classifying front, side, rear and corner lot lines; the setback envelope, existing-building separation, front-yard exclusion and min-width opening that yield the buildable area; data-quality (dq) factors; and export to lot JSON in EPSG:4326. Use it whenever someone in this repo works on the pipeline or engine geometry, the PostGIS load, spatial joins, the buildable-area polygon, ledge lookup, access checks or data-quality checks, or debugs a wrong-looking lot map.
---

# Lot feasibility GIS (Lot Check Portland)

Normative sources: `CONTRACT.md` (CRS, lot JSON) and `docs/spec.md` §4.2 (dq factors), §6.2 (the buildable-area algorithm, normative) and §9 (edge cases). This skill is the practical guide. For deeper technique, load **geoai:postgis-spatial-sql** (spatial SQL, indexes, PostGIS vs. DuckDB Spatial) and **geoai:geo-data-engineering** (acquisition, CRS, validity repair, repeatable ETL). For map design, use geoai:cartography-geoviz. For DEM or slope work, use geoai:terrain-hydrology.

## Data catalog
Raw layers are in `data/raw/<source_id>/` with a `*.meta.json` beside each one: source URL, download time, feature count vs. server count, native wkid, fields. `data/sources.yaml` and `docs/data-sources.md` are the planned catalog (Data sources workstream). Both exist now (2026-12-15); the meta.json files hold per-file download details. Layer-specific facts and gotchas are in `references/layers.md`.

## CRS rules
- Analysis and storage: **EPSG:26856, NAD83(HARN) / Maine West (ftUS)**, in US survey feet, with areas in sq ft. Web output is EPSG:4326. This is the coordinator-confirmed project CRS. Portland and Cumberland County are in the Maine **West** state-plane zone, and 26856 is the city's native CRS for its ArcGIS services.
- **Correction history:** CONTRACT.md originally said "EPSG:26847, NAD83 / Maine East (ftUS)"; it has since been corrected to 26856. The original was an error: 26847's area of use excludes Cumberland County. At Portland it has an areal scale of ~1.0003 and grid north rotated about 1.2° (checked with pyproj on 2026-12-14). If any code, config, test or doc still says 26847, flag the mismatch in `docs/integration-notes.md` (append only) for the owning workstream rather than silently mixing CRSs. Never compute some layers in 26847 and others in 26856.
- The raw GeoJSON in `data/raw/` was downloaded as EPSG:4326 from native 26856. Two layers came from Web Mercator (102100): the FEMA SFHA layer and the units-constructed permits. Reproject everything to 26856 before measuring. Never measure area or distance in 4326 or 3857.
- **General lesson:** confirm the state-plane zone for the county (pyproj `CRS(code).area_of_use`), and prefer the source agency's native CRS. Note the datum realization (NAD83 vs. NAD83(HARN)) and the units (ftUS vs. m vs. ft).

## Pipeline (spec §6.2, condensed)
1. **Load and clean.** Reproject to 26856. `ST_MakeValid`, drop slivers < 1 sq ft, dissolve touching multiparts. Null geometries are logged and skipped (parcels has 5). Keep the parcel id as text, because `IAS_PARCEL_ID` contains internal double spaces.
2. **Zone join.** The base zoning layer is **parcel-based** (it carries `ias_parcel_id`, `zone_recod`, `zon_popup` with all zones touching the parcel, and overlay flags such as `shoreland` and `cfroz`). Prefer the attribute join on the parcel id, and confirm it with an area-weighted overlay. Split-zoned means the largest zone covers < 95% of the lot (dq 0.7, EC-8).
3. **Overlay joins.** Shoreland, historic districts and landmarks, coastal flood resilience overlay, FEMA SFHA + LOMR, island areas, PWD sewer and water service areas. Record the distance from the overlay boundary to the lot: if it is < 5 ft, set dq 0.8.
4. **Lot-line classification.** Use the street centerlines (no ROW layer) with a threshold of half the street width + 3 ft. Identify the corner lot, the primary front (the address street) and the rear (farthest and most nearly parallel, within 45°).
5. **Envelope.** One-sided inward buffers per segment by the setback for a detached ADU / accessory structure (rules YAML), unioned and subtracted. If the corner rule is null, apply front setbacks on all street lines, add a caveat, and treat that rule as limiting.
6. **Buildings.** Subtract footprints buffered by the separation (rule, or the planning default from `config/`, labelled as such). The largest footprint is the principal unless the assessor says otherwise.
7. **Front-yard exclusion** (sweep the principal footprint toward each front line), then **overlays** (subtract resource protection and the shoreland structure setback; hatch the SFHA but don't subtract it).
8. **Min width.** Morphological opening by `planning_min_adu_width_ft`/2. Drop pieces below the state minimum ADU size.
9. **Store the area removed per step** (for "what limited it" and for tests). Export to 4326 with ≤ 150 KB per lot JSON.
10. **Ledge.** SSURGO map units under the buildable area: area-weighted, using the shallowest component with ≥ 15% share. "Urban land" → `unknown`.

## Data-quality checks (run before trusting a lot)
Use the dq table from spec §4.2, applied per lot. A runnable checklist with SQL sketches is in `references/qa-checks.md`: parcel area vs. assessor area (5% / 15% thresholds; the `SQFT` attribute is a **string**), multipart parcels, the zoning attribute join vs. the spatial overlay, footprint count vs. assessor units, footprint age, overlay edge proximity, and `feature_count == server_count` in each meta.json.

## Testing geometry
Spec AC-06 to AC-11 and AC-23 are synthetic-geometry tests: a 100×100 lot gives (100−f−r)(100−2s) ± 1 sq ft, the corner lot, the front exclusion, separation ≥ S − 0.5 ft, the empty result, and footprint ≤ min(terms). They live in `tests/test_engine_geometry.py` (AC-30 real lots in `tests/test_engine_acceptance.py`); run `uv run pytest`. Use a real-lot visual check against aerial imagery for the 10 test addresses (`data/test_addresses.csv`).

## References
- `references/layers.md`: per-layer fields, CRS and gotchas.
- `references/qa-checks.md`: data-quality checks and SQL sketches.
