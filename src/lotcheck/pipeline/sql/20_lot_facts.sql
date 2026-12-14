-- Stage 3: per-lot facts (one row per lot in lc.lot_facts, plus lc.lot_zones, lc.lot_buildings,
-- lc.lot_edges). All areas sq ft, distances ft (EPSG:26856).

-- ------------------------------------------------------------------ zones (largest-overlap rule)
DROP TABLE IF EXISTS lc.lot_zones CASCADE;
CREATE TABLE lc.lot_zones AS
SELECT p.lot_id, z.zone_code, sum(ST_Area(ST_Intersection(p.geom, z.geom))) AS overlap_sqft
FROM lc.parcels p JOIN lc.zoning z ON ST_Intersects(p.geom, z.geom)
WHERE z.zone_code IS NOT NULL AND z.zone_code <> 'ROW'
GROUP BY p.lot_id, z.zone_code;
DELETE FROM lc.lot_zones WHERE overlap_sqft < 1;
CREATE INDEX ON lc.lot_zones (lot_id);

-- ------------------------------------------------------------------ buildings on lot
-- A footprint belongs to the lot holding >= 50% of its area (stops neighbours' eaves leaking in).
DROP TABLE IF EXISTS lc.lot_buildings CASCADE;
CREATE TABLE lc.lot_buildings AS
SELECT p.lot_id, b.building_id, ST_Area(b.geom) AS footprint_sqft, b.geom
FROM lc.parcels p JOIN lc.buildings b ON ST_Intersects(p.geom, b.geom)
WHERE ST_Area(ST_Intersection(p.geom, b.geom)) >= 0.5 * ST_Area(b.geom);
CREATE INDEX ON lc.lot_buildings (lot_id);

-- ------------------------------------------------------------------ lot edges + front-line detection
-- A boundary segment is a FRONT lot line when it abuts the right-of-way (midpoint within 3 ft of the
-- ROW polygon in the zoning layer) AND a named street centerline lies within 75 ft of its midpoint
-- (the second test drops shoreline edges, because the ROW polygon also covers open water).
DROP TABLE IF EXISTS lc.lot_edges CASCADE;
CREATE TABLE lc.lot_edges AS
WITH segs AS (
  SELECT p.lot_id, d.path AS path, d.geom::geometry(LineString, 26856) AS geom
  FROM lc.parcels p
  CROSS JOIN LATERAL ST_DumpSegments(ST_Boundary(p.geom)) d
)
SELECT s.lot_id, row_number() OVER (PARTITION BY s.lot_id ORDER BY s.path) AS seq,
       ST_Length(s.geom) AS length_ft, s.geom,
       EXISTS (SELECT 1 FROM lc.row_parts r WHERE ST_DWithin(r.geom, ST_LineInterpolatePoint(s.geom, 0.5), 3)) AS abuts_row,
       st.name AS street_name, st.dist AS street_dist_ft
FROM segs s
LEFT JOIN LATERAL (
  SELECT x.name, ST_Distance(x.geom, ST_LineInterpolatePoint(s.geom, 0.5)) AS dist
  FROM lc.streets x
  WHERE x.name IS NOT NULL AND ST_DWithin(x.geom, ST_LineInterpolatePoint(s.geom, 0.5), 75)
  ORDER BY x.geom <-> ST_LineInterpolatePoint(s.geom, 0.5) LIMIT 1
) st ON true
WHERE ST_Length(s.geom) > 0.05;
ALTER TABLE lc.lot_edges ADD COLUMN is_front boolean;
UPDATE lc.lot_edges SET is_front = abuts_row AND street_name IS NOT NULL;
CREATE INDEX ON lc.lot_edges (lot_id);

-- Street frontage summary per lot: streets with >= 15 ft of front line count toward corner detection.
DROP TABLE IF EXISTS lc.lot_frontage CASCADE;
CREATE TABLE lc.lot_frontage AS
-- bearing_deg = direction (0-180) of the longest front segment on that street.
SELECT lot_id, street_name, sum(length_ft) AS frontage_ft,
       (array_agg(mod(degrees(ST_Azimuth(ST_StartPoint(geom), ST_EndPoint(geom)))::numeric, 180) ORDER BY length_ft DESC))[1] AS bearing_deg
FROM lc.lot_edges WHERE is_front GROUP BY lot_id, street_name;
CREATE INDEX ON lc.lot_frontage (lot_id);

-- Corner vs through lot: two streets with >= 15 ft frontage each whose front lines meet at an
-- angle (45-135 deg) -> corner; roughly parallel (< 45 deg) -> through lot (front + rear streets).
DROP TABLE IF EXISTS lc.lot_street_pairs CASCADE;
CREATE TABLE lc.lot_street_pairs AS
SELECT a.lot_id,
       bool_or(least(abs(a.bearing_deg - b.bearing_deg), 180 - abs(a.bearing_deg - b.bearing_deg)) >= 45) AS has_corner_pair,
       bool_or(least(abs(a.bearing_deg - b.bearing_deg), 180 - abs(a.bearing_deg - b.bearing_deg)) < 45) AS has_parallel_pair
FROM lc.lot_frontage a JOIN lc.lot_frontage b ON a.lot_id = b.lot_id AND a.street_name < b.street_name
WHERE a.frontage_ft >= 15 AND b.frontage_ft >= 15
GROUP BY a.lot_id;
CREATE UNIQUE INDEX ON lc.lot_street_pairs (lot_id);

-- ------------------------------------------------------------------ overlays (share of lot)
DROP TABLE IF EXISTS lc.lot_overlays CASCADE;
CREATE TABLE lc.lot_overlays (lot_id text, type text, name text, overlap_sqft double precision,
                              min_boundary_dist_ft double precision);
INSERT INTO lc.lot_overlays
SELECT p.lot_id, 'historic_' || h.kind, h.name, sum(ST_Area(ST_Intersection(p.geom, h.geom))), NULL
FROM lc.parcels p JOIN lc.historic h ON ST_Intersects(p.geom, h.geom) GROUP BY 1, 2, 3;
INSERT INTO lc.lot_overlays
SELECT p.lot_id, 'flood', f.fld_zone, ST_Area(ST_Union(ST_Intersection(p.geom, f.geom))), NULL
FROM lc.parcels p JOIN lc.flood f ON ST_Intersects(p.geom, f.geom) WHERE f.sfha GROUP BY 1, 2, 3;
INSERT INTO lc.lot_overlays
SELECT p.lot_id, s.kind, s.name, ST_Area(ST_Union(ST_Intersection(p.geom, s.geom))), NULL
FROM lc.parcels p JOIN lc.shoreland s ON ST_Intersects(p.geom, s.geom) GROUP BY 1, 2, 3;
INSERT INTO lc.lot_overlays
SELECT p.lot_id, 'coastal_flood_resilience', 'CFROZ', ST_Area(ST_Union(ST_Intersection(p.geom, c.geom))), NULL
FROM lc.parcels p JOIN lc.cfroz c ON ST_Intersects(p.geom, c.geom) GROUP BY 1, 2, 3;
DELETE FROM lc.lot_overlays WHERE overlap_sqft < 1;
CREATE INDEX ON lc.lot_overlays (lot_id);

-- ------------------------------------------------------------------ soils: shallowest bedrock among map units covering >= 15% of the lot
DROP TABLE IF EXISTS lc.lot_soils CASCADE;
CREATE TABLE lc.lot_soils AS
SELECT p.lot_id, s.mukey, sum(ST_Area(ST_Intersection(p.geom, s.geom))) AS overlap_sqft
FROM lc.parcels p JOIN lc.soil_polygons s ON ST_Intersects(p.geom, s.geom) GROUP BY 1, 2;
CREATE INDEX ON lc.lot_soils (lot_id);

-- ------------------------------------------------------------------ address
-- Prefer the parcel's own situs (ST_NUM + ST_NAME); else the primary address point inside the lot.
DROP TABLE IF EXISTS lc.lot_address CASCADE;
CREATE TABLE lc.lot_address AS
SELECT p.lot_id,
       CASE WHEN p.st_num IS NOT NULL AND p.st_num <> '0' AND p.st_name IS NOT NULL
            THEN p.st_num || ' ' || p.st_name ELSE ap.address END AS address,
       CASE WHEN p.st_num IS NOT NULL AND p.st_num <> '0' AND p.st_name IS NOT NULL THEN 'parcel_situs'
            WHEN ap.address IS NOT NULL THEN 'address_point' END AS address_source
FROM lc.parcels p
LEFT JOIN LATERAL (
  SELECT a.address FROM lc.address_points a
  WHERE ST_Intersects(p.geom, a.geom) AND a.address IS NOT NULL
  ORDER BY (a.status = 'primary') DESC NULLS LAST, a.fid LIMIT 1
) ap ON true;
CREATE UNIQUE INDEX ON lc.lot_address (lot_id);

-- ------------------------------------------------------------------ the lot facts table
DROP TABLE IF EXISTS lc.lot_facts CASCADE;
CREATE TABLE lc.lot_facts AS
WITH z AS (
  SELECT lot_id,
         (array_agg(zone_code ORDER BY overlap_sqft DESC))[1] AS zone_code,
         max(overlap_sqft) / nullif(sum(overlap_sqft), 0) AS zone_share,
         jsonb_agg(jsonb_build_object('code', zone_code, 'sqft', round(overlap_sqft::numeric, 1))
                   ORDER BY overlap_sqft DESC) AS zones
  FROM lc.lot_zones GROUP BY lot_id
), b AS (
  SELECT lot_id, count(*) AS n_buildings, sum(footprint_sqft) AS building_sqft, max(footprint_sqft) AS largest_building_sqft
  FROM lc.lot_buildings GROUP BY lot_id
), fr AS (
  SELECT lot_id, sum(frontage_ft) AS frontage_ft,
         count(*) FILTER (WHERE frontage_ft >= 15) AS n_front_streets,
         jsonb_agg(jsonb_build_object('street', street_name, 'frontage_ft', round(frontage_ft::numeric, 1),
                                      'bearing_deg', round(bearing_deg, 1))
                   ORDER BY frontage_ft DESC) AS front_streets
  FROM lc.lot_frontage GROUP BY lot_id
), ov AS (
  SELECT lot_id, jsonb_agg(jsonb_build_object('type', type, 'name', name, 'sqft', round(overlap_sqft::numeric, 1))
                           ORDER BY type, name) AS overlays
  FROM lc.lot_overlays GROUP BY lot_id
), soil AS (
  SELECT ls.lot_id,
         jsonb_agg(jsonb_build_object('mukey', ls.mukey, 'musym', sb.musym, 'muname', sb.muname,
                   'pct', round((100 * ls.overlap_sqft / nullif(ST_Area(p.geom), 0))::numeric, 1),
                   'depth_to_bedrock_in', sb.depth_to_bedrock_in, 'basis', sb.basis) ORDER BY ls.overlap_sqft DESC) AS soils,
         min(sb.depth_to_bedrock_in) FILTER (WHERE ls.overlap_sqft >= 0.15 * ST_Area(p.geom)) AS depth_to_bedrock_in
  FROM lc.lot_soils ls JOIN lc.soil_bedrock sb USING (mukey) JOIN lc.parcels p USING (lot_id)
  GROUP BY ls.lot_id
), imp AS (
  SELECT p.lot_id, ST_Area(ST_Union(ST_Intersection(p.geom, i.geom))) AS impervious_sqft
  FROM lc.parcels p JOIN lc.impervious i ON ST_Intersects(p.geom, i.geom)
  WHERE i.layer NOT IN ('Road', 'Sidewalk', 'Road Gravel', 'Road Unpaved', 'Road Shoulder', 'Bridge')
  GROUP BY p.lot_id
), land AS (
  SELECT DISTINCT ON (p.lot_id) p.lot_id, la.name AS land_area, la.is_island
  FROM lc.parcels p JOIN lc.land_areas la ON ST_Intersects(la.geom, ST_PointOnSurface(p.geom))
  ORDER BY p.lot_id, la.is_island DESC
)
SELECT
  p.lot_id, p.parcel_id, a.address, a.address_source,
  p.land_use, a2.land_use_code AS assessor_land_use, coalesce(a2.living_units, p.units) AS living_units,
  -- Owner-occupancy PROXY (no owner-occupancy field exists): owner mailing address equals the site address.
  CASE WHEN a2.mailing_address IS NULL OR a.address IS NULL THEN NULL
       ELSE (a2.mailing_address = upper(a.address) AND coalesce(a2.mailing_city, 'PORTLAND') = 'PORTLAND') END AS owner_occupied_proxy,
  p.stories, p.year_built, p.n_parts, p.n_source_rows,
  ST_Area(p.geom) AS area_sqft, p.assessor_sqft,
  z.zone_code, z.zone_share, z.zones, (z.zone_share < 0.95) AS split_zoned,
  coalesce(b.n_buildings, 0) AS n_buildings, coalesce(b.building_sqft, 0) AS building_sqft, b.largest_building_sqft,
  coalesce(fr.frontage_ft, 0) AS frontage_ft, coalesce(sp.has_corner_pair, false) AS is_corner,
  coalesce(sp.has_parallel_pair AND NOT sp.has_corner_pair, false) AS is_through,
  coalesce(fr.front_streets, '[]'::jsonb) AS front_streets,
  coalesce(ov.overlays, '[]'::jsonb) AS overlays,
  soil.depth_to_bedrock_in, coalesce(soil.soils, '[]'::jsonb) AS soils,
  coalesce(imp.impervious_sqft, 0) AS impervious_sqft,
  land.land_area, coalesce(land.is_island, false) AS is_island,
  EXISTS (SELECT 1 FROM lc.sewer_area s WHERE ST_Intersects(s.geom, ST_PointOnSurface(p.geom))) AS in_pwd_sewer_area,
  EXISTS (SELECT 1 FROM lc.water_area w WHERE ST_Intersects(w.geom, ST_PointOnSurface(p.geom))) AS in_pwd_water_area,
  ST_X(ST_Transform(ST_PointOnSurface(p.geom), 4326)) AS lon,
  ST_Y(ST_Transform(ST_PointOnSurface(p.geom), 4326)) AS lat
FROM lc.parcels p
LEFT JOIN lc.lot_address a USING (lot_id)
LEFT JOIN lc.assessor a2 ON a2.parcel_id = p.parcel_id
LEFT JOIN z USING (lot_id) LEFT JOIN b USING (lot_id) LEFT JOIN fr USING (lot_id) LEFT JOIN lc.lot_street_pairs sp USING (lot_id)
LEFT JOIN ov USING (lot_id) LEFT JOIN soil USING (lot_id) LEFT JOIN imp USING (lot_id) LEFT JOIN land USING (lot_id);
ALTER TABLE lc.lot_facts ADD PRIMARY KEY (lot_id);
CREATE INDEX ON lc.lot_facts (zone_code);
CREATE INDEX ON lc.lot_facts (upper(address));
ANALYZE lc.lot_facts;
