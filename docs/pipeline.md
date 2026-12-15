# Pipeline: data/raw → PostGIS → per-lot facts

Owner: pipeline + engine workstream. Code: `src/lotcheck/pipeline/`. Tests: `tests/test_pipeline.py`.

## How to run

### Step 0: download the raw data (`data/raw/` is gitignored)
```bash
uv sync
uv run python -m lotcheck.fetch                                       # a few minutes, ~210 MB of vector data
uv run --with rasterio python -m lotcheck.fetch --only usgs_3dep_dem  # optional 27 MB DEM clip (needs rasterio)
```
`lotcheck.fetch` (`src/lotcheck/fetch/`, tests in `tests/test_fetch.py`) re-downloads every source in
`data/sources.yaml` into the same `data/raw/<source_id>/<file>` paths the pipeline reads, the same way the original
download was made (see each `*.meta.json`):
- **City/PWD ArcGIS layers:** `where=1=1&outFields=*&outSR=4326&f=geojson`, paged with `resultOffset` in object-id
  order. The feature count must match the server's `returnCountOnly` count, or the layer fails. A verification run
  on 2026-12-15 produced files byte-identical to the 2026-12-14 ones.
- **SSURGO:** USDA Soil Data Access SQL. ME005 map-unit polygons intersecting the city bbox, then the
  `muaggatt` / `component` / `corestrictions` / `chorizon` (R/Cr) / `mapunit` rows for those map units.
- **3DEP DEM:** finds tile x39y484 through the TNM API, then makes a windowed read of the peninsula over HTTP range requests
  (`/vsicurl/`; the 436 MB tile is not downloaded whole). Writes the same 2947×3240 deflate GeoTIFF, with identical pixels.
  This step needs rasterio, which is not a project dependency, so run it with `uv run --with rasterio`.

Options: `--only id1,id2`, `--force` (existing files are skipped by default), `--dest DIR` (write elsewhere, e.g. to
compare with a known-good copy), `--delay` (min seconds between requests per host, default 0.5), `--retries`
(default 4, exponential backoff; honours `Retry-After`), `--list`. Each run writes or updates `data/raw/manifest.json`
(per file: source id, url, fetched_at, feature count, bytes, sha256, `downloaded`/`present`). Sources with no
local file (`fema_nfhl`, `osm_geofabrik_maine`, `overture_buildings_addresses`, `maine_parcels_state`, and the two
`not_found` ones) are listed with their notes and are not fetched. A host refused by a proxy, or one that keeps
resetting, is reported as "blocked or unreachable". The rest of the run continues, and the exit code is 1.
Files are written as `*.part` and then renamed, so an interrupted run never leaves a truncated file that a later run would skip.

### Path A: Docker (recommended, what the founder should use)
```bash
docker compose up -d                       # PostGIS 16 + 3.4 on localhost:5433 (user/pass/db: lotcheck)
uv run python -m lotcheck.pipeline load    # ~3 min: raw -> layers -> lot facts -> QA
uv run pytest
```
In this sandbox `dockerd` was not running at first; it started with `nohup dockerd &`, and `docker compose up -d`
then worked (image `postgis/postgis:16-3.4`). So path A is what was used here.

### Path B: local PostgreSQL without Docker
If Docker can't run, install PostGIS from the Ubuntu/Debian mirrors and point the pipeline at it:
```bash
apt-get install -y postgresql-16 postgresql-16-postgis-3
service postgresql start
sudo -u postgres psql -c "CREATE ROLE lotcheck LOGIN PASSWORD 'lotcheck' SUPERUSER" -c "CREATE DATABASE lotcheck OWNER lotcheck"
export LOTCHECK_DB_URL=postgresql://lotcheck:lotcheck@localhost:5432/lotcheck
uv run python -m lotcheck.pipeline load
```
Everything reads `LOTCHECK_DB_URL` (default `postgresql://lotcheck:lotcheck@localhost:5433/lotcheck`).
Tests marked `db` skip themselves when the database isn't reachable or isn't loaded.

### Sub-commands
`uv run python -m lotcheck.pipeline [load|raw|layers|facts|qa]`. `load` runs all stages. Every stage drops and
rebuilds its tables, so re-running is safe. Exit code 1 if QA finds a critical issue.

## Design

| Stage | Code | Output |
|---|---|---|
| 1 raw | `load_raw.py` | schema `raw`: one table per file, `props jsonb` + `geom geometry(Geometry,4326)`, untouched. GeoJSON is parsed by PostGIS (`ST_GeomFromGeoJSON`), so no GDAL is needed. |
| 2 layers | `sql/10_layers.sql` | schema `lc`: typed, repaired, reprojected layers in **EPSG:26856** (NAD83(HARN) / Maine West, US survey ft), GiST indexes, `ANALYZE` |
| 3 facts | `sql/20_lot_facts.sql` | `lc.lot_facts` (one row per lot) + `lc.lot_zones`, `lc.lot_buildings`, `lc.lot_edges`, `lc.lot_frontage`, `lc.lot_overlays`, `lc.lot_soils`, `lc.lot_address` |
| 4 QA | `qa.py` | `data/processed/qa_report.json` |

**CRS.** Analysis CRS is EPSG:26856, the City's native CRS (the CONTRACT originally said 26847 Maine East;
corrected by the coordinator, since Portland is in the Maine West zone). Raw files are EPSG:4326. The config constant
is `ANALYSIS_SRID` in `config.py`. The SQL hard-codes 26856, and a test checks that no other SRID appears.

**Geometry repair.** `lc.clean_poly(g)` = `ST_MakeValid` → `ST_CollectionExtract(…,3)` → `ST_Transform(26856)` →
`ST_MakeValid` again → `ST_Multi`. Empty results are dropped. Very large polygons (ROW, flood, shoreland, CFROZ, PWD
areas) are `ST_Subdivide`d so the GiST index stays useful. The 2 invalid shoreland and 4 invalid flood polygons are
repaired before any overlay.

**Lots.** `lc.parcels` = parcels layer, one row per `IAS_PARCEL_ID`. Duplicate ids (226, condo stacks) keep the largest
polygon, and `n_source_rows` records the duplicate count. `lot_id` = parcel id with whitespace replaced by `-`
(e.g. `272-O006001`). The assessor table (no geometry) joins on parcel id.

**Per-lot joins** (`20_lot_facts.sql`):
- **Zone:** largest-overlap rule over the per-parcel base-zoning layer (the `ROW` zone is excluded). `zone_share` is
  the share of the largest zone; `split_zoned` = share < 95%. `zones` lists all zones with their area.
- **Overlays:** historic districts and landmarks, FEMA SFHA (revised layer + 2024 LOMR; `SFHA_TF='T'` only), Shoreland
  Zone, Resource Protection (`zone_ = 'RP'` inside the shoreland layer), Coastal Flood Resilience Overlay. Each stores
  the overlap in sq ft, so % of lot = overlap / area.
- **Buildings:** existing footprints (status `existing` or null) with ≥ 50% of their area inside the lot.
- **Bedrock:** SSURGO map units under the lot. Depth per map unit = the shallowest lithic/paralithic restriction or
  R horizon among components with ≥ 15% share, else `muaggatt.brockdepmin`, converted cm → in. Lot value = the
  shallowest among map units covering ≥ 15% of the lot. Only 8 of 70 map units have a value; all others are null
  (= unknown, not "no ledge").
- **Frontage / corner:** lot boundaries are split into segments (`ST_DumpSegments`). A segment is a **front lot line**
  if its midpoint is within 3 ft of the ROW polygon (zoning layer) **and** a named street centerline is within 75 ft
  (this drops shoreline edges, because the ROW polygon also covers water). The street name comes from the nearest
  centerline. **Corner lot** = two streets, each with ≥ 15 ft of frontage, whose front lines meet at 45–135°.
  Two near-parallel streets make a **through lot** (`is_through`).
- **Address:** the parcel situs (`ST_NUM ST_NAME`) when present and not `0`, else the primary address point inside
  the lot (`address_source` records which).
- **Other:** impervious area (driveways, parking, etc.; roads and sidewalks excluded), island name (city land-area
  polygons), PWD water/sewer service area flags, and an owner-occupancy **proxy** (assessor mailing address = site
  address; flagged as a proxy wherever used).

## Data-quality checks (`data/processed/qa_report.json`)
- Row counts raw → clean per layer, null geometries, and invalid geometries before and after repair.
- SRID of every `lc` geometry table must be 26856 (**critical**). Invalid geometries after repair (**critical**).
  Parcel extent must fall inside the expected Portland box in EPSG:26856 (**critical**; this caught the 26847 → 26856
  switch).
- Parcel id retention ≥ 98% after dedupe (**critical**). `lot_facts` row count = parcels (**critical**).
  Lots without zone ≤ 1% (**critical**; currently 3 lots, all ROW/no-CBL slivers).
- Reported, not fatal: duplicate parcel ids in source, split-zoned lots, null addresses (all lots / residential),
  multipart lots, lots without street frontage, corner lots, parcel vs assessor area mismatch > 15%, lots with a
  bedrock value, island lots, zone counts, and IR-3 presence.

Last run (2026-12-14): PASS. 25,269 lots from 25,500 parcel rows (226 duplicate ids, 5 null geometries); 3 lots without
zone; 231 split-zoned; 1,163 without address (656 residential); about 15% of single-family lots are corners; 3,875 lots
have a bedrock depth.

## Known gaps
- **No street ROW width or accepted-street status.** Front detection uses the ROW polygon + centerlines. Paper streets
  missing from the ROW polygon are not fronts (example: test lot T03, 37 Berkshire Rd, is within 25 ft of the St Jude St
  centerline but the parcel fabric shows no ROW between them, so it is not flagged as a corner).
- **No high-water line / wetland layer.** The shoreland structure setback is measured from a proxy (SSURGO `W` water
  polygons + island coastlines; see docs/engine.md).
- **PWD wastewater service area** covers only part of the mainland, so it is used only as an island sewer signal.
  Mainland lots are assumed sewered.
- **Building floor area** is not in any layer. The engine estimates it as footprint × assessor stories.
- Impervious surfaces come from 2010 aerial mapping.
- The 3DEP DEM and permits layers are not loaded yet (slope analysis and "ADUs on your street" are not built).
- The assessor table is from 2023 (`parcel_list_assessor_10182023`); parcels are from 2025-12.
