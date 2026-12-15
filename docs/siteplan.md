# Preliminary site plan PDF (`src/lotcheck/siteplan/`)

v1.1 permit readiness deliverable (CONTRACT.md, "v1.1 scope change"). This module turns one lot report JSON into a one-page
**preliminary** site plan. A builder can give it to a designer or bring it to a pre-application meeting.

> PRELIMINARY — NOT FOR CONSTRUCTION — based on public GIS data, not a survey; verify with a licensed surveyor and
> Portland Permitting & Inspections. (This banner appears on every sheet.)

## Usage
```bash
uv run python -m lotcheck.siteplan web/public/data/lots/069-C012001.json -o out.pdf
uv run python -m lotcheck.siteplan web/public/data/lots/*.json            # -> web/public/data/plans/<lot_id>.pdf
uv run python -m lotcheck.siteplan lot.json -o out.pdf --paper tabloid     # default: letter landscape
```
```python
from lotcheck.siteplan import generate_site_plan, build_plan
generate_site_plan(report_dict, "web/public/data/plans/<lot_id>.pdf")   # returns the Path
plan = build_plan(report_dict)   # geometry only (runs, setback envelope, ADU placement), no drawing
```
For batch runs, the CLI keeps going when one lot fails and then exits 1. Dependency: `matplotlib`. Tests also need `pypdf` (dev).

## What is on the sheet
- **Plan (north up, grid north of NAD83(HARN) / Maine West ftUS, EPSG:26856):** The lot boundary is drawn with an edge length in feet on every lot line; no bearings. Street lot lines are drawn heavy and labelled with the street name and lot-line kind. Dashed setback lines have callouts. Existing buildings are hatched, with footprint sq ft. The buildable area is shaded green. Overlays that have geometry are hatched (historic, flood, shoreland, resource protection). The proposed ADU is drawn with its size, the perpendicular distance to the two nearest lot lines, and the distance to the house. The sheet also has a north arrow, a graphic scale bar, and a standard engineering scale (1" = 5'…1000') that is stated for 100% printing.
- **Right panel:**
  - Legend.
  - Key code values, each with a short citation: zone, setbacks, max height, max ADU size, footprint that fits, lot coverage (marked as ADU-exempt when the report says so), landscaped open space, and units allowed. When a citation is missing, the panel says "citation not in report — verify". A verification other than `primary_text` is shown in brackets.
  - ADU summary.
  - Overlays with their effect and citation.
  - Permit readiness: status, reviews triggered, and the checklist with `[x] have / [ ] needed / [?] unknown / [!] blocker`. When it is null, the panel says "not yet available".
  - Notes, followed by the `where` caveats. These are cut off with "… more in the online report" if they do not fit.
- **Title block:** Lot Check Portland, address, parcel id, lot id, zone, lot area, frontage, date generated, report date, and sheet SP-1. Fixtures show "SAMPLE DATA".

## How the geometry is derived
- All geometry is reprojected from EPSG:4326 to EPSG:26856 (ftUS). Invalid input is repaired with `make_valid`.
- **Lot lines:** The engine's `lot.lot_lines` has one entry per exterior-ring edge, in ring order. These entries are matched to ring segments by length (allowing a cyclic shift or a reversed ring). Each edge gets its kind, street and setback from that match. Consecutive segments that have the same kind/street/setback and run within 10° of each other are merged into one dimension. A row of three or more short (<20 ft) runs becomes one "(curve)" dimension, for example cul-de-sac frontage.
- **No `lot_lines`** (the web fixtures): the front is *inferred* as the edge whose length matches `frontage_ft` (the one closest to the house if several match). Rear and side follow the engine's rule, and setbacks come from `where.setbacks_ft`. The sheet labels this "(inferred)". If nothing matches, the street side is not labelled and setback lines are not drawn, and the sheet says so.
- **Setback lines** = the lot minus a flat-capped buffer of each edge by its setback. The buildable area itself is the **engine's** `where.buildable_area`; this module does not recompute it.
- **Proposed ADU:** an illustrative rectangle, axis-aligned to the lot frame (the longest straight front line, or else the long side of the lot's minimum rotated rectangle). It has whole-foot sides and area ≤ `where.max_adu_footprint_sqft`.
  - Aspect ratios are tried in this order: 1:1.5, 1.25, 1, 1.75, 2, 2.5, 3. If none fits, the area is scaled down by 6% and the search repeats.
  - The minimum is 10 ft per side and 150 sq ft.
  - Fit is tested on a raster of the eroded buildable area (0.25–1 ft cells, prefix sums), then confirmed with shapely.
  - Position: farthest from the front lot line, then farthest from the house. This is a pre-check convention, not a design recommendation. Utility runs may favour a closer spot.
- **Edge cases:**
  - `buildable_area` null: the lot is drawn and the sheet notes "No buildable area found…".
  - Max footprint null or 0: no ADU is drawn, with a note.
  - MultiPolygon lots: every part is dimensioned, plus a note when there is more than one part.
  - Tiny lots: a 1" = 5' or 1" = 10' scale, and smaller labels.
  - Missing citations or values: "not in report" or "citation not in report — verify".

## Limits (say these to builders)
- GIS parcel lines are not a boundary survey. They can be several feet off. The dimensions are GIS lengths to 0.1 ft and are not survey precision.
- Front-setback averaging, corner clearance triangles, easements, utilities, slopes, ledge, trees and wetlands are not drawn.
- The required building separation is a planning assumption in the engine (rules oq_7), and is shown in the caveats.
- The overlay extent is drawn only when the report carries overlay geometry.

## Tests
`tests/test_siteplan.py` covers the following:
- A valid one-page PDF with the banner, title and address for every `web/public/data/lots/*.json` (fixtures and real engine exports).
- Synthetic 60×120 ft rectangle: edge lengths, front run, "60.0'"/"120.0'" in the PDF text, ADU inside the buildable area and ≤ cap, distances ≥ setbacks and ≥ 10 ft to the house.
- Null buildable area.
- Missing citations and nulls.
- MultiPolygon lots.
- Tiny lots.
- Inferred front.
- Permit readiness present and null.
- Overlay with geometry.
- The CLI.
- The input report is not mutated.
