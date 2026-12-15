# Cost and income model (detached ADU, Portland, Maine)

Code: `src/lotcheck/costmodel/` · Assumptions: `config/cost_assumptions.yaml` · Tests: `tests/test_costmodel.py`

This is a proof-of-concept. **Most inputs are analyst estimates** (65 of 79 entries). None of the
14 sourced values could be read on a primary page in this sandbox. They come from secondary sources or
search-engine summaries, so every one is marked `secondary` and needs checking. Treat the output as a
budgeting range for a first conversation with a builder, not a quote.

## How to run

```bash
uv run python -m lotcheck.costmodel --sqft 600 --bedrooms 1 --depth-to-bedrock-in 30
uv run python -m lotcheck.costmodel --sqft 750 --bedrooms 2 --build-type modular --crane-ok no --financing heloc
uv run pytest tests/test_costmodel.py
```

From Python: `run(CostInputs(...), rules_notes=[...])` returns `{"cost": answers.cost, "earnings": answers.earnings}`.

Inputs: `adu_sqft`, `bedrooms` (0 = studio, 1, 2), `build_type` (`site_built`|`modular`),
`foundation` (`frost_wall`|`slab`), `depth_to_bedrock_in` (SSURGO, or null), `crane_ok` (bool or null),
`side_yard_clearance_ft`, `stories`, `sprinkler_required` (bool or null), `financing`
(`cash`|`heloc`|`renovation_loan`), `main_house_bedrooms`, `main_house_rent`.

## Cost method

Each line item is computed three times, with every assumption at its low, likely and high value. The
total is the sum of the rounded items.

1. **Building**: per-sq-ft cost (site-built or modular) × sq ft, plus a fixed per-unit cost for the
   kitchen, bath and mechanicals. The fixed cost is why small units cost more per sq ft. Modular adds
   delivery and a crane set.
2. **Foundation**: frost wall (Maine frost depth about 4–5 ft) or a frost-protected shallow slab
   (IRC R403.3), × footprint (sq ft / stories).
3. **Ledge**: SSURGO depth to bedrock sets the risk tier.
   `< 40 in` = high, `40–72 in` = moderate, `>= 72 in` = low, `null` = unknown.
   Each tier has its own cost range for hammering, blasting or redesign. On moderate or high ledge a
   slab gets × 0.5 because it digs shallower. Unknown ledge gets a wide range and a confidence penalty.
4. **Site and utilities**: site prep, sewer lateral, water service, electric service upgrade, heat pump.
5. **Fees**: the building permit fee is a rate per $1,000 of hard cost plus fixed per-unit and CO fees
   (2014 Portland formula). Impact and connection fees are an estimate. The city says an ADU *may*
   trigger a sprinkler. If `sprinkler_required` is unknown, the sprinkler is added to the high case
   only. If true, it is added in full.
6. **Soft costs**: design (× 0.5 for modular stock plans), engineering, survey.
7. **Crane access** (modular only): `crane_ok` comes from the input or, if missing, from side-yard
   clearance (>= 12 ft). There are three cases:
   - Crane OK: no penalty.
   - Crane access unknown: the crane premium is added to the high case only.
   - Crane blocked: the model prices both a larger crane lifting over the house and a fallback to
     site-built, then keeps the cheaper likely total. `build_type` in the output shows which option
     it kept, and `access.note` explains why.
8. **Contingency**: 8/12/18% of everything above (v1.1; was 10/15/20%).

## v1.1 (2026-12-15): recalibration, project types, site premiums

**Why**: v1 priced a 600 sq ft 1BR detached ADU at about $391k likely. That is above the Maine builder range of
about $150k–$400k *total*. The $250–390/sq ft building rate was an all-in figure, and it was stacked on top of separate
foundation, utility, fee, design and contingency items, so those costs were counted twice. v1.1 lowers the building rates
(site-built 175/215/275, modular 150/185/235), the fixed per-unit cost (15k/22k/32k) and the contingency, and trims the
ledge, utility and soft-cost items. The targets come from search-engine summaries of a Gorham remodeler (about $400/sq ft
all-in for new construction, about $200/sq ft for conversions), a prefab vendor (650 sq ft 1BR at $234k–$270k all-in)
and the GPCOG Maine ADU Guide (median detached about $350k, mostly larger units). These are still estimates. A
regression test (`test_regression_typical_600sqft_detached_1br_in_maine_builder_range`) holds the likely total between $180k and $330k.

**Project types** (`project_type`):
- `detached_adu`
- `interior_conversion`: 120/170/240 per sq ft; no foundation, ledge or site prep; utility tie-ins instead of new
  laterals.
- `attached_addition`: 190/235/300 per sq ft.
- `duplex_conversion`: an interior conversion plus fire separation of 6k/12k/25k.
- `new_principal`: `units` 1–4, with a shared-cost factor of 0.85–0.95 per extra unit.

**Site premiums**, all estimates:
- island barge/logistics 10k/20k/40k;
- island septic 15k/25k/40k, which replaces the sewer lateral;
- island well 8k/12k/20k, which replaces the water service;
- historic review/design premium 3k/8k/20k;
- flood-zone construction 15k/30k/60k.

**Utility run**: `utility_run_ft` from the engine's ADU placement. Trenching costs 40/60/100 per ft beyond the first 30 ft.

**Cap rate**: `cap_rate_small_residential` is 5/6/7% (secondary). The engine uses it for `best_use` value added:
long-term NOI ÷ cap rate − cost.

Impact and connection fees (0/3,300/7,500) now cite Ch. 14 Sec. 15.4. Whether an ADU pays them is still open.

**Confidence**: each line item gets the average verification score of its assumptions (primary 0.9,
secondary 0.5, estimate 0.25, mirroring CONTRACT.md). Items are weighted by their likely dollar
amount. The model subtracts 0.05 for each unknown site input (ledge, modular crane access). Today this
is about 0.25, labelled **low**, which is honest.

## Income method

There are four scenarios, each run as pessimistic / likely / optimistic. The pessimistic case pairs
low income with high vacancy, high costs and the high total build cost.

| Scenario | Gross monthly income |
|---|---|
| `long_term` | Market rent by bedroom count (listing-site averages, 2026) |
| `mid_term` | Market rent × furnished multiplier (1.25 / 1.45 / 1.7). Owner pays utilities and furnishing; higher vacancy |
| `voucher` | HUD FY2027 FMR × payment-standard factor (90–110%, 24 CFR 982.503) − utility allowance, capped at high market rent. **Proxy: the PHA payment standard could not be retrieved** |
| `owner_swap` | Main-house rent by bedroom count (or `main_house_rent` override). Owner lives in the ADU |

- Effective income = gross × (1 − vacancy).
- NOI = 12 × effective × (1 − management %) − property tax − insurance − maintenance (− utilities
  for mid-term).
- Property tax increase = build cost × assessed-value ratio × mill rate (projected FY2027 $12.57 per
  $1,000).
- **Annual net cash flow** = NOI − annual debt service. Cash has no debt service. A HELOC is
  modelled as 100% financed, fully amortising over 20 years. A renovation loan is 90% financed over
  30 years.
- **Payback (years)** = project cost / NOI. It is unlevered, so financing does not change it. It is
  null when NOI ≤ 0. Mid-term adds furnishing to the project cost.
- **10-year view**: year 0 = −(cash invested). Years 1–10 grow rent at 3%/yr and expenses at 3%/yr.
  Debt service stays fixed. Cumulative totals are included.
- `rules_notes`: the engine passes either a list (applied to every scenario) or a dict
  `{scenario_id | "all": [notes]}`. The model passes these through unchanged. The model's own notes
  go in a separate `notes` field.

Extra keys beyond CONTRACT.md:
- Cost: `requested_build_type`, `foundation`
- Each scenario: `notes`, `annual_net_cash_flow_range`, `monthly_income_range`, `annual_noi`,
  `annual_debt_service`, `project_cost`, `financing`, `ten_year`
- Each citation: `assumption_id`, `as_of`

In each citation, `rule_id` is the assumption id and `verification` is primary / secondary / estimate.

## Example (600 sq ft, 1BR, site-built, frost wall, bedrock at 30 in, cash)

- **Cost**: likely about **$277k** (range $190k–$469k). v1 gave $391k ($263k–$620k). Ledge risk is high.
  Confidence is low.
- **Low ledge, crane OK**: site-built about $257k and modular about $256k. A 650 sq ft modular unit is about $269k.
- **Other project types**: a 500 sq ft interior conversion is about $156k; a 500 sq ft attached addition is about $229k.
- Income figures are unchanged from v1. Payback is shorter in proportion to the lower cost.

## Blocked or unreadable sources (need checking)

| Source | Problem |
|---|---|
| www.huduser.gov | Reachable, but answers automated clients with an AWS WAF challenge. FMR values came from third-party summaries |
| porthouse.org, portlandhousing.org | Blocked. The Portland Housing Authority payment standards (effective 2026-01-01) were not read |
| portlandmaine.gov, content.civicplus.com | Blocked, so the current permit, impact-fee and sprinkler rules were not read |
| nlihc.org, zillow.com, rentometer.com, furnishedfinder.com, fred.stlouisfed.org | Blocked |
| www.pressherald.com, greatlakestinyhome.com, www.zookcabins.com | Not resolvable from the sandbox (2026-12-15); v1.1 calibration figures come from search-engine summaries |

Priority checks:
1. Get the PHA payment standard schedule.
2. Get the current Portland permit fee schedule, and impact-fee and sprinkler triggers.
3. Confirm the FY2027 FMRs on HUD (the 1BR reportedly rose 12% over FY2026).
4. Confirm the committed FY2027 mill rate.
5. Get 2–3 local builder quotes to replace the per-sq-ft estimates.

## All assumptions

Generated from `config/cost_assumptions.yaml` (the YAML is the source of truth; notes there explain each estimate).

| id | value (low / likely / high) | unit | verification | as of | source |
|---|---|---|---|---|---|
| `cost_psf_site_built` | 175 / 215 / 275 | usd_per_sqft | estimate | 2026-12-15 | Recalibrated 2026-12-15 to Maine builder/guide totals ($150k-$400k per ADU; Gorham remodeler ~$400/sq ft all-in new, ~$200/sq ft conversion; GPCOG Maine ADU Guide median detached ~$350k) via search summaries |
| `cost_psf_modular` | 150 / 185 / 235 | usd_per_sqft | estimate | 2026-12-15 | [Derived from vendor-reported Maine prefab ADU totals (650 sq ft 1BR $234k-$270k incl. site work, foundation, utilities)](https://www.zookcabins.com/regulations/adu-regulations-in-maine) |
| `unit_fixed_cost` | 15000 / 22000 / 32000 | usd | estimate | 2026-12-15 | Analyst estimate: size-independent cost of a kitchen, bathroom and mechanical package |
| `modular_delivery_and_set` | 15000 / 22000 / 35000 | usd | estimate | 2026-12-14 | Analyst estimate: transport from a New England factory plus a standard crane set |
| `frost_depth_ft` | 4 / 4.5 / 5 | ft | estimate | 2026-12-14 | [Common Maine practice: footings 4-5 ft below grade (IRC R403.1.4.1, local frost depth set by the jurisdiction)](https://codes.iccsafe.org/content/IRC2021P1/chapter-4-foundations) |
| `foundation_frost_wall_psf` | 30 / 38 / 50 | usd_per_sqft_footprint | estimate | 2026-12-15 | Analyst estimate: full frost wall (4-5 ft) with footings, excavation and backfill, per sq ft of footprint |
| `foundation_slab_psf` | 18 / 25 / 35 | usd_per_sqft_footprint | estimate | 2026-12-14 | [Analyst estimate: frost-protected shallow foundation (FPSF, IRC R403.3) slab with wing insulation](https://codes.iccsafe.org/content/IRC2021P1/chapter-4-foundations) |
| `ledge_high_max_depth_in` | 40 | in | estimate | 2026-12-14 | [Analyst threshold applied to SSURGO depth-to-bedrock (USDA NRCS Soil Data Access)](https://sdmdataaccess.nrcs.usda.gov/) |
| `ledge_moderate_max_depth_in` | 72 | in | estimate | 2026-12-14 | [Analyst threshold applied to SSURGO depth-to-bedrock (USDA NRCS Soil Data Access)](https://sdmdataaccess.nrcs.usda.gov/) |
| `ledge_cost_low` | 0 / 0 / 2000 | usd | estimate | 2026-12-14 | Analyst estimate |
| `ledge_cost_moderate` | 2000 / 6000 / 15000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `ledge_cost_high` | 8000 / 18000 / 45000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `ledge_cost_unknown` | 0 / 6000 / 30000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `ledge_slab_factor` | 0.5 | fraction | estimate | 2026-12-14 | Analyst estimate |
| `site_prep` | 5000 / 10000 / 20000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `sewer_lateral` | 5000 / 8000 / 15000 | usd | estimate | 2026-12-15 | [City of Portland P&I ADU handout (an ADU may require a new sewer line); dollar range is an estimate](https://content.civicplus.com/api/assets/fcb2e759-20c5-4180-8874-466da55bfebf) |
| `water_service` | 3000 / 5000 / 10000 | usd | estimate | 2026-12-15 | Analyst estimate (Portland Water District connection fees not confirmed) |
| `electric_service_upgrade` | 2000 / 4000 / 10000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `heat_pump` | 5000 / 7500 / 12000 | usd | estimate | 2026-12-15 | Analyst estimate (before any Efficiency Maine rebate) |
| `permit_fee_per_1000` | 10 / 15 / 20 | usd_per_1000_of_construction_value | secondary | 2014-06-05 | [Portland, ME permit fee calculation 2014 ($10 per $1,000 of work + $30 first $1,000 + $150/unit + $75 CO/unit)](https://parcelsfolder.portlandmaine.gov/Files/053/053%20%20D007/Building%20Permits/Building%20Permits%202014/2014-01299%20Alterations%20-%20Commercial/2.%20Documents/Permit%20Fee%20Calculation%2006.05.14.pdf) |
| `permit_fixed_fees` | 255 / 400 / 800 | usd | secondary | 2014-06-05 | [Portland, ME permit fee calculation 2014 (per-unit $150 + CO $75 + $30 base)](https://parcelsfolder.portlandmaine.gov/Files/053/053%20%20D007/Building%20Permits/Building%20Permits%202014/2014-01299%20Alterations%20-%20Commercial/2.%20Documents/Permit%20Fee%20Calculation%2006.05.14.pdf) |
| `impact_and_connection_fees` | 0 / 3300 / 7500 | usd | estimate | 2026-12-15 | [Portland Land Use Code Ch. 14 Sec. 15.4, Tables 15-A/15-B (2018 base: parks $1,126 + transportation $2,159 per 1-2 family unit; wastewater $1,886 for a 5/8 in meter), ENR-adjusted yearly; whether an ADU pays them is unconfirmed](https://content.civicplus.com/api/assets/a5dcd1dc-4117-40b3-b3da-74a56919e14b) |
| `sprinkler_system` | 8000 / 12000 / 18000 | usd | estimate | 2026-12-14 | [City of Portland P&I ADU handout (an ADU may require a sprinkler system); cost is an estimate](https://content.civicplus.com/api/assets/fcb2e759-20c5-4180-8874-466da55bfebf) |
| `design_fee` | 5000 / 9000 / 16000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `modular_design_factor` | 0.5 | fraction | estimate | 2026-12-14 | Analyst estimate |
| `engineering_fee` | 1500 / 2500 / 5000 | usd | estimate | 2026-12-15 | Analyst estimate |
| `survey_fee` | 1500 / 2500 / 4000 | usd | estimate | 2026-12-14 | Analyst estimate |
| `modular_min_side_clearance_ft` | 12 | ft | estimate | 2026-12-14 | Analyst estimate |
| `crane_premium` | 8000 / 15000 / 30000 | usd | estimate | 2026-12-14 | Analyst estimate |
| `contingency_pct` | 0.08 / 0.12 / 0.18 | fraction_of_subtotal | estimate | 2026-12-15 | Analyst estimate (common practice for small residential projects) |
| `fmr_fy2027_studio` | 1639 | usd_per_month | secondary | 2026-10-01 | [HUD FY2027 Fair Market Rents, Portland, ME HUD Metro FMR Area (via fedratecalc.com summary)](https://www.huduser.gov/portal/datasets/fmr.html) |
| `fmr_fy2027_1br` | 1864 | usd_per_month | secondary | 2026-10-01 | [HUD FY2027 Fair Market Rents, Portland, ME HUD Metro FMR Area (via fedratecalc.com summary)](https://www.huduser.gov/portal/datasets/fmr.html) |
| `fmr_fy2027_2br` | 2353 | usd_per_month | secondary | 2026-10-01 | [HUD FY2027 Fair Market Rents, Portland, ME HUD Metro FMR Area (via fedratecalc.com summary)](https://www.huduser.gov/portal/datasets/fmr.html) |
| `fmr_fy2026_1br` | 1658 | usd_per_month | secondary | 2025-10-01 | [HUD FY2026 Fair Market Rents, Portland, ME HUD Metro FMR Area (via HUD-derived dashboards)](https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY2026_FMR_Schedule.pdf) |
| `fmr_fy2026_2br` | 2130 | usd_per_month | secondary | 2025-10-01 | [HUD FY2026 Fair Market Rents, Portland, ME HUD Metro FMR Area (via HUD-derived dashboards)](https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY2026_FMR_Schedule.pdf) |
| `payment_standard_pct_of_fmr` | 0.9 / 1 / 1.1 | fraction_of_fmr | secondary | 2026-12-14 | [24 CFR 982.503 (payment standard basic range 90-110% of FMR)](https://www.ecfr.gov/current/title-24/subtitle-B/chapter-IX/part-982/subpart-K/section-982.503) |
| `voucher_utility_allowance` | 100 / 150 / 200 | usd_per_month | estimate | 2026-12-14 | Analyst estimate (PHA utility allowance schedule not reachable) |
| `market_rent_studio` | 1587 / 1650 / 1989 | usd_per_month | secondary | 2026-06-30 | [Apartments.com Portland, ME rent trends (Mar/Jun 2026: $1,587/$1,619); Rentometer ($1,989); via search summaries](https://www.apartments.com/rent-market-trends/portland-me/) |
| `market_rent_1br` | 1853 / 1900 / 2013 | usd_per_month | secondary | 2026-06-30 | [Apartments.com ($1,853-$1,867), RentCafe ($1,907), Trulia ($2,013), Portland, ME 2026; via search summaries](https://www.apartments.com/rent-market-trends/portland-me/) |
| `market_rent_2br` | 2099 / 2300 / 2658 | usd_per_month | secondary | 2026-06-30 | [Apartments.com ($2,099-$2,202), Trulia ($2,500), Rentometer ($2,658), Portland, ME 2026; via search summaries](https://www.apartments.com/rent-market-trends/portland-me/) |
| `main_house_rent_3br` | 2302 / 2900 / 3058 | usd_per_month | secondary | 2026-06-30 | [Apartments.com 3BR ($2,302, Jun 2026), Rentometer 3BR ($3,058, Mar 2026); via search summaries](https://www.apartments.com/rent-market-trends/portland-me/) |
| `main_house_rent_4br` | 3000 / 3500 / 3952 | usd_per_month | estimate | 2026-03-31 | [Rentometer Portland, ME 4+BR ($3,952, Mar 2026); via search summary](https://www.rentometer.com/average-rent-in/me/portland-me) |
| `mid_term_rent_multiplier` | 1.25 / 1.45 / 1.7 | multiple_of_long_term_rent | estimate | 2026-12-14 | Analyst estimate; one furnished 1BR downtown listed at $3,200/mo all-in (Apartments.com, 241 Cumberland Ave) |
| `mid_term_vacancy` | 0.1 / 0.18 / 0.25 | fraction | estimate | 2026-12-14 | Analyst estimate |
| `mid_term_furnishing` | 8000 / 12000 / 18000 | usd | estimate | 2026-12-14 | Analyst estimate |
| `mid_term_utilities` | 150 / 225 / 325 | usd_per_month | estimate | 2026-12-14 | Analyst estimate |
| `mid_term_mgmt_pct` | 0 / 0.05 / 0.15 | fraction_of_collected_rent | estimate | 2026-12-14 | Analyst estimate |
| `ltr_vacancy` | 0.03 / 0.05 / 0.08 | fraction | estimate | 2026-12-14 | Analyst estimate (tight Portland rental market) |
| `ltr_mgmt_pct` | 0 / 0 / 0.1 | fraction_of_collected_rent | estimate | 2026-12-14 | Analyst estimate |
| `mill_rate` | 12.57 | usd_per_1000_assessed | secondary | 2026-06-01 | [Press Herald / Spectrum News, Portland FY2027 budget (projected $12.57 per $1,000, up from $11.98 FY2026)](https://www.pressherald.com/2026/06/01/portland-city-council-approves-next-years-364m-budget/) |
| `assessed_value_ratio` | 0.6 / 0.8 / 1 | fraction_of_construction_cost | estimate | 2026-12-14 | Analyst estimate |
| `insurance_increase` | 400 / 700 / 1200 | usd_per_year | estimate | 2026-12-14 | Analyst estimate |
| `maintenance_pct` | 0.005 / 0.01 / 0.015 | fraction_of_construction_cost_per_year | estimate | 2026-12-14 | Analyst estimate |
| `heloc_rate` | 0.07 / 0.08 / 0.095 | annual_rate | estimate | 2026-12-14 | Analyst estimate (rates not checked live) |
| `heloc_term_years` | 20 | years | estimate | 2026-12-14 | Analyst estimate |
| `heloc_financed_fraction` | 1 | fraction_of_project_cost | estimate | 2026-12-14 | Analyst estimate |
| `renovation_loan_rate` | 0.065 / 0.075 / 0.085 | annual_rate | estimate | 2026-12-14 | Analyst estimate (rates not checked live) |
| `renovation_loan_term_years` | 30 | years | estimate | 2026-12-14 | Analyst estimate |
| `renovation_loan_financed_fraction` | 0.9 | fraction_of_project_cost | estimate | 2026-12-14 | Analyst estimate |
| `rent_growth` | 0.02 / 0.03 / 0.04 | annual_rate | estimate | 2026-12-14 | Analyst estimate |
| `expense_growth` | 0.03 | annual_rate | estimate | 2026-12-14 | Analyst estimate |
| `analysis_horizon_years` | 10 | years | estimate | 2026-12-14 | Project brief (simple 10-year view) |
| `conf_score_primary` | 0.9 | score | estimate | 2026-12-14 | Mirrors CONTRACT.md rules mapping (primary_text 0.9) |
| `conf_score_secondary` | 0.5 | score | estimate | 2026-12-14 | Mirrors CONTRACT.md rules mapping (secondary 0.5) |
| `conf_score_estimate` | 0.25 | score | estimate | 2026-12-14 | Mirrors CONTRACT.md rules mapping (unverified 0.25) |
| `conf_penalty_unknown_site` | 0.05 | score | estimate | 2026-12-14 | Analyst choice |
| `interior_conversion_psf` | 120 / 170 / 240 | usd_per_sqft | estimate | 2026-12-15 | Gorham remodeler via Press Herald ADU coverage (~$200/sq ft to convert existing space) and GPCOG Maine ADU Guide (garage conversion ~$60k-$150k), via search summaries |
| `attached_addition_psf` | 190 / 235 / 300 | usd_per_sqft | estimate | 2026-12-15 | Analyst estimate: attached addition, ~10% above new detached per sq ft for tie-in to the existing house |
| `conversion_utility_tieins` | 2000 / 4000 / 8000 | usd | estimate | 2026-12-15 | Analyst estimate: branch the house's existing sewer, water and electric service for an interior/attached unit |
| `duplex_fire_separation` | 6000 / 12000 / 25000 | usd | estimate | 2026-12-15 | [IRC R302.3 two-family dwelling separation (1-hour fire-resistance-rated wall/floor assemblies); cost is an analyst estimate](https://codes.iccsafe.org/content/IRC2021P1/chapter-3-building-planning) |
| `multiunit_shared_cost_factor` | 0.85 / 0.9 / 0.95 | fraction_of_per_unit_cost | estimate | 2026-12-15 | Analyst estimate: economy of scale when several units share one foundation, roof and site work |
| `island_barge_logistics` | 10000 / 20000 / 40000 | usd | estimate | 2026-12-15 | Analyst estimate: Casco Bay island construction logistics (car ferry/barge for materials, equipment and crews) |
| `island_septic_system` | 15000 / 25000 / 40000 | usd | estimate | 2026-12-15 | Analyst estimate: Maine subsurface wastewater disposal system (site evaluator HHE-200 design + installed system) for an unsewered island lot |
| `island_well` | 8000 / 12000 / 20000 | usd | estimate | 2026-12-15 | Analyst estimate: drilled well, pump and water test for an island lot without public water |
| `historic_review_premium` | 3000 / 8000 / 20000 | usd | estimate | 2026-12-15 | Analyst estimate: Certificate of Appropriateness drawings/meetings plus historically compatible materials (windows, siding, roofing) |
| `flood_construction_premium` | 15000 / 30000 / 60000 | usd | estimate | 2026-12-15 | Analyst estimate: elevated foundation (lowest floor >= 2 ft above base flood elevation), flood vents, flood-resistant materials and elevation certificates |
| `utility_trench_per_ft` | 40 / 60 / 100 | usd_per_ft | estimate | 2026-12-15 | Analyst estimate: one shared trench for sewer, water and electric feeders to a detached ADU, per foot beyond the included run |
| `utility_run_included_ft` | 30 | ft | estimate | 2026-12-15 | Analyst estimate: utility run length already covered by the sewer lateral / water service / electric line items |
| `cap_rate_small_residential` | 0.05 / 0.06 / 0.07 | fraction | secondary | 2026-12-15 | [Portland, ME small multifamily cap rates ~5-7% (NEREJ Maine multifamily outlook: Portland ~7%; Portland listings at ~3-7.5% on Crexi/LoopNet), via search summaries](https://nerej.com/maine-multifamily-outlook-opportunities-in-portland-bangor-and-lewiston-auburn-kristie-russel-and-blake-wright) |
