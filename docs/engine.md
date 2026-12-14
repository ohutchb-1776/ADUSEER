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
| `planning_defaults.yaml` | Planning assumptions (not code rules): separation 10 ft, min ADU width 12 ft, reference ADU 600 sq ft, crane reach 60 ft |
| `export/` | CLI, JSON schema, validator |

v1.1 answers (`best_use`, `permit_readiness`) are emitted as `null`. Add them as new modules (e.g.
`engine/best_use.py`, `engine/permit_readiness.py`) that take the finished `report` + `LotContext` and fill their key.
`evaluate()` already holds everything they need (the trackers, buildable result, cost runs for both build types).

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
  (rule null → planning 10 ft, capped low) → front-yard exclusion (footprint swept perpendicular to each front line;
  through lots: both fronts) → Resource Protection area → shoreland setback from the water-line proxy → minimum width
  opening (12 ft) → drop parts < `state_adu_min_size`. Flood areas are hatched (overlay geometry), not subtracted.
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

## Results for the 10 test lots (2026-12-14)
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
3. **Corner detection** relies on the ROW polygon. T03 is not detected as a corner (no ROW between the lot and
   St Jude St in the parcel fabric).
4. **Shoreland setback** uses a water-line proxy. No wetlands/streams layer, and no shore frontage per unit.
5. **No cost line items** yet for island barge/septic/well, historic design review or flood construction (caveats
   only; the cost model has no assumptions for them).
6. Front-yard exclusion for irregular lots uses a convex sweep (conservative). The city's interpretation is oq_6.
7. Not built: "ADUs on your street" (permits layer), slope/DEM, accepted-street status, front-setback averaging,
   `best_use`, `permit_readiness`.
