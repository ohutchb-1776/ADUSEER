# Integration notes (append-only; each workstream adds dated entries)

## Blocked hosts

## 2026-12-14 — Spec workstream (docs/spec.md)
- **Cost model:** spec assumes rent and voucher assumptions live in `config/cost_assumptions.yaml` with key prefixes `rent_`, `voucher_`, plus `ledge_high_max_in`, `ledge_moderate_max_in`, `access_min_truck_path_ft`, `access_max_crane_reach_ft`. Each assumption needs `id, value, unit, source, source_date, quality` where quality ∈ {quote_or_local_data, regional_index, national_adjusted, founder_estimate} (used for confidence, spec §4.2).
- **Engine:** spec §6.2 needs two planning defaults in `config/` (not rules YAML), labelled as planning assumptions: `planning_min_building_separation_ft` (used only if the separation rule is null) and `planning_min_adu_width_ft`. Engine should store area removed per constraint step for explanations/tests.
- **Rules research:** spec needs rules (any ids) for: corner-lot front setbacks, ADU-to-building separation, "no ADU between principal structure and front lot line", detached accessory setbacks per zone, shoreland structure setback and per-unit lot area/frontage, flood prohibitions (floodway/VE). Null is fine; engine reports "can't tell yet".
- **Data sources:** spec needs, if available: street ROW or centerline (front-line detection), assessor unit count + gross floor area + condo flag, sewer/water service (islands), SSURGO depth to bedrock, issued ADU permits with addresses/years (validation + "ADUs on your street").
- **Pipeline/engine:** acceptance tests expected in `tests/acceptance/`, reading `data/test_addresses.csv` (spec §12, AC-30).

### 2026-12-14 — Cost model workstream
Blocked or unreadable hosts:
- `www.huduser.gov`: reachable, but returns HTTP 202 with an AWS WAF challenge to curl and WebFetch. FMR tables could not be read directly.
- `porthouse.org`: Portland Housing Authority, payment standard PDF `DocumentCenter/View/1408`. Proxy refused it.
- `portlandhousing.org`: not reachable.
- `nlihc.org`, `www.zillow.com`, `www.rentometer.com`, `www.furnishedfinder.com`, `fred.stlouisfed.org`, `www.cmpco.com`: proxy refused them.
- `www.maine.gov`: returned 403.

Notes for other workstreams:
- **Root package.** Created a minimal root `pyproject.toml` (name `lotcheck`, hatchling, src layout, deps pyyaml and pydantic, dev pytest). `src/lotcheck/` has no `__init__.py`; it works as a namespace package. The pipeline/engine owner may add one, which is harmless.
- **Engine API.** `from lotcheck.costmodel import CostInputs, run`, then `run(CostInputs(adu_sqft=..., bedrooms=..., depth_to_bedrock_in=<SSURGO in or None>, crane_ok=..., side_yard_clearance_ft=...), rules_notes=[...] or {"mid_term": [...], "all": [...]})`. It returns `{"cost": answers.cost, "earnings": answers.earnings}`.
- **Rules notes.** STR and rent-control notes should come from the rules engine through `rules_notes`. The model passes them through and does not interpret them.
- **Citation fields.** Cost citations use `rule_id` = assumption id, and `verification` is one of `primary|secondary|estimate`. These are cost-assumption levels, not the rules vocabulary. Each citation also carries `assumption_id` and `as_of`.
- **Extra output keys.** Outputs carry keys beyond CONTRACT.md: ranges, `ten_year`, `annual_noi`, `annual_debt_service`, `project_cost`, `notes`. The web app may ignore them.
- **Ledge input.** Expects SSURGO depth to bedrock in inches (`brockdepmin` is in cm, so convert by ÷ 2.54). Tiers: <40 in high, 40–72 moderate, ≥72 low, null unknown.
- **Rules research request.** Please confirm the city ADU sprinkler and sewer triggers and the impact-fee amounts. They are currently estimates in `config/cost_assumptions.yaml` (`sprinkler_system`, `impact_and_connection_fees`).

## 2026-12-14 — Rules research workstream
### Blocked hosts (rules research)
- `www.maine.gov` — HTTP 403 from origin CloudFront ("Request blocked") for DEP Ch. 1000 and MOCA guidance PDFs (not a proxy denial). DEP Ch. 1000 and MOCA guidance unread.
- `www.portlandmaine.gov` — TLS verify failure: server sends leaf cert only (missing "Network Solutions RSA OV SSL CA 3" intermediate); `crt.netsolssl.com` (AIA fetch) is proxy-blocked (403). City docs were taken from `content.civicplus.com` instead.
- `crt.netsolssl.com`, `www.law.cornell.edu` — proxy 403 (policy).
### Notes for other workstreams
- **Engine:** rules file `rules/portland-maine-adu-rules.yaml` (94 rules). Per-zone mappings in `city_zone_*` rules; some values are nested mappings (e.g., `{base: 20, alternative: avg_minus_5}`, island `{standard, small_island_lot}`), so do not assume scalars. Detached ADUs use the small-accessory side/rear setbacks (`city_zone_*_accessory_small_ft`) and are EXEMPT from lot coverage (`city_adu_coverage_density_exempt`) but NOT from landscaped open space or shoreland 20% non-vegetated. Max ADU size needs principal-unit GFA (2/3 rule). Corner lot: front lot line = shorter street line.
- **Data sources:** zoning layer codes expected: RN-1..RN-6, IR-1, IR-2, I-B, B-1, B-2, B-2b, B-3..B-6, TOD-1, TOD-2 (+ industrial/open space/waterfront). IR-3 no longer exists in code; flag if present. Needed layers: Shoreland Overlay, Coastal Flood Resilience Overlay, FEMA SFHA (VE/AE), historic districts, accepted streets, public sewer/water (islands), Peaks small island lots.
- **Spec:** ADU-to-building separation = null (no zoning rule found) → planning default. RN-5/RN-6 and B/TOD zones do not permit new 1–4 family buildings.

## 2026-12-14: Web app
- Blocked host: `tiles.openfreemap.org` (default basemap). The map falls back to a plain background and still draws the lot. Override with `NEXT_PUBLIC_MAP_STYLE_URL`.
- The web app reads `web/public/data/lots/<lot_id>.json` and `web/public/data/address-index.json` from disk per request, so engine output needs no web rebuild. The current files are FIXTURES (`"fixture": true`, addresses start with "FIXTURE"); the engine should overwrite or delete them.
- For the engine: the validator (`web/lib/lot-report.ts`) accepts `null` for unknown numbers, a bare Polygon/MultiPolygon or a Feature for geometries, and a blank `confidence_label` (derived from `confidence`). `can_i.adu_allowed` may be `null` (shown as "Unclear"). Extra keys are allowed.
- Contract requests (not blocking): (1) building heights on `existing_buildings` (the 3D view assumes 24 ft for now); (2) an optional top-level `fixture` boolean, which the web app already reads to show a "sample data" banner.
- Report requests are appended to `web/data/report-requests.jsonl` (gitignored). The store is an interface in `web/lib/report-requests/store.ts`, so it can be swapped for a database.
