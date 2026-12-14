# Data-quality checks

Run these per load. Record the results so they feed the per-lot `dq` factors (spec §4.2) and the report warnings.

| Check | How | Threshold → dq |
|---|---|---|
| Download completeness | meta.json `feature_count == server_count` | Mismatch → reload. Never silently use a partial layer |
| Geometry validity | `ST_IsValid`; count repaired | Repaired → log |
| Parcel area vs. assessor | `abs(ST_Area(geom) - SQFT::numeric)/SQFT::numeric` (SQFT is text; strip and cast) | ≤ 5% → 1.0; 5–15% → 0.8; > 15% or separated multipart → 0.6 |
| Zoning join agreement | Attribute join on the normalized parcel id vs. area-weighted spatial overlay | Disagreement → investigate. Largest zone < 95% → 0.7 |
| Overlay edge proximity | `ST_Distance(ST_Boundary(overlay), lot)` | < 5 ft or crossing → 0.8 |
| Footprints | Count per lot vs. assessor `LIVING_UNITS` / `UNITS`; footprint source date | Mismatch or > 5 yrs → 0.8; none → 0.5 |
| Front-line detection | Number of front segments found; flag lots, private ways | Ambiguous → 0.6 |
| SSURGO coverage | Map unit present; bedrock value present; component range width | Range > 40 in → 0.7; Urban land / no data → ledge `unknown` |
| CRS sanity | Lot areas in sq ft within the plausible range (100 to 10^7) | Outside → likely a units or CRS bug |
| Determinism | Run the export twice and diff (AC-27) | Must be identical except `generated_at` |

SQL sketch (PostGIS; see geoai:postgis-spatial-sql for indexing and performance):
```sql
-- normalized id
CREATE INDEX ON parcels (regexp_replace(ias_parcel_id, '\s+', ' ', 'g'));
CREATE INDEX ON parcels USING gist (geom);
-- area-weighted zone share per parcel
SELECT p.id, z.zone_recod,
       ST_Area(ST_Intersection(p.geom, z.geom)) / ST_Area(p.geom) AS share
FROM parcels p JOIN zoning z ON ST_Intersects(p.geom, z.geom);
-- parcel vs assessor area
SELECT id, ST_Area(geom) AS gis_sqft, NULLIF(trim(sqft),'')::numeric AS assessor_sqft FROM parcels;
```
Report the counts per check in the pipeline log and in `docs/integration-notes.md` if another workstream needs to act on them.
