# Integration notes (append-only; each workstream adds dated entries)

## Blocked hosts

## 2026-12-14 — Spec workstream (docs/spec.md)
- **Cost model:** spec assumes rent and voucher assumptions live in `config/cost_assumptions.yaml` with key prefixes `rent_`, `voucher_`, plus `ledge_high_max_in`, `ledge_moderate_max_in`, `access_min_truck_path_ft`, `access_max_crane_reach_ft`. Each assumption needs `id, value, unit, source, source_date, quality` where quality ∈ {quote_or_local_data, regional_index, national_adjusted, founder_estimate} (used for confidence, spec §4.2).
  - **Status (audit 2026-12-15):** RESOLVED differently: assumptions use `verification: primary|secondary|estimate` + `as_of` instead of `quality`/`source_date`; rents are `market_rent_*`/`main_house_rent_*`, vouchers `voucher_*`. The engine maps these to confidence. Spec §4.2 table not updated (deferred to Spec owner).
- **Engine:** spec §6.2 needs two planning defaults in `config/` (not rules YAML), labelled as planning assumptions: `planning_min_building_separation_ft` (used only if the separation rule is null) and `planning_min_adu_width_ft`. Engine should store area removed per constraint step for explanations/tests.
  - **Status (audit 2026-12-15):** RESOLVED: planning defaults live in `src/lotcheck/engine/planning_defaults.yaml` (labelled planning assumptions, conf 0.25); `where.removed_by_step` stores area per step.
- **Rules research:** spec needs rules (any ids) for: corner-lot front setbacks, ADU-to-building separation, "no ADU between principal structure and front lot line", detached accessory setbacks per zone, shoreland structure setback and per-unit lot area/frontage, flood prohibitions (floodway/VE). Null is fine; engine reports "can't tell yet".
  - **Status (audit 2026-12-15):** RESOLVED: all exist (`city_zone_corner_side_setback_ft`, `city_adu_separation_from_principal` (null, oq_7), `city_adu_no_front_placement`, `city_zone_*_accessory_small_ft`, `shoreland_structure_setback_ft`, `shoreland_per_unit_lot_area_frontage` (secondary since the audit), `flood_ve_coastal_ae`).
- **Data sources:** spec needs, if available: street ROW or centerline (front-line detection), assessor unit count + gross floor area + condo flag, sewer/water service (islands), SSURGO depth to bedrock, issued ADU permits with addresses/years (validation + "ADUs on your street").
  - **Status (audit 2026-12-15):** PARTIAL: ROW + centerlines, assessor units/land use, PWD water/sewer areas, SSURGO and the Units Constructed permit layer are loaded. Assessor gross floor area/owner-occupancy and full Energov permits are DEFERRED (data requests in docs/audit.md top-10). "ADUs on your street" (FR-A7) is not built.
- **Pipeline/engine:** acceptance tests expected in `tests/acceptance/`, reading `data/test_addresses.csv` (spec §12, AC-30).
  - **Status (audit 2026-12-15):** RESOLVED at a different path: `tests/test_engine_acceptance.py` (AC-30), plus `tests/test_engine_geometry.py` / `tests/test_engine_rules.py`.

### 2026-12-14 — Cost model workstream
Blocked or unreadable hosts:
- `www.huduser.gov`: reachable, but returns HTTP 202 with an AWS WAF challenge to curl and WebFetch. FMR tables could not be read directly.
- `porthouse.org`: Portland Housing Authority, payment standard PDF `DocumentCenter/View/1408`. Proxy refused it.
- `portlandhousing.org`: not reachable.
- `nlihc.org`, `www.zillow.com`, `www.rentometer.com`, `www.furnishedfinder.com`, `fred.stlouisfed.org`, `www.cmpco.com`: proxy refused them.
- `www.maine.gov`: returned 403.
  - **Status (audit 2026-12-15):** DEFERRED: hosts still blocked (www.maine.gov rechecked 2026-12-15: 403). Rent/voucher values stay secondary/estimate.

Notes for other workstreams:
- **Root package.** Created a minimal root `pyproject.toml` (name `lotcheck`, hatchling, src layout, deps pyyaml and pydantic, dev pytest). `src/lotcheck/` has no `__init__.py`; it works as a namespace package. The pipeline/engine owner may add one, which is harmless.
- **Engine API.** `from lotcheck.costmodel import CostInputs, run`, then `run(CostInputs(adu_sqft=..., bedrooms=..., depth_to_bedrock_in=<SSURGO in or None>, crane_ok=..., side_yard_clearance_ft=...), rules_notes=[...] or {"mid_term": [...], "all": [...]})`. It returns `{"cost": answers.cost, "earnings": answers.earnings}`.
- **Rules notes.** STR and rent-control notes should come from the rules engine through `rules_notes`. The model passes them through and does not interpret them.
- **Citation fields.** Cost citations use `rule_id` = assumption id, and `verification` is one of `primary|secondary|estimate`. These are cost-assumption levels, not the rules vocabulary. Each citation also carries `assumption_id` and `as_of`.
- **Extra output keys.** Outputs carry keys beyond CONTRACT.md: ranges, `ten_year`, `annual_noi`, `annual_debt_service`, `project_cost`, `notes`. The web app may ignore them.
- **Ledge input.** Expects SSURGO depth to bedrock in inches (`brockdepmin` is in cm, so convert by ÷ 2.54). Tiers: <40 in high, 40–72 moderate, ≥72 low, null unknown.
- **Rules research request.** Please confirm the city ADU sprinkler and sewer triggers and the impact-fee amounts. They are currently estimates in `config/cost_assumptions.yaml` (`sprinkler_system`, `impact_and_connection_fees`).
  - **Status (audit 2026-12-15):** PARTIAL: sprinkler trigger resolved (state law, >2 units; `state_adu_sprinklers`). Impact-fee category for ADUs is open (oq_12) — DEFERRED to the city question list.

## 2026-12-14 — Rules research workstream
### Blocked hosts (rules research)
- `www.maine.gov` — HTTP 403 from origin CloudFront ("Request blocked") for DEP Ch. 1000 and MOCA guidance PDFs (not a proxy denial). DEP Ch. 1000 and MOCA guidance unread.
  - **Status (audit 2026-12-15):** STILL BLOCKED (rechecked once 2026-12-15). Shoreland per-unit value entered from secondary sources; 38 M.R.S. §439-A read on legislature.maine.gov (no per-unit rule) and saved to docs/research/primary/state/.
- `www.portlandmaine.gov` — TLS verify failure: server sends leaf cert only (missing "Network Solutions RSA OV SSL CA 3" intermediate); `crt.netsolssl.com` (AIA fetch) is proxy-blocked (403). City docs were taken from `content.civicplus.com` instead.
- `crt.netsolssl.com`, `www.law.cornell.edu` — proxy 403 (policy).
### Notes for other workstreams
- **Engine:** rules file `rules/portland-maine-adu-rules.yaml` (94 rules). Per-zone mappings in `city_zone_*` rules; some values are nested mappings (e.g., `{base: 20, alternative: avg_minus_5}`, island `{standard, small_island_lot}`), so do not assume scalars. Detached ADUs use the small-accessory side/rear setbacks (`city_zone_*_accessory_small_ft`) and are EXEMPT from lot coverage (`city_adu_coverage_density_exempt`) but NOT from landscaped open space or shoreland 20% non-vegetated. Max ADU size needs principal-unit GFA (2/3 rule). Corner lot: front lot line = shorter street line.
- **Data sources:** zoning layer codes expected: RN-1..RN-6, IR-1, IR-2, I-B, B-1, B-2, B-2b, B-3..B-6, TOD-1, TOD-2 (+ industrial/open space/waterfront). IR-3 no longer exists in code; flag if present. Needed layers: Shoreland Overlay, Coastal Flood Resilience Overlay, FEMA SFHA (VE/AE), historic districts, accepted streets, public sewer/water (islands), Peaks small island lots.
- **Spec:** ADU-to-building separation = null (no zoning rule found) → planning default. RN-5/RN-6 and B/TOD zones do not permit new 1–4 family buildings.
  - **Status (audit 2026-12-15):** RESOLVED in engine (planning default 6 ft, zone gate FR-F2). Separation itself DEFERRED to the city (oq_7).

## 2026-12-14: Web app
- Blocked host: `tiles.openfreemap.org` (default basemap). The map falls back to a plain background and still draws the lot. Override with `NEXT_PUBLIC_MAP_STYLE_URL`.
  - **Status (audit 2026-12-15):** DEFERRED: basemap host blocked in the sandbox only; set `NEXT_PUBLIC_MAP_STYLE_URL` on Vercel (web/README.md).
- The web app reads `web/public/data/lots/<lot_id>.json` and `web/public/data/address-index.json` from disk per request, so engine output needs no web rebuild. The current files are FIXTURES (`"fixture": true`, addresses start with "FIXTURE"); the engine should overwrite or delete them.
  - **Status (audit 2026-12-15):** RESOLVED: engine owns `address-index.json`; fixtures have their own index and are hidden in production unless `SHOW_FIXTURES=1` (audit).
- For the engine: the validator (`web/lib/lot-report.ts`) accepts `null` for unknown numbers, a bare Polygon/MultiPolygon or a Feature for geometries, and a blank `confidence_label` (derived from `confidence`). `can_i.adu_allowed` may be `null` (shown as "Unclear"). Extra keys are allowed.
- Contract requests (not blocking): (1) building heights on `existing_buildings` (the 3D view assumes 24 ft for now); (2) an optional top-level `fixture` boolean, which the web app already reads to show a "sample data" banner.
  - **Status (audit 2026-12-15):** (1) building heights DEFERRED (not in data; 3D view assumes 24 ft). (2) `fixture` flag RESOLVED.
- Report requests are appended to `web/data/report-requests.jsonl` (gitignored). The store is an interface in `web/lib/report-requests/store.ts`, so it can be swapped for a database.
  - **Status (audit 2026-12-15):** RESOLVED; note for Vercel: the filesystem is read-only, so set `REPORT_REQUESTS_WEBHOOK_URL` (web/README.md). The audit added `builder_consent` + `builder_contact` (FR-X5).

### 2026-12-14 — Data sources workstream
Blocked / unreachable hosts (exact host → what it would unlock):
- `gis.portlandmaine.gov` — proxy 403. City on-prem ArcGIS Server (planningCadastre/Tax_Parcels etc.). Not required: AGOL mirrors at services1.arcgis.com/Z84SVYy1QoXoOXkk used instead.
- `hazards.fema.gov` — CONNECT allowed but every request gets "connection reset by peer". Authoritative FEMA NFHL REST. Workaround: city copy of SFHA + 2024 LOMR.
- `services.arcgis.com` — proxy 403. Esri Living Atlas (USA Flood Hazard Areas). Optional.
- `download.geofabrik.de` — connection reset after CONNECT. OSM Maine PBF (street width tags). Optional.
- `extensions.duckdb.org` — proxy 403. DuckDB httpfs/spatial extensions, needed to query Overture GeoParquet on S3 with DuckDB. Optional.
- Not tested (would close gaps): `assessors.portlandmaine.gov` (homestead/owner-occupancy, building area), the Energov Citizen Self Service host for permit history (host unknown), `msc.fema.gov` (NFHL county download).
  - **Status (audit 2026-12-15):** DEFERRED: founder data requests (assessor bulk export with floor area + homestead; Energov permit export incl. denials) — docs/audit.md top-10.

## CRS mismatch (for Spec / Pipeline owners)
CONTRACT.md specifies EPSG:26847 = NAD83 / Maine **East** (ftUS). Portland is in Cumberland County, which falls in the Maine **West** zone (FIPS 1802). All City of Portland and PWD layers are natively **EPSG:26856 = NAD83(HARN) / Maine West (ftUS)**. The nearest NAD83 equivalent is EPSG:26848. Using Maine East for Portland would distort distances and areas more than necessary, and it would not match the city's survey-foot figures; for example, assessor SQFT agrees with EPSG:26856 geometry area to a median ratio of 1.000003. Recommendation: change the analysis CRS to EPSG:26856, or EPSG:26848. Raw downloads are EPSG:4326 GeoJSON, so the pipeline reprojects either way.
  - **Status (audit 2026-12-15):** RESOLVED: CONTRACT.md and the pipeline use EPSG:26856.

## Other data notes for the pipeline
- The parcel key is `IAS_PARCEL_ID`, which contains an internal double space (`272  O006001`). Keep it verbatim. In the zoning layer it is `ias_parcel_id`. Address point CBL fields are mostly blank, so join addresses to parcels spatially.
- Run make_valid on the shoreland overlay (2 invalid geometries) and the SFHA layer (4 invalid) before any overlay.
- Road centerline `NAME` is empty. Use `LABEL_NAME`.
  - **Status (audit 2026-12-15):** RESOLVED in the pipeline.

## 2026-12-14 — Pipeline + engine workstream
- **CRS:** the pipeline and engine use **EPSG:26856** (NAD83(HARN) / Maine West, ftUS), per the coordinator's correction. QA fails loudly if any `lc` table has another SRID or the parcel extent falls outside Portland's EPSG:26856 box.
- **Database:** `docker compose up -d` (postgis/postgis:16-3.4 on port 5433). Docker worked in this sandbox after starting `dockerd` by hand. A no-Docker path (apt PostGIS + `LOTCHECK_DB_URL`) is in docs/pipeline.md.
- **Test addresses:** `data/test_addresses.csv` was used as delivered (all 10 match by parcel_id). T03 (37 Berkshire Rd, "corner") is **not** a corner by parcel adjacency: the ROW polygon does not separate it from St Jude St. Acceptance tests handle both cases. Data sources: check whether St Jude St is a paper street, or pick another corner lot.
  - **Status (audit 2026-12-15):** DEFERRED: T03 is still not detected as a corner (St Jude St not adjacent/parallel); pick a clear corner lot for `data/test_addresses.csv` (Data sources owner).
- **Planning defaults** live in `src/lotcheck/engine/planning_defaults.yaml` (engine-owned), not `config/`: separation 10 ft, min ADU width 12 ft, reference ADU 600 sq ft, crane reach 60 ft. Each is labelled as a planning assumption and counts as `unverified` for confidence.
- **Cost model requests:** please add assumptions for (1) island barge/ferry logistics, (2) septic system and well for unsewered islands, (3) historic design review (CoA) time/cost, (4) flood-zone construction (elevation certificate, flood vents) and (5) a crane-reach distance. The engine adds caveats for these but no dollars. The engine passes `sprinkler_required=False` for detached ADUs, based on `state_adu_sprinklers`.
  - **Status (audit 2026-12-15):** RESOLVED: `island_barge_logistics`, `island_septic_system`, `island_well`, `historic_review_premium`, `flood_construction_premium`, `crane_premium` exist (estimates).
- **Rules research:** the engine treats a conflict as unresolved when its `resolution` contains "unresolved", "confirm" or "check". A `status: resolved|unresolved` field in `conflicts` would be more robust. Most buildable areas hinge on `city_adu_separation_from_principal` (null) and `city_zone_front_setback_ft` (conflicting).
  - **Status (audit 2026-12-15):** DEFERRED: still the text heuristic (documented in the rules skill). Separation (oq_7) and front-setback averaging (oq_5) remain the top city questions.
- **Web:** exported reports add extra keys: `lot.lot_lines`, `lot.is_through`, `zone.share_of_lot`, `overlays[].pct_of_lot`, `overlays[].geometry` (EPSG:4326, for hatching), `existing_buildings[].is_principal`, `answers.can_i.existing_units/additional_units`, `answers.where.footprint_terms/removed_by_step/limiting_constraints/front_exclusion_area`, and `answers.cost.alternatives`. `answers.best_use` and `answers.permit_readiness` are `null` (v1.1, not implemented). The address index now lists only the 10 test lots; fixture lot files are left on disk.
  - **Status (audit 2026-12-15):** RESOLVED: v1.1 answers implemented; fixtures handled by the web app.
- **`--all`:** all 15,760 residential lots export and validate in about 90 s, but the output is 812 MB (about 50 KB per lot), so it was not written to `web/public/`. Slim the reports or shard them before shipping all lots.
  - **Status (audit 2026-12-15):** DEFERRED: needed before an all-lots deploy (Vercel bundle limits; see web/README.md "Deploying to Vercel").

## 2026-12-15: Site plan workstream (`src/lotcheck/siteplan/`)
- `generate_site_plan(report, out_path)` / `uv run python -m lotcheck.siteplan web/public/data/lots/*.json` writes `web/public/data/plans/<lot_id>.pdf` (Letter landscape; `--paper tabloid`). See `docs/siteplan.md`.
- **Engine / permit readiness:** after you export a lot, call `generate_site_plan` and set `answers.permit_readiness.site_plan_pdf = "/data/plans/<lot_id>.pdf"`. The plan reads `permit_readiness.status / reviews_triggered / checklist` when present.
- **Engine (request):** the plan uses `lot.lot_lines` (kind/street/setback per ring edge, in exterior-ring order) and matches them to geometry by length. Please keep that order stable. Adding each line's GeoJSON geometry (or a ring index) would remove the guesswork. When `lot_lines` is missing, the front is inferred from `frontage_ft`.
  - **Status (audit 2026-12-15):** RESOLVED: `lot_lines[]` carry `geometry` (EPSG:4326) since engine v1.1.
- **Web:** link the PDF from the permit-readiness card when `site_plan_pdf` is non-null. The banner text is fixed in `lotcheck.siteplan.BANNER`.
- Dependencies added to `pyproject.toml`: `matplotlib>=3.8` (runtime), `pypdf>=4.0` (dev group, tests only).
  - **Status (audit 2026-12-15):** RESOLVED (engine calls the site plan; web links it). Audit: the plan now draws the engine's proposed/priced ADU size and labels the size cap as an estimate.

## 2026-12-15 — Spec + discovery kit workstream (v1.1: builders first, best use, permit readiness)
Changed: `docs/spec.md` (sections marked "(v1.1)": §0 assumptions 7–10, §1.2–1.5, §2.0–2.2, new §8c best_use FR-F1–F8, §8d permit_readiness FR-G1–G8, §8e builder flow FR-H1–H6, AC-32–AC-49, §12 filled with `data/test_addresses.csv` rows, §13–§16). Discovery kit: builder-first scripts (A builders, B homeowners, C realtors), README, tracker (new GO targets: ≥3 builders written commitment to pay per pre-check/subscription AND ≥2 builders used a sample packet on a real job), new `discovery-kit/builder-landing-page.html` + `screenshots/builder-*.png`.

Requests to other workstreams (nothing edited outside my paths):
- **Engine (`src/lotcheck/engine/`):** implement `best_use` per spec §8c. All six option ids always emitted, fixed order. Zone gate (FR-F2): zones where the rules YAML says new 1–4 family is not permitted (RN-5, RN-6; B/TOD for single-family) → `convert_to_duplex`, `second_principal_building`, `max_units` `allowed=false` and never recommended. Recommendation = highest `value_added_estimate.likely` among allowed options with confidence ≥ 0.5; else `recommended_option_id: null` + "Needs info". Confidence caps per FR-F5 (0.74 for undrawn ADU/conversion options, 0.49 for second building / max units without a footprint check). `permit_readiness` per §8d: status order likely_blocked → needs_info → ready_to_design; never emit `planning_board` (add checklist item `planning_board_not_required`, cite 30-A §4364-A(5-A)); `sprinkler` only when a structure would hold >2 dwelling units (25 M.R.S. §2463-B); `sewer_connection` for any added unit on a sewered lot.
  - **Status (audit 2026-12-15):** RESOLVED with audited divergences: recommendation limited to geometry-confirmed options (attached/internal = "worth checking on the site visit"); AC-38 GFA = `needed` item (spec updated).
- **Cost model (`config/cost_assumptions.yaml`):** new named assumptions needed (null + note until sourced): `value_cap_rate`; `permit_duration_*` (survey/design, historic CoA staff/board, building permit review, inspections); `fee_historic_coa`, `fee_shoreland`, `fee_flood_permit`; impact fees per unit from Ch. 14 Tables 15-A/15-B (2018 base: SFD/2-fam parks $1,126 + transport $2,159; 3+/multi $752 + $1,023; wastewater $1,886 for 5/8" meter) with a yearly adjustment factor; cost per sq ft for attached/internal ADU and duplex conversion; `planning_ref_principal_footprint_sqft`. Also: `sprinkler_system` should only apply when >2 units in a structure (state law 2025-09-24), not "may".
  - **Status (audit 2026-12-15):** PARTIAL: `cap_rate_small_residential` (value cap rate), `interior_conversion_psf`, `attached_addition_psf`, `duplex_fire_separation` added; permit durations live in planning_defaults.yaml. `fee_historic_coa`, `fee_shoreland`, `fee_flood_permit` and the impact-fee adjustment factor are DEFERRED (need the city fee schedule, open question 14).
- **Site plan (`src/lotcheck/siteplan/`):** PDF requirements in spec FR-G7 (scale bar, north arrow, dimensions in ft from EPSG:26856, setbacks with rule ids, buildable area, option footprint with distances, overlays hatched, crane path, title block with verbatim parcel id + `generated_at` + `data_versions`, optional builder name, PRELIMINARY stamp on every page). AC-45.
  - **Status (audit 2026-12-15):** RESOLVED (AC-45 passes on all 10 PDFs; builder name not wired from the web).
- **Rules research:** needed rules (null OK): site-plan-review threshold for ADUs/≤4 units; whether two principal buildings are allowed on one RN lot and their separation; conversion (2-family) lot-area-per-unit in RN-1/RN-3 ("conversion only"); current impact-fee adjustment and city permit fee schedule.
  - **Status (audit 2026-12-15):** DEFERRED to the city question list (site plan threshold now emitted from Table 13-A for new principal buildings >1,000 sq ft; second principal building separation = oq_18 in spec).
- **Web (`web/`):** builder batch page (paste ≤50 addresses or CSV; client-side match; results table with status filter; CSV export), packet download (report PDF + site plan PDF + checklist PDF/CSV), branding stored in localStorage only (must not alter disclaimer/confidence/citations), homeowner primary CTA "Get matched with a builder" with unticked consent box. No address may leave the browser (NFR-4; AC-46). Render `best_use` comparison table with recommendation marked in words.
  - **Status (audit 2026-12-15):** PARTIAL: batch page now matches in the browser (audit fix; no address leaves the browser), CSV export, comparison table, "Get matched" CTA with an unticked consent box (audit fix). Packet download (FR-H3), branding (FR-H4) and usage counting (FR-H6) are NOT built — DEFERRED.
- **Validation:** add checks for reviews triggered vs. permit records and fees vs. `fees_estimate` (spec §13.2 v1.1 rows); publish accuracy numbers for the builder page.
  - **Status (audit 2026-12-15):** DEFERRED: no review/fee fields in the permit layer; accuracy is not yet shown on the builder page.
- **Discovery kit placeholders:** `discovery-kit/builder-landing-page.html` needs `FORM_ENDPOINT`; the sample packet in its hero is illustrative (placeholder figures, no real address).
  - **Status (audit 2026-12-15):** DEFERRED to the founder (form endpoint).

## 2026-12-15: Web app v1.1 (builders, best use, permit readiness)
- `web/lib/lot-report.ts` validates `answers.best_use` and `answers.permit_readiness` per CONTRACT.md v1.1. Both may be missing or null (the page then says "not worked out yet"). Option `id` and review `type` are free strings (unknown values still render); `permit_readiness.status` and checklist `status` must be one of the contract values or the report is shown as unreadable. Extra keys are fine.
- Site plan: the lot page links `permit_readiness.site_plan_pdf` only if that file exists under `web/public/data/` (e.g. `/data/plans/<lot_id>.pdf`); otherwise it shows "Site plan not generated yet".
- Fixtures: the three FIXTURE lots now have their own `web/public/data/fixture-address-index.json`; the engine owns `address-index.json` outright and no longer needs to keep or delete fixture rows. `HIDE_FIXTURES=1` hides them.
- Requests store (`web/lib/report-requests/`): every record now has `kind` = `report_request` | `builder_match` | `builder_signup` (builder signups carry name, company, builder_type instead of a lot). Webhook consumers of `REPORT_REQUESTS_WEBHOOK_URL` should branch on `kind`.
- New endpoint `POST /api/builders/check {addresses: string[]}` (max 25) for bulk pre-checks.
  - **Status (audit 2026-12-15):** SUPERSEDED by the audit: `/api/builders/check` and `/api/addresses?q=` were removed because they sent address text to the server (NFR-4). The browser fetches `/api/address-index` once and `/data/lots/<lot_id>.json`. `HIDE_FIXTURES` is replaced by `SHOW_FIXTURES` (fixtures hidden in production).

## 2026-12-15 — Validation workstream (docs/validation.md, validation/)
- **Permit source:** no fuller online permit data found. `services1.arcgis.com` is reachable; the live `Units_Constructed/FeatureServer/125` equals the local copy (62 records with `ADU > 0`). The Energov "Construction Projects" layers are public-works projects. `hub.arcgis.com` search is reachable but found nothing. No new blocked hosts. The Energov CSS host is still unknown, and denial records are unavailable.
- **Result:** 38 ADU permits issued 2022–2025 on 37 lots, all matched point-in-parcel. The engine said "ADU allowed" on 33/38 (87%, Wilson 95% CI 73–94%); 5 "can't tell"; 0 "no"; 0 crashes.
- **Rules YAML owner:**
  - (1) `shoreland_per_unit_lot_area_frontage` is null. It causes 3 of the 5 misses, and the city approved ADUs on all 3 shoreland lots.
  - (2) oq_7 separation: built ADUs sit 2.7, 5 and 6 ft from other buildings, so the 10 ft planning default is stricter than approvals.
  - (3) oq_4: 170 State St (B-1) got an ADU in 2025.
  - **Status (audit 2026-12-15):** (1) PARTIAL: secondary DEP value entered, conflict kept open, 1 remaining can't-tell (6 Samuel Rd). (2)/(3) DEFERRED to the city (oq_7, oq_4).
- **Engine owner:**
  - (1) Ask the shoreland question only if the ADU site is inside the shoreland part. 454 Capisic's ADU is 0% in shoreland but gets "can't tell".
  - (2) The new `shoreland_unconfirmed` subtraction removes approved ADU sites. 24 Alderbrook went from 97% inside to 57%.
  - (3) Assessor classes `BENEVOLENT & CHARITABLE` and `RETAIL SERVICES` with `living_units > 0` are read as non-residential. Use living units as a fallback.
  - (4) On flag lots, the short pole-end segments become front lines (47 Bailey Ave).
  - **Status (audit 2026-12-15):** RESOLVED in engine v1.1 ((1)–(3)); (4) not a bug.
- **Pipeline/data:** the buildings layer has 320 `proposed` footprints (new ADUs among them) that `lc.buildings` drops. 5 detached ADUs from 2024–25 have no footprint at all. 7 lots in the 2023 assessor snapshot already count the ADU as a unit.
  - **Status (audit 2026-12-15):** DEFERRED (pipeline/data refresh).
- **Regression:** run `uv run python validation/run_validation.py` (about 2 min) after rule or engine changes. `tests/test_validation_smoke.py` is marked `db`.

## 2026-12-15: Engine v1.1 (best_use, permit_readiness, cost recalibration)

### Blocked hosts
`www.pressherald.com`, `greatlakestinyhome.com` and `www.zookcabins.com` did not resolve from the sandbox. The v1.1 cost calibration uses search-engine summaries of these pages and is labelled that way in `config/cost_assumptions.yaml`.

### New report keys
All keys are in `lot_report.schema.json`.

- `answers.best_use`:
  - 6 options;
  - `recommended_option_id`, `recommend_min_confidence`;
  - per-option `fees_estimate` and `value_added_estimate`.
- `answers.permit_readiness`:
  - `reviews_triggered`, `permit_path`, `checklist`;
  - `fees_estimate`, `fees_for_option`;
  - `site_plan_pdf` (`/data/plans/<lot_id>.pdf`).
- `answers.where`:
  - `proposed_adu`: geometry, footprint, distances, `behind_house`, `in_shoreland`, `utility_run_ft`;
  - `shoreland_review_area` and `shoreland_review_sqft`;
  - `buildable_area_status`.
- `answers.can_i`: `max_principal_units`, `additional_principal_units`, `additional_adus`.
- `lot_lines[]`: `geometry` (EPSG:4326), `is_street`, `street_source`.
- `lot.corner_notes`.

### Site plans
The export calls `lotcheck.siteplan.generate_site_plan` (`--plans auto|yes|no`; `auto` means yes when `--addresses` is used). When the PDF exists, the checklist item `site_plan_preliminary` is set to `have`. When the lot has no buildable area and no allowed option, the export writes no PDF and sets that item to `blocker`.

### Validation follow-ups
These are folded into the engine:
- the separation default is 6 ft (still pending oq_7);
- shoreland "can't tell" applies only when the ADU site is in shoreland, with no wholesale subtraction;
- an unusual assessor class with units > 0 is treated as residential.

On 47 Bailey Ave, no flag-lot bug was found: the lot has 60 ft on Bailey Ave in two 30 ft segments, so the front lines are correct.

Validation result: 37/38 (97%) agreement; detached_new ≥95% inside 6/10.

### Spec divergences (docs/spec.md, re-read 2026-12-15)
- **FR-G1:** an unknown `principal_gfa` alone does not make a lot `needs_info`. Otherwise every lot would be needs_info.
- **Checklist:** extra items beyond the minimum set are kept: `owner_occupancy`, `building_separation`, `septic_design`, `nonconformity`.
- **Ledge and crane access:** for interior or attached focus options, these items are `have` with a "not applicable" note.
  - **Status (audit 2026-12-15):** RESOLVED: FR-G1 divergence adopted by the coordinator (AC-38 rewritten in spec v1.1); extra checklist items accepted.

## 2026-12-15 — Audit + integration workstream (docs/audit.md)
- Every item above now carries a **Status (audit 2026-12-15)** line: RESOLVED, PARTIAL, DEFERRED (with owner) or SUPERSEDED.
- Changes made in this pass (all documented in docs/audit.md "Fixes applied"): best-use recommendation limited to
  geometry-confirmed options + `site_visit_option_id`; AC-38 decision (GFA `needed`); shoreland per-unit rule filled
  from secondary sources (conflict open) and interpreted by the engine; site plan draws the priced ADU size; web:
  file tracing scoped for Vercel, fixtures hidden in production (`SHOW_FIXTURES`), browser-side address matching
  (NFR-4), builder consent box (FR-X5); project skill `portland-maine-adu-rules` aligned with the real YAML.
- Blocked hosts this pass: `www.maine.gov` (403), `cushing.maine.gov` (proxy 403), `regulations.justia.com` (does not
  resolve), `tiles.openfreemap.org` (proxy 403, e2e only). `legislature.maine.gov` works.
