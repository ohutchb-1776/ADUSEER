# Lot Check Portland: shared contract for all workstreams

Read this before writing code. Every workstream must follow these paths and formats so the pieces fit together.

## Goal (the product we are building)
A homeowner in Portland, Maine enters an address and gets, for their lot:
(a) whether an ADU / extra units are allowed, (b) the buildable area drawn on the lot, (c) a ledge-risk flag,
(d) a Maine-specific cost range, (e) rent scenarios (long-term, mid-term, voucher, owner-swap).
Every answer carries a confidence level and code citations. Reports are estimates; the City of Portland
Permitting & Inspections office makes the final decision. Never present unverified rules as certain.

## Repository layout (who owns what)
| Path | Owner workstream | Contents |
|---|---|---|
| `rules/portland-maine-adu-rules.yaml` | Rules research | Machine-readable rules (schema below) |
| `docs/research/` | Rules research | Research report, open questions for the city |
| `data/raw/<source_id>/` | Data sources | Downloaded samples/full layers, untouched |
| `data/sources.yaml` + `docs/data-sources.md` | Data sources | Source catalog + gaps report |
| `data/test_addresses.csv` | Data sources | 10 real Portland test addresses with why each was chosen |
| `docs/spec.md` | Spec | Product spec + acceptance criteria |
| `config/cost_assumptions.yaml`, `src/lotcheck/costmodel/` | Cost model | Named, sourced, editable assumptions + model |
| `docker-compose.yml`, `src/lotcheck/pipeline/`, `src/lotcheck/engine/` | Pipeline + engine | PostGIS load, rules engine, report export |
| `validation/` | Validation | Permit-record accuracy check |
| `web/` | Web app | Next.js + MapLibre + three.js |
| `discovery-kit/` | Discovery kit | Interview scripts, landing page, tracker |

Python: single uv project at repo root (`pyproject.toml`, package `lotcheck` under `src/`). Tests in `tests/` (pytest).
Do not edit files owned by another workstream; if you need a change there, note it in `docs/integration-notes.md` (append-only).

## Coordinate systems
- Analysis/storage CRS: **EPSG:26856, NAD83(HARN) / Maine West (ftUS) — native CRS of City of Portland and PWD layers. (Corrected from 26847 Maine East, which was wrong: Cumberland County is in the Maine West zone.)**, units US survey feet. All areas in sq ft, distances in ft.
- Web output CRS: EPSG:4326 (lon/lat) GeoJSON.

## Rules YAML schema (`rules/portland-maine-adu-rules.yaml`)
Top-level: `meta`, `sources`, `rules`, `conflicts`, `open_questions`.
Each rule:
```yaml
- id: city_adu_max_count            # domain prefix: state_, city_adu_, city_zone_, shoreland_, historic_, island_, flood_, str_, rent_
  domain: city_adu
  description: Max ADUs per lot
  value: 2                           # number | string | mapping with units; null if unknown
  unit: count
  applies_to: {zones: [RN-1, RN-2], areas: [mainland]}   # zone codes as they appear in the zoning layer
  code_section: "Portland City Code Ch. 14, Sec. 6.6.2.A"
  source_ids: [portland_ch14]
  effective_date: 2024-12-04         # ISO or null
  supersedes: null
  verification: primary_text         # primary_text | statute_extract | primary_snippet | secondary | unverified | conflicting
  notes: ""
```
Engine maps verification -> confidence: primary_text 0.9, statute_extract 0.8, primary_snippet 0.65, secondary 0.5, conflicting 0.35, unverified 0.25.
Per-zone dimensional standards use ids `city_zone_<field>` with `value` as a mapping `{RN-1: 6000, RN-2: ...}`.

## Lot report JSON (engine output, web input)
Engine exports one file per lot to `web/public/data/lots/<lot_id>.json`, plus `web/public/data/address-index.json`
(`[{"address": "123 Main St", "lot_id": "...", "lon": -70.26, "lat": 43.66}]`).
```json
{
  "lot_id": "string", "address": "string",
  "lot": {"geometry": GeoJSON(4326), "area_sqft": 0, "frontage_ft": 0, "is_corner": false},
  "zone": {"code": "RN-3", "name": "string", "citation": Citation},
  "overlays": [{"type": "shoreland|resource_protection|historic|flood|island", "name": "string", "effect": "string", "citation": Citation}],
  "existing_buildings": [{"geometry": GeoJSON, "footprint_sqft": 0}],
  "answers": {
    "can_i":   {"summary": "string", "adu_allowed": true, "max_adus": 1, "max_total_units": 4, "confidence": 0.0, "confidence_label": "high|medium|low", "citations": [Citation], "caveats": ["string"]},
    "where":   {"summary": "string", "buildable_area": GeoJSON|null, "buildable_area_sqft": 0, "max_adu_footprint_sqft": 0,
                "setbacks_ft": {"front": 0, "side": 0, "rear": 0}, "max_lot_coverage_pct": 0, "max_height_ft": 0,
                "max_adu_size_sqft": 0, "confidence": 0.0, "confidence_label": "", "citations": [Citation], "caveats": []},
    "cost":    {"summary": "string", "low": 0, "likely": 0, "high": 0, "build_type": "site_built|modular",
                "ledge": {"risk": "low|moderate|high|unknown", "depth_to_bedrock_in": 0, "source": "SSURGO"},
                "access": {"crane_ok": true, "note": "string"}, "line_items": [{"name": "", "low": 0, "likely": 0, "high": 0, "assumption_ids": []}],
                "confidence": 0.0, "confidence_label": "", "citations": [Citation], "caveats": []},
    "earnings":{"summary": "string", "scenarios": [{"id": "long_term|mid_term|voucher|owner_swap", "label": "", "monthly_income": 0,
                "annual_net_cash_flow": 0, "payback_years": 0, "rules_notes": ["string"], "citations": [Citation]}],
                "confidence": 0.0, "confidence_label": "", "caveats": []}
  },
  "warnings": ["string"],
  "disclaimer": "Estimate only. Verify with the City of Portland Permitting & Inspections office before building.",
  "generated_at": "ISO datetime", "data_versions": {"source_id": "date"}
}
```
`Citation` = `{"rule_id": "", "code_section": "", "source_url": "", "verification": ""}`.
Confidence labels: >=0.75 high, >=0.5 medium, else low.

## Network
The sandbox proxy only allows certain hosts. If a host is refused, record it in `docs/integration-notes.md` under "Blocked hosts" with the exact host name, and continue with what you can. Never fabricate data or rule values to fill a gap: use null + a note.

## v1.1 scope change (2026-12-14): builders first, best use, permit readiness
**Primary customer is now ADU builders / modular dealers / design-build firms** (site pre-checks before a site visit, and permit-ready packets). Homeowners remain a secondary entry point whose main call to action is "get matched with a builder". Builders pay (per pre-check or subscription); homeowners can still order the reviewed report.

Two new keys inside `answers` (engine adds them; web renders them; null allowed until implemented):
```json
"best_use": {
  "summary": "string",
  "recommended_option_id": "adu_detached",
  "options": [{
    "id": "adu_detached|adu_attached_or_internal|two_adus|convert_to_duplex|second_principal_building|max_units",
    "label": "string", "allowed": true, "units_added": 1,
    "buildable_footprint_sqft": 0, "est_cost": {"low": 0, "likely": 0, "high": 0},
    "est_monthly_income": 0, "annual_net_cash_flow": 0, "payback_years": 0,
    "value_added_estimate": {"low": 0, "likely": 0, "high": 0},
    "blockers": ["string"], "reviews_triggered": ["string"],
    "confidence": 0.0, "confidence_label": "", "citations": [Citation]
  }],
  "confidence": 0.0, "confidence_label": "", "caveats": []
},
"permit_readiness": {
  "summary": "string",
  "status": "ready_to_design|needs_info|likely_blocked",
  "permit_path": [{"step": "string", "who": "string", "typical_duration": "string", "citation": Citation}],
  "reviews_triggered": [{"type": "historic_coa|shoreland|flood|site_plan|sewer_connection|sprinkler|planning_board", "why": "string", "citation": Citation}],
  "checklist": [{"id": "string", "item": "string", "status": "have|needed|unknown|blocker", "source": "data|rule|owner|builder", "note": "string", "citation": Citation}],
  "fees_estimate": {"low": 0, "likely": 0, "high": 0, "assumption_ids": []},
  "site_plan_pdf": "/data/plans/<lot_id>.pdf or null",
  "confidence": 0.0, "confidence_label": "", "caveats": []
}
```
Site plan PDF: generated by `src/lotcheck/siteplan/` from a lot report JSON into `web/public/data/plans/<lot_id>.pdf` — "PRELIMINARY — NOT FOR CONSTRUCTION — verify with a survey and Portland Permitting & Inspections".

## v1.2 (2026-12-15): every residential lot, packed

- The web app ships a report for every residential lot (~15,760), not only the 10 test lots. A full report is
  ~66 KB, so `python -m lotcheck.export.pack` stores them in `web/lot-data/`:
  - `dict.json.gz`: `{"format": 1, "values": [...]}`: strings (>= 40 chars) and objects (>= 60 chars as JSON)
    repeated in 3+ reports, stored once.
  - `shards/<map>-<block>.json.gz`: `{lot_id: report}`, where a shared value is replaced by `{"$d": <index>}`.
    The shard key is the lot id up to the first letter after the dash (`256-B005001` -> `256-B`).
  - `manifest.json`: counts and sizes.
  Text is lossless; geometries are simplified at ~0.25 m and rounded to 6 decimals.
- New optional top-level `neighborhood` block (context only, never changes the answers):
  `street {name, residential_lots, lots_where_detached_adu_fits, lots_allowing_adus, buildable_area_percentile,
  lot_size_percentile, median_buildable_area_sqft} | null` and `nearby_adus {radius_ft, count, nearest[{address, year,
  year_kind, sqft, status, neighborhood, distance_ft}], source, note}` from the city's Units Constructed layer.
- `web/public/data/lots/` now holds only the sample fixtures; `web/public/data/address-index.json` (minified) lists
  every packed lot. Clients fetch reports from `GET /api/lot/<lot_id>`.
- Site plan PDFs are pre-rendered only for the 10 test lots; other lots show the drawn plan on the page and can be
  requested through the report form.
- Lot finder (`/builders/find`): `web/public/data/finder.json` = `{"format": 1, "generated_at", "columns": [...],
  "rows": [[...]]}`, one row per packed lot (columns in `src/lotcheck/export/finder.py`), written by the packer.
  The browser filters it locally; filters live in the page URL only (NFR-4).

## v1.3 (2026-12-15): slope, permit timelines, browser site plans

- `site.slope` (nullable): `{grade_pct, median_pct, p90_pct, share_over_15_pct, relief_ft, risk: flat|gentle|moderate|steep,
  basis: buildable_area|lot, note, source}` from the USGS 3DEP 1 m lidar DEM read at 2 m
  (`uv run --with rasterio python -m lotcheck.export.slope`, cached in `data/derived/slope_by_lot.json`). Risk uses
  the grade of a plane fitted to the area. Context only: the cost model does not change.
- `permit_benchmarks`: citywide ADU permit durations (application to issue, issue to completion), counts by year and
  values by ADU type from the city's Units Constructed layer (`lotcheck.export.permits`). Same object on every lot.
- `neighborhood.nearby_adus.nearest[].permit_days`: application-to-issue days for that permit.
- Finder column `slope`; filter "skip moderate or steep slope".
- Lots without a pre-rendered site plan PDF get one drawn in the browser (`web/lib/site-plan-pdf.ts`, jsPDF).
