# Audit + integration report (2026-12-15)

Owner: Audit + integration workstream. Scope: every acceptance criterion in `docs/spec.md` (AC-01 to AC-49), the
coordinator's six known issues, and alignment with the founder's goals. All numbers below come from runs on
2026-12-15 after the fixes in this report.

**Runs used as evidence**
- `uv run pytest`: **325 passed** (42 of them need the PostGIS DB; it was up and loaded).
- Web: `npm run build` (no tracing warning), `npm run lint` (clean), `npx vitest run`: **29 passed**,
  `npx playwright test`: **8 passed**.
- `uv run python -m lotcheck.export --addresses data/test_addresses.csv`: 10 lots + 10 site plan PDFs, all valid.
- `uv run python validation/run_validation.py`: **37/38 = 97%** agreement (95% CI 87–100%), 0 "no", 1 "can't tell".
- An audit script over the 10 exported lots (kept out of the repo) checked AC-01, 12–16, 28, 32, 35–45 and 49 field by
  field: 1,181 checks, 0 failures.

## Summary

| Status | Count | ACs |
|---|---|---|
| pass | **42** | 01–21, 23, 26, 27, 29, 31–45, 48, 49 |
| partial | **5** | 22, 25, 28, 30, 46 |
| fail | **1** | 47 (builder branding not built) |
| deferred | **1** | 24 (axe-core audit not run) |

## Fixes applied in this pass

| # | Issue | Change | Files | Tests |
|---|---|---|---|---|
| 1 | Best use recommended "attached/internal ADU" on 7 of 10 lots from a blended cost, though the interior layout is unknown | Only geometry + rules confirmed options (`adu_detached`, `second_principal_building`, `max_units`) can be recommended. `adu_attached_or_internal` and `convert_to_duplex` carry the blocker "Interior layout unknown — verify on site visit", which `two_adus` inherits; the attached cap drops to 0.5. New `feasibility_basis` per option and `best_use.site_visit_option_id`. The summary says "Worth checking on the site visit: …" when a layout option would win on value. New checklist item `interior_layout_site_visit`. The web marks that option "Worth checking on the site visit". | `src/lotcheck/engine/best_use.py`, `permit_readiness.py`, `web/lib/lot-report.ts`, `web/components/builder-answers.tsx` | `tests/test_best_use.py` (5 new tests), vitest "real engine lots never recommend…", e2e lot test |
| 2 | AC-38: unknown floor area forced `needs_info` | `principal_gfa` is now `needed` (source owner) with an "estimate" note. Added `where.max_adu_size_is_estimate`, and the site plan prints "(estimate)". Spec AC-38, FR-G1, the FR-G2 table and §12 T01/T07 were updated. | `permit_readiness.py`, `engine.py`, `siteplan/render.py`, `docs/spec.md` | `test_plain_large_lot_is_ready_to_design`, `test_plan_draws_engine_proposed_adu_size_not_cap` |
| 3 | Shoreland per-unit rule was null | Tried primary sources once more: `www.maine.gov` returned 403 (Ch. 1000 docx and guidance PDF), `cushing.maine.gov` got a proxy 403, and `regulations.justia.com` did not resolve. Read 38 M.R.S. §439-A in full on legislature.maine.gov: it has **no** per-unit standard. Saved it to `docs/research/primary/state/title38sec439-A.{html,txt}`. Portland Art. 11 has none either. Entered the DEP Ch. 1000 §15(A) values (tidal 30,000 sq ft + 150 ft; non-tidal 40,000 sq ft + 200 ft per unit) as `verification: secondary` with notes. **The conflict stays open**, because the city approved ADUs on shoreland lots that fail these minimums. The engine now interprets the value only when the ADU site is inside the shoreland part (that gate is unchanged). A lot that fails returns "can't tell" and names both sides while the conflict is open, and `false` once it is resolved (AC-19). A lot between the tidal and non-tidal minimums returns "can't tell". A lot that passes is allowed, capped at medium, with a note that frontage was not checked. | `rules/portland-maine-adu-rules.yaml`, `engine.py`, `validation/run_validation.py` (category text), `docs/research/*` | `tests/test_shoreland_per_unit.py` (5 tests) |
| 4 | Web: `next build` traced the whole project; fixtures were shown in production | `lib/data.ts` marks its dynamic paths with `turbopackIgnore`. `next.config.ts` adds `outputFileTracingIncludes` for `public/data` only; the `/lot/**` glob is needed because `[lotId]` is a glob class. The lot function now traces 25 data files instead of the whole repo. Fixtures are visible in dev, or with `SHOW_FIXTURES=1`, and are otherwise hidden from search, the builder page and lot URLs. Playwright now uses the 10 real lots and checks that every site plan PDF downloads. Vercel notes were added to `web/README.md`. | `web/lib/data.ts`, `web/next.config.ts`, `web/app/builders/page.tsx`, `web/e2e/smoke.spec.ts`, `web/README.md` | e2e "fixture lots are hidden…", "all 10 real test lots…" |
| 4b | **Found in audit:** address search (`GET /api/addresses?q=`) and the builder batch (`POST /api/builders/check`) sent address text to the server, which violates NFR-4 / AC-26 / AC-46 | The browser now fetches the index once (`GET /api/address-index`, no query) and matches locally. Lot JSON is fetched by `lot_id` only. Both query routes were removed. | `web/lib/client-data.ts`, `web/components/AddressSearch.tsx`, `web/app/builders/check/BulkCheck.tsx`, `web/app/api/address-index/route.ts` | e2e checks that no request contains the typed or pasted addresses |
| 4c | **Found in audit:** no builder-consent box (FR-X5, AC-29, AC-48) | Added an unticked checkbox to the homeowner form. Requests store `builder_consent` and `builder_contact` (`"consented"` or `"no builder contact"`). | `web/lib/report-requests/schema.ts`, `web/app/api/report-requests/route.ts`, `web/components/ReportRequestForm.tsx` | vitest consent tests, `tests/report-form.test.tsx`, e2e builder match |
| 4d | **Found in audit:** the order button showed on condo lots (AC-21) | `ReportRequestForm` takes `allowOrder`; the lot page sets it to false when `principal_structure` is condo. | `web/app/lot/[lotId]/page.tsx`, `ReportRequestForm.tsx` | `tests/report-form.test.tsx` |
| 4e | **Found in audit:** the site plan drew the largest footprint that fits (e.g. 1,536 sq ft), not the ADU that was priced (~600 sq ft) | The plan now draws the engine's `proposed_adu` size when present. | `src/lotcheck/siteplan/geometry.py` | `test_plan_draws_engine_proposed_adu_size_not_cap` |
| 4f | Builder page heading "A permit-ready packet" (AC-49) | Renamed to "Permit-ready packet (preliminary)". | `web/app/builders/page.tsx` | — |
| 5 | Project skill was written before the YAML existed | Rewrote `references/schema-and-ids.md` to the real structure and all 94 real ids (`local_copy`/`retrieved`, the conflict-resolution text heuristic, nested value shapes, planning defaults). Fixed SKILL.md: file table, hosts that work, test commands, current open conflicts. The validation snippet now passes on the real file (it reports 21 primary_text rules that have no quote yet, as a warning). Also updated the sources note, the two agents and the GIS skill's stale lines. | `.claude/skills/portland-maine-adu-rules/**`, `.claude/agents/*.md`, `.claude/skills/lot-feasibility-gis/SKILL.md` | snippet run: "94 rules OK" |
| 6 | Open items in integration notes | Added a **Status (audit 2026-12-15)** line to all 36 items (resolved, partial, deferred with owner, or superseded), plus an audit entry. | `docs/integration-notes.md` | — |

The 10 lots and site plans were re-exported, and validation was re-run after all engine changes. `docs/engine.md`
and `docs/validation.md` §7 were updated.

## Acceptance criteria

| AC | Requirement (short) | Status | Evidence | Fix applied / recommended |
|---|---|---|---|---|
| AC-01 | Schema valid; confidence in [0,1], label matches, ≥1 citation or ≤0.25 | pass | `test_every_lot_contract_valid`; audit script 70/70 answers, 563/563 citation verification labels match the YAML | — |
| AC-02 | Secondary limiting rule → 0.50 medium | pass | `test_ac02_secondary_limiting_rule_gives_medium` | — |
| AC-03 | Null limiting rule → null, ≤0.25, caveat names rule | pass | `test_ac03_null_limiting_rule_is_unknown` | — |
| AC-04 | Conflict → low, caveat names both values | pass | `test_ac04_conflicting_rule_caps_label_low`, `test_small_shoreland_lot_with_open_conflict_is_cant_tell_and_names_both_values` | — |
| AC-05 | Typical RN lot: allowed, cites city and state rule | pass | `test_ac05_typical_rn_lot`; T01/T02 | — |
| AC-06 | 100×100 setback envelope area ±1 | pass | `test_ac06_setback_envelope_area` | — |
| AC-07 | Corner lot both fronts / null-rule caveat | pass | `test_ac07_corner_lot_both_streets_buffered` | — |
| AC-08 | No buildable area in front-of-house sweep | pass | `test_ac08_front_exclusion_has_no_overlap_with_buildable` | — |
| AC-09 | Distance to buildings ≥ S − 0.5 | pass | `test_ac09_separation_from_buildings` | — |
| AC-10 | Empty area → null, names constraint, mentions attached | pass | `test_ac10_everything_removed`; T06 summary | — |
| AC-11 | Footprint ≤ min(terms) | pass | `test_ac11_footprint_bounded` + acceptance | — |
| AC-12 | Unknown ledge → high allowance; shallow → high | pass | `test_ledge_tiers`, `test_unknown_ledge_lowers_confidence`; 10/10 risk values valid | — |
| AC-13 | Cost ordered, assumption ids exist, items sum ±$1 | pass | audit script 191/191; `test_low_likely_high_invariants` | — |
| AC-14 | Crane false when blocked; note mentions wires/trees | pass | `test_crane_blocked_picks_cheaper_option`; 10/10 notes | — |
| AC-15 | Four scenarios with notes + citations; payback null if ≤0 | pass | `test_ac15_ac16_earnings_scenarios`; 10/10 | — |
| AC-16 | No `str` scenario; STR note with labels | pass | same test; 10/10 | — |
| AC-17 | Island without sewer: island overlay, septic, ≤ medium | pass | `test_ac17_island_without_sewer`, `test_island_lot` (T10) | — |
| AC-18 | Historic: CoA effect, not false, ≤ medium | pass | `test_ac18_historic_overlay`, `test_historic_lot` (T04) | — |
| AC-19 | Shoreland area < 2× per-unit → false, rule first | pass | `test_ac19_small_shoreland_lot_is_not_allowed_once_rule_confirmed`. With today's open conflict the answer is "can't tell" (AC-04 applies). | Value now filled (secondary); ask city oq_10 |
| AC-20 | Nonconforming warning + state rule | pass | `test_ac20_nonconforming_small_lot`; T06 | — |
| AC-21 | Condo: null, association, order button hidden | pass | `test_condo_is_cant_tell`; `tests/report-form.test.tsx` | Fixed in this audit (button hidden) |
| AC-22 | Unknown address: message + 3 recovery options, no console error | partial | e2e "unknown address shows a helpful empty state". It shows 3 typing tips, but not "pick from map" or "join waitlist", and console errors are not asserted. | Add map-pick and waitlist links; assert `page.on('console')` |
| AC-23 | Multi-building: all subtracted, principal stated | pass | acceptance (AC-23 in `test_engine_acceptance.py`) | — |
| AC-24 | axe-core 0 serious at 360 px; no h-scroll; table keyboard reachable | deferred | Not run: `@axe-core/playwright` is not installed | Add an axe e2e at 360 px before launch |
| AC-25 | Lighthouse LCP ≤2.5 s, CLS <0.1; index ≤500 KB gz | partial | Index is 379 B gzipped (10 lots); each lot JSON is under 150 KB. No deployed Lighthouse run. | Run Lighthouse on the Vercel preview |
| AC-26 | No request contains address text | pass | e2e "all 10 real test lots… no address text on the network" | Fixed in this audit (was `/api/addresses?q=`) |
| AC-27 | Deterministic export | pass | `test_deterministic_output` | — |
| AC-28 | Disclaimer in summary and every printed page; no "guaranteed/approved" | partial | Web disclaimer visible (e2e). JSON has 0 forbidden words (10/10). No print stylesheet, so "every printed page" is not met. | Add `@media print` footer with the disclaimer |
| AC-29 | Consent unticked; no-consent leads not exported | pass | `tests/report-form.test.tsx`; stored `builder_contact: "no builder contact"` (e2e JSONL). No lead-sheet export exists yet, and none may skip this field. | Fixed in this audit |
| AC-30 | All §12 expectations for the 10 CSV rows | partial | `tests/test_engine_acceptance.py` 15 tests pass. **T03 is not detected as a corner** (St Jude St is not adjacent or parallel), so the test accepts both. | Data sources: choose a clear corner lot |
| AC-31 | §13.2 targets met or gaps reported | pass | 97% ≥ 90% target. 9/10 new detached footprints are ≥80% inside (target ≥75% of lots). v1.1 rows (reviews, fees vs. permits) are not measurable; reported in `docs/validation.md` §7 | Energov export |
| AC-32 | Six options, fixed order, fields, blockers when not allowed | pass | audit script 70/70; `test_all_contract_options_present_and_valid` | — |
| AC-33 | Zone gate: no conversion/second/max in RN-5/6 etc. | pass | `test_never_recommend_disallowed_dwelling_types` (RN-5, RN-6, TOD-1, B-2) | — |
| AC-34 | Recommendation = highest value among allowed with conf ≥0.5 | pass (amended) | `test_recommendation_is_best_allowed_confident_option`. **Audit amendment:** only geometry-confirmed options are eligible; spec FR-F6 updated | Founder: confirm the amendment |
| AC-35 | No qualifying option → null, "Needs info", status not ready | pass | 5/5 lots without a recommendation; `test_needs_info_when_nothing_confident`, `test_no_confirmed_option_gives_needs_info_with_site_visit` | — |
| AC-36 | Ranges ordered; value = 12×NOI/cap − cost | pass | 86/86 ranges; `test_value_added_is_income_cap_minus_cost` | — |
| AC-37 | Caps: ≤0.74 layout options; ≤0.49 second/max unless footprint ok | pass | 50/50; attached now ≤ 0.5 (`test_attached_internal_capped_and_flagged`) | — |
| AC-38 | Status logic; GFA `needed` not a gap (v1.1 decision); condo blocked | pass | 10/10 `principal_gfa` = needed; `test_plain_large_lot_is_ready_to_design`, `test_condo_is_blocked_or_needs_info` | Spec reworded in this audit |
| AC-39 | Historic CoA review, staff/board by 500 sq ft; internal exemption note | pass | T04: `historic_coa` with "administrative staff review … at or under 500 sq ft" and "Interior-only work … exempt". Citation is Sec. 16.5.2/Table 16-A (YAML, primary), not 16.5.1 as the spec says | Spec: correct the section number |
| AC-40 | Shoreland review; flood with Sec. 12.4 when footprint touches SFHA | pass | T05/T09 `shoreland`; T09 `flood` cites Sec. 12.4. It is also listed when only the lot (not the footprint) touches the SFHA, with text saying the drawn area avoids it, which is a deliberate false positive. | — |
| AC-41 | No sprinkler for detached 1-unit; sprinkler for 3+ units | pass | 10/10; `test_attached_adu_on_two_family_triggers_sprinkler` | — |
| AC-42 | Never `planning_board`; checklist cites §4364-A(5-A) | pass | 10/10; `test_planning_board_never_a_review_but_checklist_says_not_required` | — |
| AC-43 | Sewer connection always; island unknown sewer → needs_info | pass | 10/10; `test_island_without_sewer_lists_septic` | — |
| AC-44 | Fees ordered, ids exist, fee year stated | pass | 10/10 | — |
| AC-45 | Site plan PDF: banner every page, parcel id verbatim, generated_at, scale bar, north arrow | pass | 10/10 PDFs. Text extraction shows "272  O006001" (double space), "PRELIMINARY — NOT FOR CONSTRUCTION", "SCALE 1" = 25'", "N". `tests/test_siteplan.py` (30) | — |
| AC-46 | Batch of 10 incl. unknown + multi-parcel; no address on network | partial | No address on the network (e2e, fixed in this audit); unknown rows listed. **No multi-parcel chooser**: `matchAddress` returns no match when ambiguous. Limit is 25, not the 50 in FR-H1 | Add chooser; raise limit to 50 |
| AC-47 | Branded report: builder name on cover/footer | **fail** | FR-H4 branding not built | Build branding (localStorage) + print view |
| AC-48 | "Get matched with a builder" first; consent unticked; no-consent stored as such | pass | `tests/report-form.test.tsx`; e2e builder match | Fixed in this audit |
| AC-49 | No "approved/guaranteed"; "permit-ready" only in the title; "stamped" only negative | pass | 10/10 lot JSON; builder page heading fixed. Discovery-kit marketing copy still says "permit-ready packet" (outside the report/packet scope) | Align landing copy if desired |

## Alignment with founder goals

| Goal | Verdict | Notes |
|---|---|---|
| **Builder-first** | Mostly | `/builders` page, batch pre-check with CSV, best use + permit readiness on every lot, site plan PDFs. Missing: packet download (FR-H3), branding (FR-H4, AC-47), usage counting (FR-H6). Today a "packet" means the founder emails the PDF + page by hand. |
| **Best use of the whole lot** | Yes, now honest | All 6 options are evaluated. After the audit, the recommendation is a detached ADU on 5 lots and "Needs info" on 5. The attached/internal option is flagged "worth checking on the site visit" on 7 lots instead of being recommended. Value added for a detached ADU is slightly negative on long-term rent alone (−$1.5k to −$20k), so the honest message for most lots is that it pays through owner use, a rent swap or lower builder pricing, not pure rental yield. |
| **Permit readiness** | Yes | Status, permit path, reviews, checklist, fees and site plan exist for all 10 lots. Statuses: 4 ready_to_design, 6 needs_info, 0 likely_blocked. GFA no longer blocks status (AC-38 decision). |
| **Honest confidence** | Yes, with one systemic weakness | `where` is **low on all 10 lots and all 38 permits** because separation (oq_7) is null and the front setback is conflicting. That is honest, but it makes the drawn buildable area the weakest answer. Calibration on permits: high 23/23, medium 14/14 agree. |
| **Citations everywhere** | Yes | 563 citations across the 10 lots, all matching the YAML verification labels. 83 of 94 rules are `primary_text`. Weakest links: separation (null), front setback (conflicting), shoreland per-unit (secondary), historic districts list (unverified). |
| **Cost realism vs. ~$150k–$400k Maine range** | Plausible, unvalidated | Detached ADU likely cost is $200k–$286k across the 10 lots (island highest), inside the range. Assumptions are mostly `estimate`/`secondary` (search summaries; several builder sites were unreachable). No real builder quotes yet. |
| **Ledge / crane access** | Present, coarse | SSURGO depth to bedrock (often "unknown" on the peninsula). Crane check is clear-path/reach geometry only; wires and trees are not checked (stated). |
| **Portland rental rules** | Present | STR, rent-control and voucher notes carry verification labels. STR is not modeled (by design). |
| **Published accuracy vs. permits** | Partly | 97% agreement on 38 approvals, but only the "yes" side is measured (no denials). Not yet shown on the builder page. |
| **Discovery kit aligned to builder go/no-go** | Yes | GO needs ≥3 builders committing in writing to pay and ≥2 using a sample packet on a real job (`go-no-go-tracker.xlsx`). The builder landing page still needs `FORM_ENDPOINT`. Packets must be hand-assembled from the site plan PDF and the lot page until FR-H3 exists. |
| **Edge over the free Maine ADU Guide wizard** | Partly | Code-cited precision, drawn area, best use, ledge/crane, permit readiness and rental rules are differentiators. The drawn area is low-confidence until the city answers oq_7/oq_5, which is the single biggest gap in the "precision" claim. |

## Top 10 next steps for the founder

1. **Ask the city: ADU-to-building separation (oq_7).** This one answer moves the buildable area on almost every lot from low toward medium or high. Built ADUs sit 2.7–6 ft from other buildings.
2. **Ask the city: front-setback averaging (oq_5)** and **RN-1/RN-2 minimum lot size vs. the state 5,000 sq ft cap** (oq_1, `conf_min_lot_size_rn1_rn2`): which governs today for lots on public water and sewer?
3. **Ask the city / DEP: shoreland per-unit lot area (oq_10).** Does DEP Ch. 1000 §15(A) (30,000 sq ft + 150 ft per unit, tidal) apply to ADUs in Portland's Shoreland Overlay? The city's own approvals (e.g. 6 Samuel Rd, 2024) suggest it does not. The answer flips "can't tell" to yes or no on every shoreland lot.
4. **Data request: assessor bulk export** with gross floor area, stories and homestead/owner-occupancy flags. It turns the 2/3 size cap from an estimate into a number and supports rent-control notes.
5. **Data request: Energov permit export** (ADU, accessory and garage permits, including denials and withdrawals, with fees and review types). It measures false "yes" answers, fees vs. `fees_estimate`, and reviews triggered (spec §13.2 v1.1 rows).
6. **Real builder quotes:** get 3–5 recent Portland-area detached, attached and modular ADU contracts, with ledge/blasting and crane line items, to replace `estimate` cost assumptions. Detached value added is near zero on long-term rent, so quotes decide the pitch.
7. **Decide the best-use rule** (this audit's amendment): only geometry-confirmed options are recommended, and attached/internal is "worth checking on the site visit". Confirm with 2–3 builders that this matches how they qualify jobs.
8. **Build the builder packet** (FR-H3 download, FR-H4 branding, FR-H6 usage counts). These are needed for the "≥2 builders used a packet on a real job" GO target, and fix AC-47.
9. **Deploy to Vercel** (Root Directory `web`; set `REPORT_REQUESTS_WEBHOOK_URL`, `NEXT_PUBLIC_MAP_STYLE_URL`; leave `SHOW_FIXTURES` unset). Then run Lighthouse and axe on the preview (AC-24, AC-25) and add a print stylesheet with the disclaimer (AC-28).
10. **Ask the city: impact fees and the fee schedule for ADUs** (oq_12, spec §16.2 Q14), plus **B-zone / RN-5/6 ADUs on existing houses** (oq_4; 170 State St, B-1, got one in 2025). Then fill `fee_historic_coa` / `fee_shoreland` / `fee_flood_permit` and pick a clear corner test lot to replace T03.

## Known limitations not fixed here
- The `where` answer is low-confidence everywhere until oq_7 and oq_5 are answered.
- The all-lots export is 812 MB. Shard or slim it before shipping more than the 10 test lots (web/README.md "Deploying to Vercel").
- Static fixture JSON files stay downloadable under `/data/lots/fixture-*.json` (hidden from search and pages only).
- The client-side batch check reads `/data/lots/<id>.json` from `public/`, so a custom `LOT_DATA_DIR` must still mirror the files there.
- Spec §4.2 still describes a `quality` field that the cost config implements as `verification` (deferred to the Spec owner).
- `data/raw/` is gitignored and there is no download script, so a fresh clone cannot run the pipeline without a copy
  of the raw layers (238 MB here). Endpoints are in `data/sources.yaml` and the `*.meta.json` files. Writing a
  downloader is a Data sources task.
