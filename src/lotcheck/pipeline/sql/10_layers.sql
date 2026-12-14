-- Stage 2: clean, repair and reproject raw layers into schema `lc` (EPSG:26856, US survey feet).
-- Pattern per layer: ST_MakeValid in source CRS -> ST_CollectionExtract(type) -> ST_Transform(26856)
-- -> ST_Multi; drop empty results. Every table gets a GiST index and ANALYZE.
-- Re-runnable: every table is dropped and rebuilt.

CREATE SCHEMA IF NOT EXISTS lc;

CREATE OR REPLACE FUNCTION lc.clean_poly(g geometry) RETURNS geometry(MultiPolygon, 26856)
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN g IS NULL OR ST_IsEmpty(g) THEN NULL ELSE
    (SELECT CASE WHEN ST_IsEmpty(x) THEN NULL ELSE ST_Multi(x) END
     FROM (SELECT ST_CollectionExtract(ST_MakeValid(
                 ST_Transform(ST_CollectionExtract(ST_MakeValid(g), 3), 26856)), 3) AS x) s)
  END::geometry(MultiPolygon, 26856)
$$;

CREATE OR REPLACE FUNCTION lc.clean_line(g geometry) RETURNS geometry(MultiLineString, 26856)
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN g IS NULL OR ST_IsEmpty(g) THEN NULL
    ELSE ST_Multi(ST_CollectionExtract(ST_Transform(ST_MakeValid(g), 26856), 2)) END::geometry(MultiLineString, 26856)
$$;

CREATE OR REPLACE FUNCTION lc.to_num(t text) RETURNS numeric LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN t ~ '^\s*-?[0-9,]*\.?[0-9]+\s*$' THEN replace(btrim(t), ',', '')::numeric END
$$;

CREATE OR REPLACE FUNCTION lc.nullif_blank(t text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT NULLIF(NULLIF(btrim(t), ''), 'None')
$$;

-- ------------------------------------------------------------------ assessor (no geometry)
DROP TABLE IF EXISTS lc.assessor CASCADE;
CREATE TABLE lc.assessor AS
SELECT DISTINCT ON (props->>'PARCEL_ID')
  props->>'PARCEL_ID'                                   AS parcel_id,
  lc.nullif_blank(props->>'LAND_USE_CODE')              AS land_use_code,
  lc.to_num(props->>'LIVING_UNITS') AS living_units,
  lc.to_num(props->>'LOT_ACRES')    AS lot_acres,
  lc.nullif_blank(props->>'ZONING')                     AS legacy_zoning,
  lc.nullif_blank(props->>'CLASS')                      AS class,
  lc.nullif_blank(props->>'STREET_NO')                  AS street_no,
  lc.nullif_blank(props->>'LOCATION')                   AS location,
  lc.to_num(props->>'ASSE_BLDG')    AS assessed_bldg,
  upper(lc.nullif_blank(props->>'MAILING_ADDRESS')) AS mailing_address,
  upper(lc.nullif_blank(props->>'CITY'))            AS mailing_city
FROM raw.assessor ORDER BY props->>'PARCEL_ID', fid;
CREATE UNIQUE INDEX ON lc.assessor (parcel_id);

-- ------------------------------------------------------------------ parcels (lots)
-- Duplicate IAS_PARCEL_IDs exist in the source (condo stacks): keep the largest polygon per id
-- and record how many source rows shared the id.
DROP TABLE IF EXISTS lc.parcels CASCADE;
CREATE TABLE lc.parcels AS
WITH src AS (
  SELECT fid, props, lc.clean_poly(geom) AS geom FROM raw.parcels WHERE geom IS NOT NULL
), ranked AS (
  SELECT *, row_number() OVER (PARTITION BY props->>'IAS_PARCEL_ID' ORDER BY ST_Area(geom) DESC NULLS LAST, fid) AS rn,
            count(*) OVER (PARTITION BY props->>'IAS_PARCEL_ID') AS n_src
  FROM src WHERE geom IS NOT NULL
)
SELECT
  props->>'IAS_PARCEL_ID'                     AS parcel_id,
  regexp_replace(btrim(props->>'IAS_PARCEL_ID'), '\s+', '-', 'g') AS lot_id,
  lc.nullif_blank(props->>'ST_NUM')           AS st_num,
  lc.nullif_blank(props->>'ST_NAME')          AS st_name,
  lc.nullif_blank(props->>'UNIT_NUM')         AS unit_num,
  lc.nullif_blank(props->>'LAND_USE')         AS land_use,
  lc.to_num(props->>'UNITS')    AS units,
  lc.to_num(props->>'STORIES')  AS stories,
  lc.to_num(props->>'SQFT')     AS assessor_sqft,
  lc.to_num(props->>'YRBLT')::int        AS year_built,
  n_src::int                                  AS n_source_rows,
  ST_NumGeometries(geom)                      AS n_parts,
  geom::geometry(MultiPolygon, 26856)         AS geom
FROM ranked WHERE rn = 1;
ALTER TABLE lc.parcels ADD PRIMARY KEY (parcel_id);
CREATE UNIQUE INDEX ON lc.parcels (lot_id);
CREATE INDEX parcels_geom_gix ON lc.parcels USING gist (geom);

-- ------------------------------------------------------------------ zoning (per-parcel base zoning layer)
DROP TABLE IF EXISTS lc.zoning CASCADE;
CREATE TABLE lc.zoning AS
SELECT fid, btrim(props->>'zone_recod') AS zone_code, lc.nullif_blank(props->>'ias_parcel_id') AS parcel_id,
       lc.nullif_blank(props->>'overlayzoning') AS overlay_text, lc.clean_poly(geom) AS geom
FROM raw.zoning;
DELETE FROM lc.zoning WHERE geom IS NULL;
CREATE INDEX zoning_geom_gix ON lc.zoning USING gist (geom);

-- Right-of-way polygon from the zoning layer (one huge polygon: subdivide for index use).
DROP TABLE IF EXISTS lc.row_parts CASCADE;
CREATE TABLE lc.row_parts AS
SELECT z.fid, part.geom::geometry(Polygon, 26856) AS geom
FROM lc.zoning z CROSS JOIN LATERAL ST_Subdivide(z.geom, 128) AS part(geom)
WHERE z.zone_code = 'ROW';
CREATE INDEX row_parts_geom_gix ON lc.row_parts USING gist (geom);

-- ------------------------------------------------------------------ buildings (existing only)
DROP TABLE IF EXISTS lc.buildings CASCADE;
CREATE TABLE lc.buildings AS
SELECT fid AS building_id, lc.nullif_blank(props->>'BLDGSTATUS') AS status, lc.clean_poly(geom) AS geom
FROM raw.buildings
WHERE coalesce(lc.nullif_blank(props->>'BLDGSTATUS'), 'existing') = 'existing';
DELETE FROM lc.buildings WHERE geom IS NULL;
CREATE INDEX buildings_geom_gix ON lc.buildings USING gist (geom);

-- ------------------------------------------------------------------ flood (FEMA SFHA revised + 2024 LOMR)
DROP TABLE IF EXISTS lc.flood CASCADE;
CREATE TABLE lc.flood AS
SELECT 'sfha_revised'::text AS source, btrim(props->>'FLD_ZONE') AS fld_zone, (props->>'SFHA_TF') = 'T' AS sfha,
       part.geom::geometry(Polygon, 26856) AS geom
FROM raw.flood_sfha CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom)
UNION ALL
SELECT 'lomr_2024', btrim(props->>'FLD_ZONE'), (props->>'SFHA_TF') = 'T', part.geom::geometry(Polygon, 26856)
FROM raw.flood_lomr CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom);
CREATE INDEX flood_geom_gix ON lc.flood USING gist (geom);

-- ------------------------------------------------------------------ shoreland / resource protection
DROP TABLE IF EXISTS lc.shoreland CASCADE;
CREATE TABLE lc.shoreland AS
SELECT CASE WHEN btrim(props->>'zone_') = 'RP' THEN 'resource_protection' ELSE 'shoreland' END AS kind,
       btrim(props->>'zone_') AS name, part.geom::geometry(Polygon, 26856) AS geom
FROM raw.shoreland CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom);
CREATE INDEX shoreland_geom_gix ON lc.shoreland USING gist (geom);

DROP TABLE IF EXISTS lc.cfroz CASCADE;
CREATE TABLE lc.cfroz AS
SELECT part.geom::geometry(Polygon, 26856) AS geom
FROM raw.cfroz CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom);
CREATE INDEX cfroz_geom_gix ON lc.cfroz USING gist (geom);

-- ------------------------------------------------------------------ historic
DROP TABLE IF EXISTS lc.historic CASCADE;
CREATE TABLE lc.historic AS
SELECT 'district'::text AS kind, btrim(coalesce(props->>'Name', props->>'DISTRICT')) AS name, lc.clean_poly(geom) AS geom
FROM raw.historic_districts
UNION ALL
SELECT 'landmark', btrim(props->>'Landmark'), lc.clean_poly(geom) FROM raw.historic_landmarks;
DELETE FROM lc.historic WHERE geom IS NULL;
CREATE INDEX historic_geom_gix ON lc.historic USING gist (geom);

-- ------------------------------------------------------------------ land areas (mainland / islands)
DROP TABLE IF EXISTS lc.land_areas CASCADE;
CREATE TABLE lc.land_areas AS
SELECT fid, coalesce(lc.nullif_blank(props->>'Name'), 'unnamed') AS name,
       coalesce(lc.nullif_blank(props->>'Name'), '') NOT IN ('Mainland', 'Back Cove', 'unnamed', '') AS is_island,
       lc.clean_poly(geom) AS geom
FROM raw.boundary;
CREATE INDEX land_areas_geom_gix ON lc.land_areas USING gist (geom);

-- Public sewer / water (Portland Water District service areas, Portland polygons only).
DROP TABLE IF EXISTS lc.sewer_area CASCADE;
CREATE TABLE lc.sewer_area AS
SELECT part.geom::geometry(Polygon, 26856) AS geom FROM raw.sewer_area
CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom) WHERE props->>'TOWN' = 'Portland';
CREATE INDEX sewer_area_geom_gix ON lc.sewer_area USING gist (geom);
DROP TABLE IF EXISTS lc.water_area CASCADE;
CREATE TABLE lc.water_area AS
SELECT part.geom::geometry(Polygon, 26856) AS geom FROM raw.water_area
CROSS JOIN LATERAL ST_Subdivide(lc.clean_poly(geom), 256) AS part(geom) WHERE props->>'TOWN' = 'Portland';
CREATE INDEX water_area_geom_gix ON lc.water_area USING gist (geom);

-- ------------------------------------------------------------------ address points, streets, impervious
DROP TABLE IF EXISTS lc.address_points CASCADE;
CREATE TABLE lc.address_points AS
SELECT fid, lc.nullif_blank(props->>'ADDRESS') AS address, lc.nullif_blank(props->>'ST_NUM') AS st_num,
       lc.nullif_blank(props->>'ST_NAME') AS st_name, lc.nullif_blank(props->>'UNIT') AS unit,
       lc.nullif_blank(props->>'STATUS') AS status,
       ST_Transform(ST_PointOnSurface(geom), 26856)::geometry(Point, 26856) AS geom
FROM raw.address_points WHERE geom IS NOT NULL;
CREATE INDEX address_points_geom_gix ON lc.address_points USING gist (geom);

DROP TABLE IF EXISTS lc.streets CASCADE;
CREATE TABLE lc.streets AS
SELECT fid, coalesce(lc.nullif_blank(props->>'LABEL_NAME'), lc.nullif_blank(props->>'NAME')) AS name,
       lc.nullif_blank(props->>'NotBuilt') AS not_built, lc.clean_line(geom) AS geom
FROM raw.streets WHERE geom IS NOT NULL;
DELETE FROM lc.streets WHERE geom IS NULL;
CREATE INDEX streets_geom_gix ON lc.streets USING gist (geom);

DROP TABLE IF EXISTS lc.impervious CASCADE;
CREATE TABLE lc.impervious AS
SELECT fid, lc.nullif_blank(props->>'Layer') AS layer, lc.clean_poly(geom) AS geom
FROM raw.impervious WHERE geom IS NOT NULL;
DELETE FROM lc.impervious WHERE geom IS NULL;
CREATE INDEX impervious_geom_gix ON lc.impervious USING gist (geom);

-- ------------------------------------------------------------------ SSURGO: polygons + depth to bedrock per map unit
DROP TABLE IF EXISTS lc.soil_polygons CASCADE;
CREATE TABLE lc.soil_polygons AS
SELECT fid, props->>'mukey' AS mukey, props->>'musym' AS musym, lc.clean_poly(geom) AS geom FROM raw.soil_polygons;
DELETE FROM lc.soil_polygons WHERE geom IS NULL;
CREATE INDEX soil_polygons_geom_gix ON lc.soil_polygons USING gist (geom);

-- Depth to bedrock per map unit (inches). Per spec FR-C1: the shallowest lithic/paralithic
-- bedrock among components with >= 15% share (restriction table, then R horizon), falling back to
-- the map-unit aggregate brockdepmin. SSURGO depths are cm -> / 2.54.
DROP TABLE IF EXISTS lc.soil_bedrock CASCADE;
CREATE TABLE lc.soil_bedrock AS
WITH comp AS (
  SELECT props->>'mukey' AS mukey, props->>'cokey' AS cokey, props->>'compname' AS compname,
         lc.to_num(props->>'comppct_r') AS pct
  FROM raw.ssurgo_component
), restr AS (
  SELECT props->>'cokey' AS cokey, lc.to_num(props->>'resdept_r') AS depth_cm
  FROM raw.ssurgo_corestrictions WHERE props->>'reskind' ILIKE '%bedrock%'
  UNION ALL
  SELECT props->>'cokey', lc.to_num(props->>'hzdept_r') FROM raw.ssurgo_chorizon_bedrock
), comp_depth AS (
  SELECT c.mukey, min(r.depth_cm) AS depth_cm, string_agg(DISTINCT c.compname, ', ') AS comps
  FROM comp c JOIN restr r ON r.cokey = c.cokey
  WHERE c.pct >= 15 AND r.depth_cm IS NOT NULL GROUP BY c.mukey
), mu AS (
  SELECT props->>'mukey' AS mukey, props->>'musym' AS musym, props->>'muname' AS muname,
         lc.to_num(props->>'brockdepmin') AS brockdepmin_cm
  FROM raw.ssurgo_muaggatt
)
SELECT mu.mukey, mu.musym, mu.muname,
       round((coalesce(cd.depth_cm, mu.brockdepmin_cm) / 2.54)::numeric, 1) AS depth_to_bedrock_in,
       CASE WHEN cd.depth_cm IS NOT NULL THEN 'component_restriction_ge15pct'
            WHEN mu.brockdepmin_cm IS NOT NULL THEN 'muaggatt_brockdepmin' END AS basis,
       mu.muname ILIKE '%urban land%' AS is_urban_land
FROM mu LEFT JOIN comp_depth cd USING (mukey);
CREATE UNIQUE INDEX ON lc.soil_bedrock (mukey);

ANALYZE lc.parcels; ANALYZE lc.zoning; ANALYZE lc.buildings; ANALYZE lc.flood; ANALYZE lc.shoreland;
ANALYZE lc.historic; ANALYZE lc.land_areas; ANALYZE lc.address_points; ANALYZE lc.streets;
ANALYZE lc.soil_polygons; ANALYZE lc.row_parts; ANALYZE lc.impervious; ANALYZE lc.cfroz;
