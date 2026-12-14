# Rules YAML schema (template)

Taken from the Lot Check Portland `CONTRACT.md`. It is reusable for any municipality: change the domain prefixes and zone codes to fit.

Top-level keys: `meta`, `sources`, `rules`, `conflicts`, `open_questions`.

```yaml
meta:
  jurisdiction: "City of Portland, Maine (Cumberland County, ME)"   # name the state, to avoid same-name cities
  code_version: "Land Use Code effective 2026-08-24"
  zoning_layer: "Base_Zoning_2026_08_18 FeatureServer, downloaded 2026-12-14"
  updated: 2026-12-14
  analyst_notes: ""

sources:
  - id: portland_ch14
    title: "City of Portland Land Use Code (Chapter 14), effective 8/24/2026"
    url: "https://..."                      # the official URL
    local_path: "docs/research/primary/portland/portland_land_use_code_eff_2026-08-24.pdf"
    accessed: 2026-12-14
    type: municipal_code                     # municipal_code | statute | chaptered_law | guidance | handout | dataset | secondary
  - id: me_30a_4364b
    title: "30-A M.R.S. §4364-B (Revisor, generated 10.05.2026)"
    url: "https://legislature.maine.gov/statutes/30-A/title30-Asec4364-B.html"
    type: statute

rules:
  - id: city_adu_max_count            # domain prefix: state_, city_adu_, city_zone_, shoreland_, historic_, island_, flood_, str_, rent_
    domain: city_adu
    description: Max ADUs per lot
    value: 2                           # number | string | mapping with units; null if unknown
    unit: count
    applies_to: {zones: [RN-1, RN-2], areas: [mainland]}   # zone codes exactly as they appear in the zoning layer
    code_section: "Portland City Code Ch. 14, Sec. 6.6.2.A"
    source_ids: [portland_ch14]
    effective_date: 2024-12-04         # ISO or null
    supersedes: null
    verification: primary_text         # primary_text | statute_extract | primary_snippet | secondary | unverified | conflicting
    notes: ""                          # verbatim quote + page; caveats

  # Per-zone dimensional standards: id city_zone_<field>, value is a mapping
  - id: city_zone_min_lot_area
    domain: city_zone
    description: Minimum lot area (principal use)
    value: {RN-1: null, RN-2: null}    # null where not yet read; never guess
    unit: sqft
    applies_to: {zones: [RN-1, RN-2]}
    code_section: "Ch. 14, Art. 6, Table 6-?"
    source_ids: [portland_ch14]
    effective_date: null
    supersedes: null
    verification: unverified
    notes: "Table not yet read; see open question Q3"

conflicts:
  - id: conflict_adu_height
    rule_ids: [city_adu_detached_max_height]
    values:
      - {value: 18, unit: ft, source_id: pi_dimensional_table, verification: primary_snippet}
      - {value: "no taller than principal", source_id: canbury, verification: secondary}
    resolution: null                   # or the text that resolves it + source
    notes: ""

open_questions:
  - id: Q1
    rule_ids: [city_zone_corner_front_setback]
    question: "For a corner lot in RN-3, does the front setback apply to both street lot lines for a detached ADU?"
    code_text: "verbatim ambiguous passage"
    ask: "City of Portland Permitting & Inspections (zoning@...)"
    status: open                       # open | asked YYYY-MM-DD | answered (+ answer, source)
```

## Engine confidence mapping (CONTRACT)
primary_text 0.9 · statute_extract 0.8 · primary_snippet 0.65 · secondary 0.5 · conflicting 0.35 · unverified 0.25. A `null` value has confidence 0 and makes the dependent output "unknown".
Labels: ≥ 0.75 high, ≥ 0.5 medium, otherwise low.

## Conventions
- Use one rule per standard. Don't bury two numbers in one string.
- Units: sq ft, ft, count, pct (0–100) or fraction. Pick one and state it in `unit`.
- A fraction-of-GFA cap goes in a mapping: `{fraction: 0.667, of: "gross floor area of the largest principal unit"}`.
- For state floors, use the `state_` prefix and add a note on how they interact with the city rule.
- When a newer source replaces an older rule, keep the old id in `supersedes` so the history survives.
