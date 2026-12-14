# Integration notes (append-only; each workstream adds dated entries)

## Blocked hosts

## 2026-12-14 — Spec workstream (docs/spec.md)
- **Cost model:** spec assumes rent and voucher assumptions live in `config/cost_assumptions.yaml` with key prefixes `rent_`, `voucher_`, plus `ledge_high_max_in`, `ledge_moderate_max_in`, `access_min_truck_path_ft`, `access_max_crane_reach_ft`. Each assumption needs `id, value, unit, source, source_date, quality` where quality ∈ {quote_or_local_data, regional_index, national_adjusted, founder_estimate} (used for confidence, spec §4.2).
- **Engine:** spec §6.2 needs two planning defaults in `config/` (not rules YAML), labelled as planning assumptions: `planning_min_building_separation_ft` (used only if the separation rule is null) and `planning_min_adu_width_ft`. Engine should store area removed per constraint step for explanations/tests.
- **Rules research:** spec needs rules (any ids) for: corner-lot front setbacks, ADU-to-building separation, "no ADU between principal structure and front lot line", detached accessory setbacks per zone, shoreland structure setback and per-unit lot area/frontage, flood prohibitions (floodway/VE). Null is fine; engine reports "can't tell yet".
- **Data sources:** spec needs, if available: street ROW or centerline (front-line detection), assessor unit count + gross floor area + condo flag, sewer/water service (islands), SSURGO depth to bedrock, issued ADU permits with addresses/years (validation + "ADUs on your street").
- **Pipeline/engine:** acceptance tests expected in `tests/acceptance/`, reading `data/test_addresses.csv` (spec §12, AC-30).
