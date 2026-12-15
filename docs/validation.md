# Validation: engine vs. real ADU permits (Portland, ME, issued 2022 to 2025)

Owner: Validation workstream. Code: `validation/run_validation.py`. Outputs: `validation/results.csv` (one row per
permit) and `validation/accuracy.md` (generated tables, the source of truth for numbers). Regression test:
`tests/test_validation_smoke.py`.

```bash
docker compose up -d                              # PostGIS loaded per docs/pipeline.md
uv run python validation/run_validation.py        # ~2 min; rewrites results.csv + accuracy.md
uv run pytest tests/test_validation_smoke.py      # 4 permits, ~15 s; skips without the DB
```

The numbers below come from the run on 2026-12-15, with the engine as it was at that moment. The engine v1.1 work was
changing `answer_where` during this run, so rerun the script after engine or rules changes and read
`validation/accuracy.md` for current figures.

## 1. Data: which permits

**Source.** `data/raw/portland_permits/units_constructed_2015_2025.geojson`, the city's "Units Constructed
(2015-2025)" layer (`services1.arcgis.com/Z84SVYy1QoXoOXkk/.../Units_Constructed/FeatureServer/125`, 692 records).
It is a planning-department tracker of **unit-producing** permits. It has permit number, address, CBL, issue date,
work class, existing/approved units, zone, historic district, and an explicit **`ADU` count field**.

**Online check (2026-12-15).** `services1.arcgis.com` is reachable. The live layer is the same data (62 records with
`ADU > 0`, as in the local copy). No other permit layer exists in the city's AGOL org (215 services checked). The
`Energov_Update_TestServer` "Construction Projects" layers are public-works capital projects, not building permits.
`hub.arcgis.com` search is reachable but found no Portland permit dataset. The full Energov permit history is still not
public (see data-sources gap #5). No new blocked host was hit.

**Filter.**
1. ADU record = `ADU >= 1` **or** the description matches `\bADUs?\b|accessory dwelling|accessory unit` (typos
   included). Result: 33 records match both, 5 match only the `ADU` flag, and 0 match only the text.
2. Issued on or after **2022-01-01** by `Permit_Issue_Date`. The fallback to `Approval_Year` was not needed.
3. Hand-reviewed exclusions: none needed. "56 Lower A St" (a replacement for a seasonal cottage) is not matched by the
   filter.

**n = 38 permits on 37 lots.** 34 Revere St has two ADU permits. By issue year: 2022: 7, 2023: 12, 2024: 11, 2025: 8.
Status: 26 complete, 8 issued, 4 closed.

**Uncertainty of the filter.**
- **Population.** This layer is not a full permit export. It lists permits the city counted as producing units, so ADUs
  missing from the tracker are missing here too.
- **Only approvals.** There are no denied or withdrawn applications, so this check measures only the *yes* side:
  how often the engine agrees an approved ADU is allowed (sensitivity). It **cannot measure false "yes" answers.**
  That needs denial records or a public-records request (data-sources gap #5).
- **Doubtful ADU records.** 3 flagged records are doubtful (`type_certainty = low`):
  - 454 Capisic St: the text says "new single-family house"; the `ADU` flag is 1.
  - 91 Forest Ave and 211 Ocean Ave: after-the-fact legalizations.
  - 100 Pleasant St (medium certainty): the text says "carriage house to single-family residence".
- **ADU type.** The type was hand-coded from each description (`ADU_TYPE` in the script). 13 are hand-coded as
  `garage_unclear` or "medium". "Garage" without "attached/detached" is resolved from footprints: a second building of
  200 sq ft or more means detached, but a garage touching the house means attached.
- **Rules era.** 28 of 38 permits were issued **before the 2024-12-04 ADU code rewrite**. The engine applies current
  rules, so agreement on old permits means "allowed today too", not "same reasoning". Agreement by era is in
  accuracy.md: 89% before the rewrite (n=28) and 80% after (n=10). The difference is within noise.
- **Data timing.** The assessor snapshot is from 2023-10. Seven lots already show the permitted ADU as an extra unit
  (for example, TWO FAMILY where the permit says 1 existing unit). This does not change `can_i` today, because the city
  and state rules allow ADUs on 1-3 unit lots. It would matter if a rule keyed on "single-family only".

**Parcel match.** The script tries a point-in-parcel join in EPSG:26856 first, then CBL, then a normalized address,
then the nearest parcel within 50 ft. **All 38 matched point-in-parcel.** All 38 engine zones equal the permit's
`ReCodeZone`. One CBL mismatch: 100 Pleasant St's CBL `040 A021001` is not in the 2025 parcel layer (retired or
merged). The point falls in 79 High St (12 units), which is plausible for a carriage house behind it.

## 2. Accuracy

Ground truth: a permit was issued, so an ADU was allowed. The engine agrees when `can_i.adu_allowed == true`. The 95%
intervals are Wilson score intervals.

| Measure | Result |
|---|---|
| **Engine says ADU allowed** | **33 / 38 = 87% (95% CI 73–94%)** |
| Engine says "no" (`false`) | 0 |
| Engine says "can't tell" (`null`) | 5 (13%) |
| Agreement among decisive answers | 33 / 33 = 100% (95% CI 90–100%) |
| Parcel unmatched / engine exception | 0 / 0 |

**By zone:** RN-1 13/14 (93%), RN-3 12/13 (92%), IR-2 4/4, RN-4 3/3, RN-2 1/2, B-1 0/1, IR-1 0/1.

**By overlay:**

| Overlay | Agreed | Rate | 95% CI |
|---|---|---|---|
| None | 24/24 | 100% | 86–100% |
| Historic | 5/7 | 71% | |
| Island, no shoreland | 4/4 | | |
| Shoreland (any) | 0/3 | 0% | 0–56% |

**By type:** attached or internal 12/13, new detached 11/13, detached conversion 8/10, unknown 2/2.

**Confidence calibration (`can_i.confidence_label`):**

| Label | n | Agree | Rate (95% CI) | Reading |
|---|---|---|---|---|
| high | 23 | 23 | 100% (86–100%) | well calibrated, maybe under-confident |
| medium | 10 | 10 | 100% (72–100%) | under-confident; medium comes from the historic and island caps (0.74) |
| low | 5 | 0 | 0% (0–43%) | every "low" was a "can't tell", never a wrong "yes" |

Labels order correctly: when the engine says "high" it is right. "Low" means "we can't tell", not "probably not", and
that is honest. With n=38, though, calibration can't be judged finely, and with no denials it can't be judged at all
on the *no* side.

**Small sample.** Each permit is about 2.6 points. The overall CI spans 21 points. Sub-group rates with n < 10 are
anecdotes.

## 3. Disagreements, by cause

All five are "can't tell". The engine never said "no".

| # | Permit / lot | Category | What happened | Owner |
|---|---|---|---|---|
| 1 | 6 Samuel Rd (RN-3; 98% of lot in shoreland) | **missing rule** (`rule_null_shoreland`) | `shoreland_per_unit_lot_area_frontage` is null (DEP Ch. 1000 unread), so the engine returns `null`. The city issued the permit (garage conversion). | Rules YAML |
| 2 | 24 Alderbrook Rd (IR-1, Cliff/Peaks shore; 42% shoreland, AE flood) | missing rule (shoreland) | Same rule. A new detached ADU was approved. The lot is also flagged nonconforming. | Rules YAML |
| 3 | 454 Capisic St (RN-1; 40% shoreland) | missing rule **plus engine logic** | The ADU footprint is **0%** inside the shoreland part, yet the whole lot gets "can't tell". The engine treats any shoreland overlap as a shoreland lot. | Engine (+ rules) |
| 4 | 14 Orchard St (RN-2, historic) | **data: assessor land use** | The assessor land use is `BENEVOLENT & CHARITABLE` (a tax-exempt-owner class, not a use) with 2 living units. The engine reads it as non-residential. | Engine (land-use mapping) / data |
| 5 | 170 State St (B-1, historic) | data: assessor land use + zone | `RETAIL SERVICES` with 1 living unit; it is a mixed-use building. The engine stops at "non-residential". B-1 would also trigger the oq_4 cap (no new 1–4 family in B zones). | Engine / Rules (oq_4) |

Shoreland causes 3 of the 5 disagreements, and assessor land-use classes cause 2. There were no zone-match errors, no
lot-size errors and no engine crashes.

**Agreed, with caveats.** 24 Alderbrook Rd is also flagged as a nonconforming lot (island IR-1 minimum). The city
approved it, which is consistent with `state_adu_nonconforming_lot`.

## 4. Where: actual detached ADU footprints vs. the engine's buildable area

Method: the ADU footprint is picked from the city buildings layer, including `proposed` buildings, which the pipeline
drops. It is the secondary building closest to the permit's square feet. That footprint is removed from the lot's
buildings, the engine is re-run, and the script measures the share of the footprint inside `where.buildable_area`. The
violations column lists any lot-line setback, separation or front-exclusion breached by the footprint.

| Group | Footprints | ≥95% inside | Median inside |
|---|---|---|---|
| New detached ADUs | 10 | 4/10 (95% CI 17–69%) | 88% |
| Conversions of existing garages and carriage houses | 8 | 2/8 | 85% |

Conversions are expected to sit in setbacks, because they are legally nonconforming structures, so they are not
counted as engine errors.

No footprint for 5 detached ADUs (63 Alba, 70 Skylark, 14 Orchard, and both 34 Revere ADUs). These are new 2024–25
ADUs not yet in the buildings layer (last edited 2025-12), plus 2 garages that are not mapped.

What the misses on **new** detached ADUs show:

| Constraint | Evidence | Reading |
|---|---|---|
| **Building separation (planning default 10 ft)** | Built ADUs sit 2.7 ft (234 Prospect St, modular), 5 ft (10 Swan St) and 6 ft (75 Douglass St) from other buildings. It is also among the limiting steps at 141 Dorothy St and 24 Alderbrook Rd. | The 10 ft planning separation is **stricter than what the city approves**. Strongest single "where" finding: answer oq_7. |
| **Rear / side small-accessory setbacks** | 25 Motley St sits 2 ft from the rear line (rule 5 ft); 42 Codman St at 0 ft. | 2–3 ft is within typical parcel-vs-footprint misalignment in city layers. At Codman the picked 601 sq ft building may be the old garage, not the new 460 sq ft ADU. Mostly **data alignment / footprint pick**, not a rule error. |
| **Front setback** | 47 Bailey Ave, a flag lot: the ADU is 15 ft from a 30 ft "front" segment (20 ft applied). | **Engine edge classification on flag lots:** the pole's end segments become fronts. Also the front setback rule is `conflicting`. |
| **New shoreland/flood subtraction** | 24 Alderbrook Rd dropped from 97% to 57% inside between two runs on 2026-12-15, when the engine began subtracting the unconfirmed shoreland area. | The approved ADU sits in that area: keep shoreland as a *flag*, not a subtraction, until the per-unit rule is known. |

`where` confidence was **low on all 38 lots**. That is consistent with these findings: separation and the front
setback decide most buildable areas, and both are unverified.

## 5. Prioritized fixes

| # | Fix | Type | Owner | Evidence | Expected effect |
|---|---|---|---|---|---|
| 1 | Resolve `shoreland_per_unit_lot_area_frontage` (read DEP Ch. 1000 §15 or ask the city). Until then, encode the city's practice: ADUs have been approved on shoreland lots. | Rule | **Rules YAML** | 3 of 5 disagreements | Up to +3 agreements (87% → 95%) |
| 2 | Apply the shoreland per-unit question only when the proposed ADU location (buildable area) is inside the shoreland part. Otherwise answer "yes outside the shoreland part" with a caveat. Do not subtract the "unconfirmed shoreland" area from `where`. | Engine logic | **Engine** | 454 Capisic (ADU 0% in shoreland); 24 Alderbrook (97% → 57%) | +1 agreement; buildable area stops excluding approved sites |
| 3 | Treat assessor *ownership/tax* classes as unknown use, not non-residential. Examples: `BENEVOLENT & CHARITABLE`, other exempt classes, and mixed `RETAIL`/`OFFICE` with `living_units > 0`. When living units exist, fall back to them (`principal_kind` from units), with a data caveat. | Engine (land-use mapping) | **Engine** | 14 Orchard St, 170 State St | +2 agreements |
| 4 | Replace the 10 ft planning separation with the city's answer to oq_7. Meanwhile, consider a lower default (for example, building-code fire separation only), labelled as a planning assumption. | Rule / planning default | **Rules YAML** (oq_7); engine owns `planning_defaults.yaml` | Built ADUs at 2.7, 5 and 6 ft | More real ADU sites fall inside the buildable area |
| 5 | Classify front lines on flag lots: ignore street segments shorter than about 35 ft (the pole) when a longer front exists. | Engine bug | **Engine** | 47 Bailey Ave | Correct front setback on flag lots |
| 6 | B-zone ADUs: confirm oq_4 (can an existing house in B-1/B-2/RN-5 add an ADU?). 170 State St (B-1) was approved in 2025. | Rule | **Rules YAML** | 170 State St | Removes a 0.49 cap |
| 7 | Load the `proposed` building footprints for the "ADUs on your street" feature and as evidence of existing ADUs. Refresh the assessor snapshot (2023) and the buildings layer. Add a parcel-to-footprint alignment tolerance of about 2–3 ft to the setback tests in validation. | Data | **Pipeline/data** | 5 detached ADUs without footprints; 7 lots already count the ADU | Better footprint coverage |
| 8 | Get denial/withdrawal records (an Energov export by public-records request) so the check can measure false "yes" answers. | Data | **Data sources** | Only approvals in the layer | Real specificity, and calibration of "high" |

Fixes 1, 4 and 6 belong to the rules YAML owner. Fixes 2, 3 and 5 belong to the engine owner. Fixes 7 and 8 belong to
pipeline and data sources.

## 6. Regression use

- Rerun `validation/run_validation.py` after any rules or engine change, then diff `validation/results.csv`. The
  `outcome`, `category`, `fp_overlap_pct` and `fp_violations` columns are what move.
- `tests/test_validation_smoke.py` pins 3 permits that must stay "agree" (an RN-3 conversion, an RN-1 new detached ADU
  with a footprint check, and a Peaks IR-2 ADU). It also pins 1 known shoreland gap that may improve but must not crash.
- When the city adds 2026 records to the layer, the issue-date filter picks them up. New permit numbers fall back to
  the regex type classifier, so add them to `ADU_TYPE` after reading their descriptions.

## 7. Status after the integration audit (2026-12-15, latest run)

Source of truth for numbers: `validation/accuracy.md` (regenerated 2026-12-15 after the audit changes).

| Measure | v1 (section 2) | After engine v1.1 + audit |
|---|---|---|
| Engine says ADU allowed | 33/38 = 87% | **37/38 = 97% (95% CI 87–100%)** |
| "No" / "can't tell" | 0 / 5 | 0 / 1 |
| New detached ADU footprints ≥95% inside buildable area | 4/10 | 6/10 (median 100%) |
| Conversions ≥95% inside | 2/8 | 4/8 |

Status of the section 5 fixes: **1** partial — the rule now holds secondary DEP values, but the conflict stays open
because the city approved ADUs on shoreland lots that fail them; 6 Samuel Rd (98% shoreland) is the one remaining
"can't tell" (category `rule_conflict_shoreland`). **2** done (engine v1.1). **3** done (14 Orchard St and 170 State St
agree). **4** partial: planning separation lowered to 6 ft; oq_7 still open. **5** no bug found (47 Bailey Ave has two
real 30 ft front segments). **6** open (oq_4; 170 State St agrees but is capped low). **7–8** open (data requests).
The v1.1 accuracy rows in spec §13.2 (reviews triggered vs. permit records; fees vs. `fees_estimate`) are **not
measured yet**: the permit layer has no review or fee fields. That needs the Energov export.
