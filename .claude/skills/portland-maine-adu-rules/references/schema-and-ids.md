# Rules YAML: template, ids, validation

## Template (from CONTRACT.md)
```yaml
meta:
  jurisdiction: "City of Portland, Maine"
  code_version: "Land Use Code effective 2026-08-24"
  zoning_layer: "Base_Zoning_2026_08_18 (data/raw/portland_zoning_parcel)"
  updated: 2026-12-14
sources:
  - id: portland_ch14
    title: "City of Portland Land Use Code, effective 8/24/2026"
    url: null            # official URL if known
    local_path: docs/research/primary/portland/portland_land_use_code_eff_2026-08-24.pdf
    accessed: 2026-12-14
    type: municipal_code
rules:
  - id: city_adu_max_count
    domain: city_adu
    description: Max ADUs per qualifying property
    value: 2
    unit: count
    applies_to: {zones: [RN-1, RN-2, RN-3, RN-4, RN-5, RN-6], areas: [mainland]}
    code_section: "Portland Land Use Code Sec. 6.6.2.A.3"
    source_ids: [portland_ch14]
    effective_date: null      # code consolidation effective 2026-08-24; the provision's own adoption date per Record of Amendments
    supersedes: null
    verification: primary_text
    notes: '"Up to two ADUs shall be permitted per qualifying property." p. 6-28'
conflicts: []
open_questions: []
```

## Id conventions
Domain prefixes: `state_`, `city_adu_`, `city_zone_`, `shoreland_`, `historic_`, `island_`, `flood_`, `str_`, `rent_`.
Per-zone dimensional standards: `city_zone_<field>` with `value: {RN-1: ..., RN-2: ...}`.
Ids the engine and spec expect (null is allowed; the engine then reports "can't tell yet"):
- `city_zone_front_setback`, `city_zone_side_setback`, `city_zone_rear_setback`, `city_zone_accessory_side_setback`, `city_zone_accessory_rear_setback`, `city_zone_max_lot_coverage`, `city_zone_max_height`, `city_zone_min_lot_area`, `city_zone_min_frontage`
- `city_zone_corner_front_setback` (corner lots, spec §6.2 step 2)
- `city_adu_building_separation` (spec §6.2 step 4)
- `city_adu_no_front_of_principal` (spec §6.2 step 5)
- `city_adu_max_count`, `city_adu_max_size_fraction`, `city_adu_detached_aggregate_cap`, `city_adu_detached_max_height`, `city_adu_coverage_exempt`
- `state_adu_min_size`, `state_unit_floor_per_lot`, `state_adu_required_structure_types`, `state_nonconforming_lot_adu`, `state_adu_no_owner_occupancy`, `state_adu_no_added_parking`
- `shoreland_structure_setback`, `shoreland_lot_area_per_unit`, `shoreland_frontage_per_unit`, `resource_protection_*`, `flood_floodway_prohibited`, `flood_ve_prohibited`, `island_max_units`, `historic_coa_required`, `str_*`, `rent_*`

Check the spec (§5 FR-A2, §6.2, §9) and `src/lotcheck/engine/` (when it exists) for the exact ids consumed before renaming anything.

## Required keys per rule
`id, domain, description, value, unit, applies_to, code_section, source_ids, effective_date, supersedes, verification, notes`.
`verification ∈ {primary_text, statute_extract, primary_snippet, secondary, unverified, conflicting}`.
Engine confidence: 0.9 / 0.8 / 0.65 / 0.5 / 0.35 (conflicting) / 0.25 (unverified). A null value counts as 0.

## Quick validation snippet
```bash
uv run python - <<'EOF'
import yaml
d = yaml.safe_load(open("rules/portland-maine-adu-rules.yaml"))
assert set(d) >= {"meta", "sources", "rules", "conflicts", "open_questions"}, set(d)
REQ = "id domain description value unit applies_to code_section source_ids effective_date supersedes verification notes".split()
LV = {"primary_text", "statute_extract", "primary_snippet", "secondary", "unverified", "conflicting"}
src = {s["id"] for s in d["sources"]}
ids = set()
for r in d["rules"]:
    miss = [k for k in REQ if k not in r]
    assert not miss, (r.get("id"), miss)
    assert r["verification"] in LV, (r["id"], r["verification"])
    assert r["id"] not in ids, ("duplicate", r["id"]); ids.add(r["id"])
    assert set(r["source_ids"]) <= src, (r["id"], set(r["source_ids"]) - src)
    if r["verification"] == "primary_text":
        assert r["notes"], (r["id"], "primary_text needs a verbatim quote in notes")
print(len(ids), "rules OK")
EOF
```
