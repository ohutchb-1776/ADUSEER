# Rules YAML: structure, real ids, validation

Checked against `rules/portland-maine-adu-rules.yaml` on 2026-12-15 (audit): 94 rules, 20 sources, 10 conflicts,
18 open questions. Re-run the inventory snippet below before relying on these lists; the YAML wins.

## Structure (as built)
```yaml
meta:            # jurisdiction, as_of, prepared_by, schema_version, units, local_code_version, state_law_version,
                 # important_dates, verification_levels, local_copies_dir, disclaimer
sources:
  - id: portland_ch14
    title: "City of Portland Land Use Code (Chapter 14), effective 8/24/2026"
    url: "https://content.civicplus.com/api/assets/..."
    local_copy: docs/research/primary/portland/portland_land_use_code_eff_2026-08-24.pdf   # or null
    publisher: City of Portland
    retrieved: 2026-12-14            # or null if not retrieved
    type: primary_code               # primary_code | statute | rule | faq | ...
rules:
  - id: city_adu_max_count
    domain: city_adu                 # state | city_adu | city_zone | shoreland | flood | historic | island | str | rent
    description: "..."
    value: 2                         # number | string | bool | mapping (per zone, or nested) | null if unknown
    unit: count
    applies_to: {zones: [...], overlays: [...], areas: [...]}
    code_section: "Portland City Code Ch. 14, Sec. 6.6.2(A)(3)"
    source_ids: [portland_ch14]
    effective_date: 2024-12-04       # or null
    supersedes: null
    verification: primary_text       # primary_text | statute_extract | primary_snippet | secondary | unverified | conflicting
    notes: "verbatim quote + page, and what is still unverified"
conflicts:
  - id: conf_shoreland_per_unit
    rule_ids: [shoreland_per_unit_lot_area_frontage]
    description: "..."
    resolution: "Unresolved; ..."    # the ENGINE treats a conflict as open when this text contains
                                     # "unresolved", "confirm" or "check " (src/lotcheck/engine/rules.py conflicts_for)
open_questions:
  - id: oq_10
    rule_ids: [shoreland_per_unit_lot_area_frontage]
    to: "Portland Permitting & Inspections; Maine DEP"
    question: "..."
```
Per-zone values are mappings keyed by the zone code exactly as in the zoning layer (RN-1..RN-6, IR-1, IR-2, B-1, ...;
IR-3 no longer exists in code). Some per-zone entries are nested, e.g. `city_zone_front_setback_ft: {RN-3: {base: 20,
alternative: avg_minus_5}}` and island `{standard: ..., small_island_lot: ...}`. The engine resolves them with
`RuleBook.zone_number(rule_id, zone, variant)`: never assume a scalar.

## Real rule ids (the engine reads these; do not rename without changing `src/lotcheck/engine/`)
- **state_**: `state_min_units_per_lot` (`{base, growth_area_or_public_water_and_sewer}`), `state_lot_size_density_caps`,
  `state_dimensional_parity`, `state_no_planning_board_adu`, `state_adu_required`, `state_adu_forms`,
  `state_adu_nonconforming_lot`, `state_adu_density_exempt`, `state_adu_attached_setbacks`, `state_adu_parking`,
  `state_adu_unpermitted_legalization`, `state_adu_no_owner_occupancy`, `state_adu_min_size`,
  `state_adu_water_wastewater`, `state_adu_shoreland`, `state_adu_flood_exemption_option`, `state_adu_rate_of_growth`,
  `state_adu_sprinklers` (`{required_if_structure_units_gt: 2}`), `state_affordable_density_bonus`,
  `state_affordable_height_bonus`, `state_parking_max_minimum_growth_area`, `state_residential_in_commercial_zones`,
  `state_implementation_date_ld2003`, `state_str_regulation_allowed`
- **city_adu_**: `city_adu_allowed_lots`, `city_adu_forms`, `city_adu_max_count`, `city_adu_max_size`
  (`{ratio_of_largest_principal_unit_gfa: 0.667}`), `city_adu_detached_aggregate_max`,
  `city_adu_coverage_density_exempt`, `city_adu_detached_max_height`, `city_adu_detached_setbacks`,
  `city_adu_no_front_placement`, `city_adu_owner_occupancy`, `city_adu_separation_from_principal` (null, oq_7),
  `city_adu_street_access`, `city_adu_permit`, `city_impact_fees_residential`
- **city_zone_** (per-zone mappings): `city_zone_max_units_per_lot`, `city_zone_permitted_dwelling_types`,
  `city_parking_minimum`, `city_zone_min_lot_area_sqft`, `city_zone_lot_area_per_unit_sqft`,
  `city_zone_min_street_frontage_ft`, `city_zone_front_setback_ft` (conflicting: averaging, oq_5),
  `city_zone_rear_setback_principal_ft`, `city_zone_rear_setback_accessory_small_ft`,
  `city_zone_side_setback_principal_ft`, `city_zone_side_setback_accessory_small_ft`, `city_zone_corner_side_setback_ft`,
  `city_zone_max_height_principal_ft`, `city_zone_max_height_accessory_ft`, `city_zone_max_lot_coverage_pct`,
  `city_zone_min_landscaped_open_space_pct`, `city_zone_max_building_length_ft`, `city_zone_max_garage_opening`,
  `city_zone_setback_encroachments`, `city_zone_accessory_use_limits`, `city_zone_cottage_court_no_adu`
- **shoreland_**: `shoreland_extent`, `shoreland_structure_setback_ft`, `shoreland_nonvegetated_max_pct`,
  `shoreland_finished_floor`, `shoreland_nonconforming_expansion`, `shoreland_no_holding_tank`,
  `shoreland_per_unit_lot_area_frontage` (`{tidal|non_tidal: {lot_area_sqft_per_unit, shore_frontage_ft_per_unit}}`,
  secondary since the 2026-12-15 audit, conflict open)
- **flood_**: `flood_permit_required`, `flood_residential_elevation`, `flood_ve_coastal_ae`, `flood_cfroz_adu_critical`
- **historic_**: `historic_approval_required`, `historic_review_level` (`new_construction_admin_max_sqft`),
  `historic_districts_list`
- **island_**: `island_zones`, `island_max_units_per_lot`, `island_small_lots`, `island_unsewered_lot_size`,
  `island_height_grade`
- **str_**: `str_definition`, `str_adu_counts_noo`, `str_noo_mainland_cap`, `str_new_adu_cap_exemption`,
  `str_single_family_rule`, `str_building_limits`, `str_peaks_island`, `str_registrant_limit`, `str_occupancy_limit`,
  `str_tenant_occupied_moratorium`, `str_registration_fees`
- **rent_**: `rent_exempt_categories`, `rent_allowable_increase`, `rent_increase_rules`, `rent_tenant_protections`,
  `rent_registration`

Planning defaults are **not** rules: they live in `src/lotcheck/engine/planning_defaults.yaml` (separation 6 ft,
min ADU width 12 ft, reference ADU 600 sq ft, crane reach 60 ft) and count as `unverified` (0.25) for confidence.

## Required keys per rule
`id, domain, description, value, unit, applies_to, code_section, source_ids, effective_date, supersedes, verification, notes`.
Engine confidence: primary_text 0.9 / statute_extract 0.8 / primary_snippet 0.65 / secondary 0.5 / conflicting 0.35 /
unverified 0.25. A null value makes the dependent answer "can't tell yet" (confidence <= 0.25).

## Validation + inventory snippet
```bash
uv run python - <<'PY'
import yaml
d = yaml.safe_load(open("rules/portland-maine-adu-rules.yaml"))
assert set(d) >= {"meta", "sources", "rules", "conflicts", "open_questions"}, set(d)
REQ = "id domain description value unit applies_to code_section source_ids effective_date supersedes verification notes".split()
LV = {"primary_text", "statute_extract", "primary_snippet", "secondary", "unverified", "conflicting"}
src = {s["id"] for s in d["sources"]}
ids, warn = set(), []
for r in d["rules"]:
    miss = [k for k in REQ if k not in r]
    assert not miss, (r.get("id"), miss)
    assert r["verification"] in LV, (r["id"], r["verification"])
    assert r["id"] not in ids, ("duplicate", r["id"]); ids.add(r["id"])
    assert set(r["source_ids"]) <= src, (r["id"], set(r["source_ids"]) - src)
    if r["verification"] == "primary_text" and not r["notes"]:
        warn.append(r["id"])   # older rules: ~20 primary_text rules have no quote yet; add one when you touch them
for c in d["conflicts"] + d["open_questions"]:
    assert set(c["rule_ids"]) <= ids, (c["id"], set(c["rule_ids"]) - ids)
print(len(ids), "rules OK;", len(warn), "primary_text rules without a quote in notes")
PY
```
