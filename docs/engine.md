# Rules engine and export

Owner: pipeline + engine workstream. Code: `src/lotcheck/engine/`, `src/lotcheck/export/`.
Tests: `tests/test_engine_geometry.py` (synthetic geometry, AC-06..AC-11), `tests/test_engine_rules.py` (synthetic lots
plus edited copies of the rules YAML, AC-02..AC-05, AC-15..AC-20), `tests/test_engine_acceptance.py` (the 10 lots in
`data/test_addresses.csv`, AC-30; needs the loaded DB).

## How to run
```bash
uv run python -m lotcheck.pipeline load                                  # once (see docs/pipeline.md)
uv run python -m lotcheck.export --addresses data/test_addresses.csv     # 10 test lots -> web/public/data
uv run python -m lotcheck.export --all --workers 4 --out /some/dir       # all 15,760 residential lots
uv run pytest
```
`--addresses` takes a CSV with an `address` column and an optional `parcel_id` column (matched first). It writes
`web/public/data/lots/<lot_id>.json` and rewrites `web/public/data/address-index.json`. Fixture entries (`fixture-*`)
are removed from the index, but their files are left in place. Every report is validated against
`src/lotcheck/export/lot_report.schema.json` (derived from CONTRACT.md; extra keys allowed) plus semantic checks: the
label matches the confidence, each answer has a citation or is flagged unknown, and cost is ordered low ≤ likely ≤ high.
The exit code is 1 on any invalid report or unmatched address.

`--all` takes about 90 s with 4 workers, and all 15,760 reports validate. It produces **812 MB** of JSON (about 50 KB per
lot), so it was **not** written into `web/public/`. Before shipping all lots, shard the address index and slim the
per-lot files (drop `ten_year` and the overlay geometries, or serve vector tiles).

From Python:
```python
from lotcheck.engine.engine import load_context, evaluate
from lotcheck.engine.facts import load_lot, find_lot_id
ctx = load_context()                       # rules YAML + planning defaults + cost assumptions
with connect() as c: report = evaluate(load_lot(c, find_lot_id(c, "46 Birchvale Dr")), ctx).report
```

## Structure
| Module | Role |
|---|---|
| `rules.py` | `RuleBook` (loads the YAML; resolves per-zone values incl. nested mappings such as `{base, alternative}` and `{standard, small_island_lot}`; citations; unresolved conflicts) and `Tracker` (rules used/limiting, caveats, caps → confidence) |
| `facts.py` | `LotFacts` dataclass + `load_lot()` from `lc.*` (EPSG:26856 shapely geometries) |
| `geometry.py` | §6.2 buildable area: lot-line classification, setback strips, front-yard exclusion, min-width opening, per-step area accounting, "limiting" test, access corridor width |
| `engine.py` | `evaluate()`: answers `can_i`, `where`, `cost`, `earnings`; overlays; warnings; output geometry in EPSG:4326 |
| `planning_defaults.yaml` | Planning assumptions (not code rules): separation 6 ft (10 ft in v1), min ADU width 12 ft, reference ADU 600 sq ft, crane reach 60 ft, permit durations |
| `best_use.py`, `permit_readiness.py` | v1.1 answers (see below) |
| `export/` | CLI, JSON schema, validator |

v1.1 answers (`best_use`, `permit_readiness`) are implemented in `engine/best_use.py` and `engine/permit_readiness.py` (see "v1.1" and "Audit changes" below).

## Rules → answers
**No rule value is in code.** Numbers come from `RuleBook.zone_number(rule_id, zone, variant)` or `RuleBook.value()`.
A test edits a setback in a copy of the YAML and checks that the buildable area changes.

**Confidence** (spec §4.3) = min(rule confidence of the *limiting* rules) × data-quality factor (product of
parcel/zoning/overlay/building/street dq, floor 0.3), then caps:
- An unresolved conflict touching a limiting rule caps at 0.49 (low) and adds a caveat. A conflict counts as
  unresolved when its `resolution` says "unresolved" or asks to confirm/check (the YAML has no status field).
- Historic, VE flood and island lots cap `can_i` at 0.74 (medium).
- A null limiting rule makes the answer unknown: confidence ≤ 0.25, "We can't tell yet".
- A null rule replaced by a planning default counts as `unverified` (0.25). Its citation carries a `note`.

**Limiting rules for `where`** are found by recomputing the buildable area with each constraint removed. A constraint
is limiting if the area changes by more than 1 sq ft. Citations list limiting rules first.

### can_i
1. Zone must be in `city_zone_permitted_dwelling_types`. Otherwise (contract, industrial, OS or WCZ zones, etc.) the
   answer is "can't tell yet".
2. Principal structure comes from the assessor land use: single/two/three/four/multi/condo/vacant/nonresidential.
   Condo → `adu_allowed=null` + association text (EC-5). Vacant → total units only (EC-9).
3. `city_adu_allowed_lots` + `city_adu_max_count`. `state_adu_required` applies to lots with 1–3 units.
4. `max_total_units` = `city_zone_max_units_per_lot[zone]` (islands: also `island_max_units_per_lot`) + ADUs, or the
   state floor `state_min_units_per_lot` if higher. `additional_units` = total − existing (assessor units).
5. RN-5/RN-6/B/TOD (no new 1–4 family): caveat oq_4, cap 0.49.
6. Nonconforming (area or frontage below the zone minimum; island variants by public water and Peaks small lots):
   warning + `state_adu_nonconforming_lot`. RN-1/RN-2 lots of 5,000–6,499 sq ft get the state 5,000 sq ft cap
   conflict caveat (`conf_min_lot_size_rn1_rn2`).
7. Shoreland/RP lot: `shoreland_per_unit_lot_area_frontage` is null → `adu_allowed/max_adus/max_total_units = null`,
   with that rule cited first (EC-3/AC-19), plus `state_adu_shoreland`.
8. Historic (CoA caveat), flood (permit + elevation; VE stricter; CFROZ critical use), island (sewer/water status from
   PWD layers, septic caveat EC-1).

### where (detached ADU)
- **Lot lines:** fronts come from the pipeline (ROW + centerline). On a corner lot the **shorter** street line is the
  front and the longer is the corner side (Sec. 7.2, `city_adu_no_front_placement` notes). Otherwise the front is the
  address street (else the longest frontage), and other street lines on a through lot get the rear setback. Rear =
  non-street lines within 45° of parallel to the front and in the far half of the lot. Everything else is a side line.
- **Setbacks:** front = `city_zone_front_setback_ft` base (verification `conflicting`, so a front setback that
  matters makes `where` low). Side/rear = small-accessory setbacks (`city_adu_detached_setbacks` zones), else the
  principal setbacks. Corner side = `city_zone_corner_side_setback_ft`; if null for the zone, the front setback is used
  with the caveat "corner-lot rule not verified". Front-yard averaging is not modelled.
- **Subtractions, in order:** setback strips (flat-capped buffers) → existing buildings buffered by the separation
  (rule null → planning **6 ft** since v1.1, from validation: built ADUs sit 2.7–6 ft from other buildings; still an assumption pending oq_7, capped low) → front-yard exclusion (footprint swept perpendicular to each front line;
  through lots: both fronts) → Resource Protection area → shoreland setback from the water-line proxy → minimum width
  opening (12 ft) → drop parts < `state_adu_min_size`. v1.1: the FEMA SFHA is subtracted (step `flood_hazard`). Shoreland with no mapped water line is **not** subtracted; it is returned as `shoreland_review_area` / `shoreland_review_sqft` with a "needs shoreland review" caveat. If `can_i` is unknown, `buildable_area_status` = `unconfirmed` (confidence ≤ 0.25).
- **Shown, not drawn:** `max_height_ft` = `city_adu_detached_max_height.default_ft`; `max_lot_coverage_pct` (with
  `max_lot_coverage_applies_to_adu: false` because of `city_adu_coverage_density_exempt`); `max_adu_size_sqft` =
  `city_adu_max_size` ratio × estimated largest-unit floor area (largest footprint × stories ÷ units), capped by
  `city_adu_detached_aggregate_max`.
- `max_adu_footprint_sqft` = min(largest buildable piece, max ADU size, landscaped open-space allowance). The
  open-space allowance = lot × (1 − open%) − buildings − mapped impervious. `footprint_terms` and
  `footprint_limited_by` show which term won.
- Extra keys: `removed_by_step` (sq ft per step), `limiting_constraints`, `front_exclusion_area`, `front_street`.

### cost / earnings
`lotcheck.costmodel.run()` is called twice (site-built and modular). The cheaper `likely` becomes primary, and the
other goes in `cost.alternatives`. Inputs:
- ADU size = min(`max_adu_footprint_sqft`, 600) (or 600 for reference when nothing fits).
- 1 bedroom if ≥ 450 sq ft.
- SSURGO depth to bedrock (null → unknown → wide range).
- `crane_ok` from the access check: a corridor ≥ `modular_min_side_clearance_ft` clear of buildings from the front
  line to the buildable area, **or** buildable area within 60 ft of the front line.
- `sprinkler_required=false`, from `state_adu_sprinklers` (a detached ADU is its own 1-unit structure).

Earnings `rules_notes` come from the YAML with code sections and verification labels:
- STR: definition, ADU = NOO, new-ADU cap exemption, moratorium, mainland cap or Peaks Island cap.
- Rent control: exemptions, registration, tenant protections, owner-occupied 2–4 unit note (with the mailing-address
  proxy).
- Voucher: oq_17.
- Owner swap: state no-owner-occupancy rule.

## v1.1 (2026-12-15)

**New answers**:
- `answers.best_use` (`engine/best_use.py`) compares 6 options:
  - `adu_detached`
  - `adu_attached_or_internal` (blended interior/addition cost)
  - `two_adus`
  - `convert_to_duplex`
  - `second_principal_building`
  - `max_units`

  Each option has allowed, blockers, size, cost, fees, rent, value added (long-term NOI ÷ cap rate − cost), reviews and
  confidence. The recommendation goes to the highest likely value added among options that are allowed with confidence
  ≥ 0.5. Ties go to fewer reviews, then fewer units. With no recommendation, the summary says "Needs info" and
  confidence ≤ 0.25. The summary states "N of 6 options are allowed".
- `answers.permit_readiness` (`engine/permit_readiness.py`) has:
  - `reviews_triggered`: historic_coa (admin vs board by the 500 sq ft rule), shoreland, flood, site_plan,
    sewer_connection, sprinkler. Per FR-G4, `planning_board` is never emitted.
  - A permit path with estimated durations (`planning_permit_durations`).
  - A checklist with the spec's minimum ids plus extras (owner_occupancy, building_separation, septic_design,
    nonconformity). `planning_board_not_required` carries the state rule and its effective date.
  - Fees.
  - `site_plan_pdf`: the export writes `web/public/data/plans/<lot_id>.pdf` through `lotcheck.siteplan` and marks
    `site_plan_preliminary` as have. With no buildable area and no allowed option, there is no PDF and the item is a
    blocker (FR-G7).
- Status rules:
  - `likely_blocked`: every option is disallowed, both ADU types are disallowed, or any checklist item is a blocker
    (e.g. condo).
  - `needs_info`: open data or rule gaps (can_i unknown or weak, shoreland, flood, historic, island septic/well,
    nonconforming lot, no recommendation).
  - `ready_to_design`: everything else.

  Spec divergence: FR-G1 read literally would make every lot `needs_info`, because `principal_gfa` is always unknown.
  We treat GFA as a design-time item, not a status gap.

**`where.proposed_adu`**: a grid search places the ADU footprint in the buildable area. It prefers spots behind the
house and outside shoreland, then the shortest distance to the house; the size shrinks toward a 144 sq ft floor.
`utility_run_ft` (the distance to the house) feeds the cost model's trench item.

**Fixes**:
- `can_i` raises a shoreland "can't tell" only when the ADU site intersects shoreland. Otherwise the answer is capped
  at 0.74 with a caveat.
- An unusual assessor class with living units > 0 is read as residential, with a caveat.
- Corner fallback from street centrelines (`centerline_fronts`). Edges more than 50% shared with neighbours, or not
  parallel, are rejected. This affects T03 (St Jude St note).
- Clearer wording on principal homes vs ADUs (T08).
- `lot_lines` carry geometry (4326), `is_street` and `street_source`.
- The cost model receives site premiums (island, septic, well, historic, flood).

**47 Bailey Ave** (flag-lot front check): the lot meets Bailey Ave with 60 ft, split into two 30 ft segments, so the
front is real. No front line longer than 35 ft exists to prefer. No change was made; the footprint misses come from
setbacks.

**Validation** (`validation/run_validation.py`, 38 permits): ADU-allowed agreement 37/38 = 97% (95% CI 87–100%; v1 87%).
For new detached ADUs, 6/10 footprints are ≥ 95% inside the buildable area (v1 4/10); conversions 4/8.

## Audit changes (2026-12-15, integration workstream)
- **Best use no longer recommends what the data cannot see.** Only options whose feasibility is confirmed by geometry
  + rules (`GEOMETRY_CONFIRMED`: `adu_detached`, `second_principal_building`, `max_units`) can be
  `recommended_option_id`. `adu_attached_or_internal` and `convert_to_duplex` carry the blocker "Interior layout
  unknown — verify on site visit" (inherited by `two_adus`), the attached cap is 0.5 (was 0.55), and every option has
  `feasibility_basis` (`geometry_and_rules` | `layout_unverified`). When a layout-unverified option would win on value
  it is named in `best_use.site_visit_option_id` and the summary says "Worth checking on the site visit: ...";
  `permit_readiness` adds the checklist item `interior_layout_site_visit` (needed, builder). Tests:
  `tests/test_best_use.py` (`test_attached_internal_capped_and_flagged`, `test_layout_unverified_option_never_recommended`,
  `test_site_visit_option_forced`, `test_no_confirmed_option_gives_needs_info_with_site_visit`).
- **AC-38 decision:** `principal_gfa` is a `needed` owner/builder checklist item, never a status gap;
  `where.max_adu_size_is_estimate` marks the size cap as an estimate (the site plan prints "(estimate)").
- **Shoreland per-unit rule** now has secondary DEP values (`{tidal|non_tidal: {lot_area_sqft_per_unit,
  shore_frontage_ft_per_unit}}`). `answer_can_i` checks the lot area inside the shoreland zone for existing + 1 units,
  only when the ADU site is in the shoreland part (unchanged gate). Fails tidal minimum: `false` (AC-19) if the conflict
  is resolved, else "can't tell" naming both values (AC-04) — the current state, because `conf_shoreland_per_unit` is
  open. Between tidal and non-tidal: can't tell. Passes non-tidal: allowed, capped 0.74, frontage not checked.
  Tests: `tests/test_shoreland_per_unit.py`.
- **Site plan** draws the engine's proposed (priced) ADU size instead of the largest footprint that fits.

## Results for the 10 test lots (2026-12-15, after the audit)
| ID | Address | Recommended best use (likely value added) | Worth checking on site visit | Permit status | Detached ADU likely cost |
|---|---|---|---|---|---|
| T01 | 46 Birchvale Dr | detached ADU (−$1.5k) | attached/internal (+$39k) | ready_to_design | ~$263k |
| T02 | 83 Columbia Rd | none: detached fits only tightly (0.45) | attached/internal (+$39k) | needs_info | ~$200k |
| T03 | 37 Berkshire Rd | detached ADU (−$1.5k) | attached/internal (+$39k) | ready_to_design | ~$263k |
| T04 | 29 Bowdoin St (historic) | none: detached tight (0.45) | attached/internal (+$27k) | needs_info (CoA) | ~$257k |
| T05 | 3 Helene St (shoreland) | none (shoreland conflict) | — | needs_info | ~$263k |
| T06 | 16 Ponce St (966 sq ft) | none (no detached room; attached 0.45) | — | needs_info (nonconforming) | — (no room) |
| T07 | 1563 Westbrook St | detached ADU (−$2.2k) | attached/internal (+$39k) | ready_to_design | ~$263k |
| T08 | 46 Carriage Ln (2-family) | detached ADU (−$19.7k) | attached/internal (+$9.6k, sprinkler) | ready_to_design | ~$277k |
| T09 | 16 Levia St (flood + shoreland) | detached ADU (−$1.5k) | attached/internal (+$39k) | needs_info | ~$263k |
| T10 | 13 Elizabeth St, Peaks | none | — | needs_info (septic/well) | ~$286k |

A negative value added means the unit does not pay for itself on long-term rent alone at today's estimated costs
(before owner-occupied use or builder pricing). Validation after the audit: 37/38 (97%) agreement, 0 "no",
1 "can't tell" (6 Samuel Rd, shoreland conflict); detached_new >=95% inside 6/10.

### Pre-audit v1.1 results (2026-12-15, superseded)
Attached/internal was recommended on 7 of 10 lots because its blended cost (interior conversion to addition) was
lower, although the house layout is unknown. The audit removed that.

### v1 results (2026-12-14)
| ID | Address | Zone | ADU allowed? | Buildable sq ft | Max footprint | can_i / where confidence |
|---|---|---|---|---|---|---|
| T01 | 46 Birchvale Dr | RN-1 | yes (2 ADUs, 6 total) | 3,516 | 1,582 (size cap) | medium / low |
| T02 | 83 Columbia Rd | RN-3 | yes | 0 | 0 | high / low |
| T03 | 37 Berkshire Rd (corner per CSV) | RN-3 | yes | 2,246 | 886 | high / low |
| T04 | 29 Bowdoin St (West End historic) | RN-2 | yes, CoA required | 366 | 366 | medium / low |
| T05 | 3 Helene St (shoreland) | RN-3 | can't tell (shoreland per-unit rule null) | 237 | 237 | low / low |
| T06 | 16 Ponce St (966 sq ft) | RN-4 | yes (nonconforming lot) | 0 | 0 | high / low |
| T07 | 1563 Westbrook St (19,099 sq ft) | RN-1 | yes | 7,789 | 1,350 (size cap) | high / low |
| T08 | 46 Carriage Ln (2-family) | RN-3 | yes (4 more units) | 10,592 | 667 (size cap) | high / low |
| T09 | 16 Levia St (flood AE + shoreland) | RN-1 | can't tell (shoreland) | 12,297 | 946 | low / low |
| T10 | 13 Elizabeth St, Peaks Island | IR-2 | yes (2 ADUs, 5 total), sewer/septic caveat | 0 | 0 | medium / low |

`where` is low almost everywhere because the ADU-to-building separation rule is null (planning 10 ft), and the
front setback rule is `conflicting`. That is honest, and it is the first thing to fix with the city.

## Known gaps / next steps
1. **Separation rule** (oq_7) and **front-setback averaging** (oq_5) decide most buildable areas; both are unknown.
2. **Floor area** is estimated from footprint × stories (no GFA in the data). The 2/3 size cap is often the limiting term.
3. **Corner detection** relies on the ROW polygon plus a centreline fallback (v1.1). T03 stays a non-corner: St Jude St
   is not parallel and adjacent to a lot edge, and the edge is mostly shared with neighbours.
4. **Shoreland setback** uses a water-line proxy. No wetlands/streams layer, and no shore frontage per unit.
5. Island, historic and flood cost premiums exist since v1.1, but they are estimates.
6. Front-yard exclusion for irregular lots uses a convex sweep (conservative). The city's interpretation is oq_6.
7. Not built: "ADUs on your street" (permits layer), slope/DEM, accepted-street status, front-setback averaging,
   shoreland per-unit lot area/frontage rule.
