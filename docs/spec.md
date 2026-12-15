# Spec: Lot Check Portland (v1, with v1.1 changes)

Status: DRAFT for founder review. Owner: Spec workstream. Date: 2026-12-14; **v1.1 update 2026-12-15**.
Source of truth for shared paths, schemas and confidence mapping: `CONTRACT.md`. Where this spec and CONTRACT.md disagree, CONTRACT.md wins and this spec must be updated.

> **v1.1 summary (CONTRACT.md "v1.1 scope change").**
> - **Primary customer:** ADU builders, modular/prefab dealers and design-build firms. They buy site pre-checks before a site visit, and permit-ready packets.
> - **Homeowners:** a secondary entry point whose main call to action is "Get matched with a builder".
> - **Two new answers:** `answers.best_use` (best use of the whole lot) and `answers.permit_readiness` (status, checklist, reviews triggered, fees and a preliminary site plan PDF).
>
> Sections changed or added in v1.1 are marked **(v1.1)**. Unmarked sections are unchanged from v1.

---

## 0. Assumptions (correct these first)

1. **v1 is a static web app over pre-computed per-lot JSON.** The engine runs offline in batch; the browser never queries PostGIS. Address lookup happens in the browser against `address-index.json`.
2. **Rule values are not known yet.** The research notes (docs/research/notes/) could not read primary code text. Almost every Portland value (setbacks, ADU size cap, separation, shoreland per-unit area) is `secondary` or `unverified`. This spec defines *behavior*, not values. The engine reads all values from `rules/portland-maine-adu-rules.yaml`, and a `null` value must produce "unknown", never a guess.
3. **The $79 paid report is the same engine output plus a human review** (checklist in FR-X6), delivered as a printable PDF/web page by email. Payment uses an external payment link. v1 builds no checkout.
4. **"Extra units" means the count of dwelling units allowed on the lot** (ADUs + additional principal units under Portland's 4-units-per-lot rule and 30-A M.R.S. §4364-A). v1 *reports* the count. It only draws and costs **one detached ADU**.
5. **Short-term rental (STR) income is not modeled in v1.** STR rules appear as `rules_notes` in the rental guide, because the STR cap is reportedly nearly full and the new-ADU exemption is unverified. The four modeled scenarios are the CONTRACT's: `long_term`, `mid_term`, `voucher`, `owner_swap`.
6. **Rent and voucher assumptions live with the cost model** in `config/cost_assumptions.yaml` (keys prefixed `rent_`, `voucher_`), so every dollar figure has a named, sourced assumption. (Noted in `docs/integration-notes.md`.)
7. **(v1.1) Builders are the primary buyer, and the product stays a static app.**
   - Batch pre-checks, branded reports and packet downloads all run in the browser over the pre-computed lot JSON and the pre-generated site plan PDFs.
   - No server receives addresses (NFR-4 unchanged).
   - Payment is still an external link or invoice: no checkout and no accounts in v1.1.
8. **(v1.1) "Best use" compares options; it does not design them.**
   - Only `adu_detached` gets drawn geometry and a full cost from the cost model.
   - The other options get a unit count, a rough footprint check, and a cost and income estimate from named assumptions. Their confidence is capped as described in §8c.
   - `value_added_estimate` is a planning number for ranking options. It is not an appraisal.
9. **(v1.1) The permit packet is preliminary.** It contains:
   - the site plan PDF, per the CONTRACT;
   - the checklist;
   - the reviews triggered;
   - the fee estimate.

   It is the starting kit for a designer and the permit application. It is not stamped drawings, structural design or a survey, and we never submit anything to the city on anyone's behalf.
10. **(v1.1) Planning board.**
    - State law (30-A M.R.S. §4364-A(5-A), as amended by P.L. 2025 c.385 and c.733 / LD 2173) bars planning-board review for structures of up to 4 units and for ADUs. The c.733 ADU provision is effective 2027-07-01.
    - Portland already handles ADUs through a building permit (P&I FAQ, primary_snippet).
    - So the engine never puts `planning_board` in `reviews_triggered` for any best-use option. The checklist states that review is not required, with the citation (FR-G4).

---

## 1. Objective

### 1.1 Problem
Maine law (30-A M.R.S. §§4364-A, 4364-B) and Portland's ReCode (effective 2024-12-04) now let most residential lots add units. Homeowners cannot easily find out (a) whether *their* lot qualifies, (b) where a unit would fit, and (c) what it would really cost and earn in Maine. The closest free tool (GPCOG's Maine ADU Guide) gives counts, not lot geometry, Maine site costs or rent scenarios.

### 1.2 What we are building
A homeowner enters a Portland, Maine address and gets a lot report with five answers. **(v1.1)** A builder (primary user) or a homeowner enters an address and gets seven answers, a–g:

| # | Answer | Report section (`answers.*`) |
|---|---|---|
| a | Is an ADU / are extra units allowed, and how many? | `can_i` |
| b | The buildable area drawn on the lot | `where` |
| c | Ledge (shallow bedrock) risk flag | `cost.ledge` |
| d | Maine-specific cost range (low / likely / high) | `cost` |
| e | Rent scenarios: long-term, mid-term, voucher, owner-swap | `earnings` |
| f **(v1.1)** | Best use of the whole lot: which options are allowed, what each adds, and which we recommend | `best_use` |
| g **(v1.1)** | Permit readiness: status, permit path, reviews triggered, checklist, fees, preliminary site plan PDF | `permit_readiness` |

Every answer has a **confidence level** and **code citations**. Every report says that **Portland Permitting & Inspections makes the final decision.**

**(v1.1)** The same report serves two entry points:
- **Builder pre-check (primary):** an address or a batch of addresses goes in. Out come a pre-check report and, on request, a permit-ready packet.
- **Homeowner report (secondary):** the call to action is "Get matched with a builder".

### 1.3 Business model (context, not built in v1) **(v1.1 rewritten)**
v1 (superseded): homeowners paid $79 for a reviewed report, and builders paid flat per-lead fees.

v1.1 **pricing hypotheses**. These are to be tested in discovery (`discovery-kit/`) and are **not final prices**:

| Offer | Buyer | Hypothesis | What it includes |
|---|---|---|---|
| Pre-check (per address) | Builder | **$15–$49** per pre-check | Full lot report (answers a–g), confidence and citations, branded PDF for the homeowner |
| Subscription | Builder | **$99–$299 / month** | A monthly allowance of pre-checks, batch input, branding. The allowance size is to be set from interviews. |
| Permit-ready packet | Builder (per job) | **$199–$399** per packet | Pre-check + site plan PDF + checklist + reviews triggered + fee estimate, after human review (FR-X6) |
| Reviewed report | Homeowner | $79 (unchanged) | Kept as a secondary offer; main homeowner CTA is the builder match |
| Builder trial | Builder | 5 free pre-checks | Discovery offer on `discovery-kit/builder-landing-page.html` |

- All fees are **flat**: per pre-check, per packet or per month. **Never a percentage** of a job or a sale (Maine real-estate licensing risk).
- Homeowner-to-builder matches are free to the homeowner in v1.1. Whether builders pay for matches is an open question (§16.2 Q15).
- **Go/no-go (4 weeks, v1.1):** GO needs both:
  - **≥ 3 builders commit in writing to pay** (per pre-check or subscription), **and**
  - **≥ 2 builders use a sample permit packet on a real job**.

  Homeowners paying $79 is now a supporting metric (§13.1).

### 1.4 Differentiators (each must be visible in the product)
1. Code citation + confidence on every answer.
2. Maine-specific costs: frost-depth foundations, ledge from SSURGO, cold-climate heat pumps, contractor scarcity.
3. Crane / delivery-truck access check.
4. Rental-strategy guide with Portland STR and rent-control rules.
5. Owner-swap scenario ("live in the ADU, rent the house") for older owners.
6. "ADUs on your street" from permit records.
7. **(v1.1)** The buildable area drawn on the parcel, not just a yes/no.
8. **(v1.1)** Best use of the whole lot. Portland allows up to 4 units on mainland lots where 1–4 family is permitted, plus up to 2 ADUs (Ch. 14 Sec. 6.6.2(A)(3); rules report §1).
9. **(v1.1)** Permit-ready packet: preliminary site plan PDF, checklist, reviews triggered and fees.
10. **(v1.1)** Published accuracy against issued permits (§13.2), shown on the builder page and in every report footer.

### 1.5 Competitive positioning **(v1.1)**
**The Maine ADU Guide** (maineaduguide.org):
- Made by the Greater Portland Council of Governments with state Housing Opportunity Program funding; the tool is built by FutureLot.
- Offers a free statewide "ADU Wizard": address in, an AI "gut-check" on whether an attached or detached ADU might fit, rough costs, and a draft email to the town.
- So **"Can I build?" is commoditized** and free. We don't compete on that question alone.

| | Maine ADU Guide wizard (free) | Lot Check Portland |
|---|---|---|
| Geography | Statewide | Portland, Maine only (deep, not wide) |
| Rules | AI gut-check | Code-cited rules (city Ch. 14 + state statutes) with confidence per answer |
| Where it fits | "Might fit" | Buildable area drawn on the parcel, with setbacks, separation and the front-yard rule |
| Whole lot | ADU focus | Best use across ADU, 2 ADUs, conversion, second building, max units |
| Site risk | — | Ledge (SSURGO) and crane / truck access |
| Costs | Rough | Maine line items with named, dated assumptions |
| Permit step | Draft email to the town | Permit-ready packet: site plan PDF, checklist, reviews triggered, fees |
| Rentals | — | Portland rent-control and STR rules per scenario |
| Accuracy | — | Published comparison against issued permits |
| Buyer | Homeowners, towns | Builders first (pre-checks, packets); homeowners second |

**Positioning line for builders:** "Know which Portland lots are worth the drive, and start the permit with a packet."
- The free wizard is the homeowner's first step. We are the builder's next step.
- We don't disparage the Guide. We can point homeowners to it for towns outside Portland.

**Builders and dealers to recruit and learn from:**
- Backyard ADUs (Brunswick; about 120 ADUs by the end of 2025);
- BrightBuilt (Portland; prefab);
- greater-Portland GCs and design-build firms.

Maine builder guides put ADUs at roughly **$150k–$400k**. A $15–$49 pre-check or a $199–$399 packet is under 0.3% of a typical job.

---

## 2. Users and jobs-to-be-done **(v1.1: builder is primary)**

### 2.0 Primary persona (v1.1): builder estimator / owner
**Who:** the owner, estimator or sales lead at an ADU builder, modular/prefab dealer or design-build firm working in greater Portland. They decide which inquiries get a site visit, write the estimate, and own the permit application, or hand it to a designer.

| Job to be done | Today | What Lot Check must give them |
|---|---|---|
| **Qualify leads before site visits** | Drive out, measure, look up zoning by hand. Many visits die on zoning, lot size, overlays, ledge or access. | Batch pre-check of inquiries. Each address gets a status (ready to design / needs info / likely blocked), units allowed, buildable area and limiting constraint, ledge and crane flags. All within 1 minute per address. |
| **Faster estimates** | Site visit + desk research before a number goes out | Footprint that fits, ledge risk tier, access, cost line items with assumptions, fees. Enough for a range at first contact. |
| **Fewer permit surprises** | Reviews, fees, sprinkler and sewer questions found late | `permit_readiness`: reviews triggered with citations, checklist of what's in hand and what's missing, fee estimate, preliminary site plan. |
| **Win jobs** | Homeowner compares builders on trust and price | A branded report the builder shares with the homeowner, with best use of the whole lot and rent scenarios, so the builder looks like the expert. |

### 2.1 Builder flow (v1.1)
1. **Enter addresses.** Either one address (autocomplete, FR-X1) or a batch: paste up to 50 addresses, or upload a CSV with an `address` column.
2. **Pre-check results table** (batch), one row per address:
   - match status;
   - zone;
   - `permit_readiness.status`;
   - units allowed (additional);
   - recommended best-use option;
   - buildable area (sq ft);
   - ledge risk;
   - crane OK;
   - confidence label.

   Rows can be sorted and filtered (for example "hide likely blocked"). Unmatched addresses are listed with EC-6 recovery options.
3. **Open a pre-check report:** the full lot report with answers a–g, map, citations and caveats.
4. **Download the permit-ready packet** (FR-H3), in one download:
   - report PDF;
   - site plan PDF;
   - checklist (PDF + CSV);
   - reviews and fees page.
5. **Share a branded report with the homeowner** (FR-H4):
   - The builder's name, logo and contact go on the cover and in the footer.
   - The disclaimer, citations and confidence are never removed or altered.
   - It is shared as a PDF or print, generated in the browser.

### 2.2 Homeowner flow (v1.1: secondary)
1. Enter an address and see the free summary (answers a–g summaries, confidence, map).
2. The primary call to action is **"Get matched with a builder"** (FR-H5). The secondary one is "Order the reviewed report, $79" (unchanged).
3. The match form asks for email, address, goal and timeline, plus an **explicit, unticked consent box** naming that details go to a builder (FR-X5). The founder makes the match by hand in v1.1.

### 2.3 Other users (v1 table, kept)

| User | Job to be done | What they need from v1 |
|---|---|---|
| **Downsizer** (60+, owner-occupant) | "Help me stay in Portland in a smaller home on my own lot, and let family or a tenant take the main house." | Owner-swap scenario, single-floor ADU size, plain language, large text, printable report to share with family/bank. |
| **Income seeker** | "Tell me if a second unit would pay for itself and how long that takes." | Cost range, long-term/mid-term/voucher rent, payback years, rent-control and STR rules. |
| **Family housing** | "Give an adult child, parent or caregiver a place steps from my door." | Allowed? Where? Cost? (rent scenarios secondary). |
| **Builder / modular dealer** (v1 lead buyer; **v1.1: primary user, see §2.0**) | "Only send me owners whose lot qualifies, who know the likely cost, ledge risk and access, and who have a budget." | Lead fields: lot checked, buildable area, ledge, crane access, budget, timeline, owner-occupant. v1 = manual lead hand-off. v1.1 = homeowner builder-match requests (FR-H5). |
| **Realtor** (v1.1, exploratory) | "Back up 'ADU potential' in a listing." | Same report, framed as "likely allows", with the disclaimer. Not built in v1.1. Discovery Script C only. |
| **Founder / reviewer** | "Review a paid report in under 30 minutes and trust what goes out." | Caveats, warnings, low-confidence flags, data versions, source links in one place. |

---

## 3. Architecture overview (consistent with CONTRACT.md)

```
 data/raw/<source_id>/  ──►  PostGIS (docker-compose, EPSG:26856, US ft)
   parcels, zoning, overlays          │  src/lotcheck/pipeline/
   (shoreland, RP, historic,          │  load + clean + spatial joins per lot
   flood, islands), buildings,        ▼
   SSURGO, streets, permits     per-lot facts (area, frontage, corner, zone, overlays,
                                buildings, depth-to-bedrock, access gaps)
                                      │
 rules/portland-maine-adu-rules.yaml ─┤  src/lotcheck/engine/   (Python rules engine)
                                      │   - eligibility & unit count (a)
                                      │   - buildable-area geometry (b)
 config/cost_assumptions.yaml ────────┤  src/lotcheck/costmodel/ (c, d, e)
                                      ▼
                       web/public/data/lots/<lot_id>.json  (EPSG:4326)
                       web/public/data/address-index.json
                                      │
                                      ▼
                web/  Next.js (static export) + MapLibre (2D lot map) + three.js (3D massing, optional)
                                      │
 validation/  ◄── permit records ─────┘  accuracy report vs. issued ADU permits
```

- **Storage/analysis CRS:** EPSG:26856 (NAD83(HARN) / Maine West, ftUS). All areas in sq ft, distances in ft. **Web output:** EPSG:4326 GeoJSON.
- **Rules engine:** pure Python, deterministic. Inputs = lot facts + YAML rules. Output = the CONTRACT lot report JSON. Every number in `answers` is traceable to a `rule_id` or an `assumption_id`.
- **Cost model:** every line item references named assumptions in `config/cost_assumptions.yaml`, each with `id`, `value`, `unit`, `source`, `source_date`, `quality`. The founder can edit values without code changes.
- **Validation:** `validation/` compares engine output for lots with issued ADU permits (from city permit records) to what was actually permitted and built. See §13.2.
- **Web app:** static Next.js export. No server-side address handling (see NFR-4). MapLibre draws the lot, setbacks, existing buildings, buildable area, overlays. three.js shows an optional 3D massing of a sample ADU inside the buildable area.

### 3.1 Tech stack
| Layer | Choice |
|---|---|
| Spatial DB | PostgreSQL + PostGIS via `docker-compose.yml` |
| Pipeline/engine/cost model | Python (single uv project, package `lotcheck` under `src/`), shapely/GeoPandas or SQL, PyYAML |
| Tests | pytest in `tests/` |
| Web | Next.js (static export), MapLibre GL JS, three.js |

### 3.2 Commands (expected; owned by pipeline and web workstreams, update when they land)
```
docker compose up -d                      # start PostGIS
uv sync                                   # install Python deps
uv run pytest                             # all Python tests (engine, cost model, acceptance)
uv run pytest tests/acceptance -k test_addresses   # acceptance tests over data/test_addresses.csv
uv run python -m lotcheck.pipeline load   # load data/raw into PostGIS
uv run python -m lotcheck.engine export   # write web/public/data/lots/*.json + address-index.json
cd web && npm ci && npm run build && npm run dev
```

### 3.3 Project structure
See CONTRACT.md "Repository layout". This spec adds no new paths except `tests/acceptance/` (acceptance tests in §10, owned by the pipeline + engine workstream).

**(v1.1)**
- The engine adds `answers.best_use` and `answers.permit_readiness`. Both may be null until implemented.
- `src/lotcheck/siteplan/` (CONTRACT) renders `web/public/data/plans/<lot_id>.pdf` from each lot JSON after export.
- The web app adds a builder batch page, packet download and branding (FR-H1–H4). These are client-side only.
- New named assumptions in `config/cost_assumptions.yaml` (requested in `docs/integration-notes.md`):
  - `value_cap_rate`;
  - `permit_duration_*`;
  - `fee_historic_coa`, `fee_shoreland`, `fee_flood_permit`;
  - impact-fee per-unit values (Ch. 14 Tables 15-A/15-B, with yearly adjustment);
  - conversion / attached-ADU cost per sq ft;
  - `planning_ref_principal_footprint_sqft`.

---

## 4. Shared behavior: confidence and citations

### 4.1 Rule confidence (from CONTRACT)
`rule_conf(r)` = primary_text 0.9, statute_extract 0.8, primary_snippet 0.65, secondary 0.5, conflicting 0.35, unverified 0.25.
A rule whose `value` is `null` has `rule_conf = 0` for computing purposes and makes the dependent output **unknown** (see 4.4).

### 4.2 Data-quality factor
Each geospatial input used by an answer has a quality factor `dq ∈ [0, 1]`, set in the pipeline per lot:

| Input | dq = 1.0 | Lower when | Floor |
|---|---|---|---|
| Parcel geometry | Clean polygon, area within 5% of assessor area | Area mismatch 5–15% → 0.8; >15% or multipart → 0.6 | 0.6 |
| Zoning join | Lot ≥ 95% inside one zone | Split-zoned (largest zone < 95%) → 0.7 | 0.7 |
| Overlay join | Lot clearly inside/outside (overlay boundary ≥ 5 ft from lot) | Overlay boundary within 5 ft of lot or crosses it → 0.8 | 0.8 |
| Building footprints | Footprint source date ≤ 5 yrs and count matches assessor | Older or count mismatch → 0.8; no footprints → 0.5 | 0.5 |
| Street/front-line detection | Front line(s) found by rule in §6.2 step 2 | Ambiguous (flag-lot, private way, no abutting street) → 0.6 | 0.6 |
| SSURGO bedrock | Map unit has a depth-to-bedrock value | Value is a component range wider than 40 in → 0.7; "Urban land" / no data → ledge is `unknown` | — |
| Cost/rent assumptions | `quality: quote_or_local_data` 1.0 | `regional_index` 0.8, `national_adjusted` 0.6, `founder_estimate` 0.4 | 0.4 |

The data-quality factor for an answer is the **product** of the `dq` of the inputs it uses (floored at 0.3).

### 4.3 Answer confidence
```
answer_confidence = min(rule_conf(r) for r in limiting_rules) × data_quality_factor
```
- **Limiting rules** = the rules whose values actually determine the result (for example, if the shoreland per-unit area rule caps units at 1, that rule is limiting; a setback that does not change the buildable polygon is not). The engine records which rules were limiting in `citations` (limiting rules first).
- Rounded to 2 decimals. Label: ≥ 0.75 `high`, ≥ 0.5 `medium`, else `low` (CONTRACT).
- **Cost and earnings** confidence = `min(rule_conf of rules used) × mean(dq of assumptions weighted by line-item share of "likely") × geometry dq`.
- **Caps:**
  - Any rule in the result marked `conflicting` → label cannot exceed `low` for that answer, and the conflict is shown in caveats.
  - Any overlay that requires discretionary review (historic CoA, shoreland permit, flood V-zone) → `can_i` label cannot exceed `medium`.
  - Human review (paid report) never changes the computed number. A reviewer may add a caveat or mark a value "verified by reviewer with source X", which is stored in `warnings` and the review log, not by editing confidence.

### 4.4 Unknowns
If a limiting rule is `null` or a required input is missing, the field is `null`, the summary says "We can't tell yet" with the reason, `confidence ≤ 0.25`, label `low`, and the open question appears in caveats. **The engine never substitutes a guessed rule value.** (Planning defaults in `config/` are allowed only where §6.2 explicitly names them, are labelled "planning assumption, not a code rule", and are cited with `verification: unverified`.)

### 4.5 How citations are shown
- Each answer card shows: summary sentence → confidence badge (word + color + numeric on hover/tap, e.g. "Medium confidence (0.62)") → "Why we say this" expandable list.
- Each citation line: `code_section` (e.g., "Portland City Code Ch. 14, Sec. 6.6.2.A") · verification in plain words ("Read in the code text" / "From the state statute" / "From a code excerpt" / "From a secondary source" / "Sources disagree" / "Not yet verified") · link to `source_url` · rule effective date.
- Citations with `verification` of `secondary`, `conflicting` or `unverified` get a visible marker and the sentence "Check this with the city."
- The printable report puts all citations in a numbered "Sources" appendix; answer text references them as [1], [2].
- Disclaimer text (CONTRACT `disclaimer`) appears at the top of the summary, at the bottom of every page/section of the printable report, and next to the order button.

---

## 5. Functional requirements: (a) Can I build?

| ID | Requirement |
|---|---|
| FR-A1 | Given a lot, the engine determines `adu_allowed` (true/false/null), `max_adus` and `max_total_units` from YAML rules for the lot's zone and overlays. |
| FR-A2 | The engine evaluates, in order, and records each step that limits the result: (1) zone permits residential use; (2) principal structure type (single-family, 2-unit, 3-unit, 4+, condo, none/vacant); (3) city ADU count rule (`city_adu_*`); (4) state floors (`state_*`: §4364-B ADU must be allowed on lots with 1–3 unit principal structures; §4364-A per-lot unit floor); (5) island cap (`island_*`); (6) shoreland per-unit lot area and frontage (`shoreland_*`); (7) resource protection; (8) water/sewer availability (islands); (9) nonconforming-lot rule. |
| FR-A3 | When city and state rules differ, the more permissive rule that legally governs is used **and** both are cited, with a caveat naming the difference (e.g., state floor vs. city text). If the YAML `conflicts` section lists a conflict touching a limiting rule, the conflict is shown and the confidence cap in 4.3 applies. |
| FR-A4 | `max_total_units` counts all dwelling units, including ADUs and existing units. The summary states how many *additional* units are possible: `max_total_units − existing_units` (existing units from assessor data; if unknown, say so). |
| FR-A5 | The summary is one plain sentence, e.g. "Yes, your lot likely allows 1–2 ADUs (up to 4 homes in total)." with the confidence label. |
| FR-A6 | Overlays that add review but do not prohibit (historic district, shoreland, flood) appear as `overlays[]` entries with `effect` text and a citation, and as caveats on `can_i`. |
| FR-A7 | "ADUs on your street": the report lists issued ADU permits within the same street segment and within 1,000 ft (count + addresses + permit year, from permit records), or "No ADU permits found nearby in records since <year>". Permit addresses are public records; no owner names are shown. |

## 6. Functional requirements: (b) Where would it go? (buildable area)

### 6.1 Requirements
| ID | Requirement |
|---|---|
| FR-B1 | The engine computes `buildable_area` (GeoJSON MultiPolygon, EPSG:4326 in output) for a **detached ADU** using the algorithm in 6.2, plus `buildable_area_sqft`, `max_adu_footprint_sqft`, `setbacks_ft`, `max_lot_coverage_pct`, `max_height_ft`, `max_adu_size_sqft`. |
| FR-B2 | The map shows: lot line, setback lines (dashed), existing buildings, buildable area (highlighted, the one bright color), overlay areas (hatched), front-yard exclusion zone, and a sample ADU rectangle placed inside the largest buildable component. |
| FR-B3 | Every number shown on the map is also available as text (table) for screen readers and print. |
| FR-B4 | If the buildable area is empty, the report says so, names the constraint(s) that removed the most area, and points to attached/internal ADU as an option to discuss with the city (not designed in v1). |
| FR-B5 | `max_adu_size_sqft` = the ADU floor-area cap from rules (e.g., a fraction of the principal unit's gross floor area, if the YAML says so) — computed from assessor gross floor area; if principal floor area is unknown, null with caveat. |
| FR-B6 | `max_adu_footprint_sqft` = min(area of largest buildable component after the min-width filter; remaining lot-coverage allowance = `max_lot_coverage_pct` × lot area − existing footprints; `max_adu_size_sqft` for a one-story unit). Each term is shown so the user sees which one limits. |

### 6.2 Buildable-area algorithm (normative)
All geometry in EPSG:26856, feet. Rule ids below are examples of the YAML domains; the actual ids come from `rules/portland-maine-adu-rules.yaml`.

1. **Lot polygon `L`.** Clean the parcel (make valid, drop slivers < 1 sq ft, dissolve multipart if parts touch). If the parcel stays multipart with separated parts, use the part containing the principal building and warn.
2. **Classify lot lines.** Split the boundary of `L` into segments. A segment is a **front lot line** if it abuts a public or private street right-of-way (within 3 ft of the ROW polygon, or, if no ROW layer, within (half the mapped street width + 3 ft) of a street centerline). A lot is a **corner lot** (`is_corner`) if its front lot lines touch two or more differently named streets, or one street on two non-collinear sides meeting at < 135°. The **rear lot line** is the segment(s) farthest from and most nearly parallel (within 45°) to the primary front (the front line facing the address street). All other segments are **side lot lines**. On corner lots, the non-primary street lines are fronts if the YAML corner-lot rule says so (`city_zone_corner_front_setback` or equivalent); if that rule is null, apply the **front** setback on all street lines (conservative), add caveat "corner-lot rule not verified", and treat that rule as limiting.
3. **Setback envelope.** For each segment class, take the setback that applies to a *detached accessory structure / detached ADU* in the lot's zone (front, side, rear; with any state rule that setbacks may not be stricter than for a single-family dwelling). Build one-sided buffers inward from each segment by its setback (flat end caps, extended to the lot boundary) and subtract their union from `L`: `E = L − ⋃ buffer(segment_i, setback_i)`.
4. **Existing buildings.** Subtract each existing building footprint buffered by the required building separation (`city_adu_building_separation` or equivalent): `E = E − ⋃ buffer(building_j, sep)`. If the separation rule is null, use the planning default `planning_min_building_separation_ft` from `config/` (labelled as a planning assumption, see §4.4) and cap `where` confidence at `low`. Accessory buildings (sheds, garages) are subtracted with the same separation unless flagged "to be removed/converted" (not in v1 UI).
5. **Front-yard exclusion.** If the YAML rule (e.g., `city_adu_no_front_of_principal`) says a detached ADU may not sit between the principal structure and the front lot line: for each front lot line `F` (all fronts on a corner lot, unless the rule says primary front only), build the region swept by translating the principal building footprint perpendicular to `F` until it meets `F`; take the union with the footprint's own bounding projection onto `F`; subtract from `E`. If the rule is null, do nothing, but draw the exclusion zone as a dashed "may apply" area and add a caveat.
6. **Overlays (where applicable).**
   - Resource Protection zone: subtract the overlay area (`resource_protection_*`).
   - Shoreland zone: subtract the structure setback from the normal high-water line / upland edge of wetland (`shoreland_structure_setback`), buffered from the water/wetland feature, clipped to the lot.
   - Flood: Special Flood Hazard Area (A/AE) is **not subtracted**; it is drawn hatched as "buildable with flood construction requirements" and adds a caveat and a cost line item. Floodway and VE: subtracted if the YAML says new structures are prohibited there; otherwise hatched with a stronger caveat. If the flood rule is null, hatch and caveat.
7. **Minimum usable width.** Remove parts of `E` too narrow to hold a unit: `E = opening(E, w/2)` (negative buffer by w/2 then positive buffer by w/2), where `w = planning_min_adu_width_ft` from `config/` (planning assumption). Drop components with area < the state minimum ADU size (rule, e.g. 190 sq ft) if that rule is present.
8. **Outputs.** `buildable_area = E` (transformed to 4326), `buildable_area_sqft = area(E)`, and the step-by-step area removed per constraint (stored for the "what limited it" explanation and for testing). Zero-area result → `buildable_area: null`, `buildable_area_sqft: 0`.

Height (`max_height_ft`) and lot coverage come straight from zone rules and are shown, not drawn.

## 7. Functional requirements: (c) Ledge risk and (d) Maine-specific cost

| ID | Requirement |
|---|---|
| FR-C1 | Ledge risk uses SSURGO depth to bedrock (lithic/paralithic restrictive layer) for the map unit(s) under the buildable area (area-weighted; use the shallowest component with ≥ 15% share). Output `depth_to_bedrock_in` and `risk`. |
| FR-C2 | Risk thresholds are named assumptions in `config/cost_assumptions.yaml` (e.g., `ledge_high_max_in`, `ledge_moderate_max_in`), tied to the Maine frost-depth foundation depth used by the cost model. Not hard-coded. |
| FR-C3 | Map units with no bedrock data (e.g., "Urban land" complexes common on the peninsula) → `risk: "unknown"`, with text: "Soil maps don't cover your lot well. A test pit or a local builder's knowledge is the best check." Unknown ledge widens the cost range (FR-D3). |
| FR-C4 | Where available, the report adds a neighborhood signal: share of nearby permits/records mentioning blasting or ledge (if the permit data supports it; otherwise omitted, not faked). |
| FR-D1 | Cost model outputs `low`, `likely`, `high` for one detached ADU of a reference size (the smaller of `max_adu_footprint_sqft` and a configurable reference size, e.g. a 1-bedroom), for `build_type` `site_built` and `modular` (report shows the cheaper `likely` as primary, both in the detail table). |
| FR-D2 | Line items, each with `assumption_ids`: design/permits & fees; site work; foundation to Maine frost depth (frost-protected shallow vs. full frost wall, per assumption); ledge allowance (by ledge risk); utilities (sewer/water lateral, or septic + well on islands; electric service upgrade); shell & finishes (per sq ft, Portland-area adjusted); cold-climate heat pump + envelope; fire sprinklers only if the rules require them; crane/delivery (modular); flood construction (if SFHA); contractor-scarcity/market contingency; general contingency. |
| FR-D3 | Ranges widen for uncertainty: `unknown` ledge uses the high-risk allowance for `high` and the moderate for `likely`; island lots add a barge/ferry logistics line item; historic district adds a design-review time/cost line item. |
| FR-D4 | **Access check (`access.crane_ok`, `access.note`):** compute the narrowest clear path from the front lot line to the buildable area (gaps between buildings and lot lines), and the distance from the street edge to the nearest buildable point. `crane_ok = true` if clear path ≥ `access_min_truck_path_ft` **or** buildable area is within `access_max_crane_reach_ft` of the street; `false` if neither; `null` if geometry is ambiguous. The note always says that overhead wires, trees and street width were not checked. Thresholds live in `config/cost_assumptions.yaml`. |
| FR-D5 | Every cost line shows its assumption source and date in the detail view. The cost summary states the year of the costs. |

## 8. Functional requirements: (e) Rent scenarios (rental-strategy guide)

| ID | Requirement |
|---|---|
| FR-E1 | Four scenarios, ids `long_term`, `mid_term`, `voucher`, `owner_swap`, each with `monthly_income`, `annual_net_cash_flow`, `payback_years`, `rules_notes[]`, `citations[]`. |
| FR-E2 | `long_term`: market rent for the ADU's bedroom count and size (assumption `rent_ltr_*`), minus vacancy, operating costs, property-tax increase, insurance, HSO rental registration. `rules_notes` cover rent control (ADU exemption, owner-occupied 2–4 unit exemption, registration duty) with their verification status. |
| FR-E3 | `mid_term`: furnished 30+ day stays (`rent_mtr_*`), with furnishing cost and higher vacancy/turnover. `rules_notes` state that stays of 30+ days are outside the STR ordinance (verification shown) and that rent-control treatment of furnished 30+ day stays is not verified. |
| FR-E4 | `voucher`: Housing Choice Voucher payment standard for the bedroom count (`voucher_payment_standard_*`, source = Portland Housing Authority / MaineHousing / HUD FMR, with date), with inspection and lease-up time assumptions. |
| FR-E5 | `owner_swap`: owner moves into the ADU and rents the main house. Income = main-house market rent (`rent_ltr_*` for the principal unit's bedrooms) − ADU carrying costs; shows avoided costs if relevant. `rules_notes` cover owner-occupancy definitions relevant to rent control and STR, and the fact that state law forbids owner-occupancy requirements for ADUs. Shown first for users who chose "Living in the ADU myself". |
| FR-E6 | STR is **not** a modeled scenario. A "Short-term rentals" note lists the current rules (cap, Peaks Island cap, per-building limit, reported new-ADU exemption) with their verification labels, and says the reported exemption is unverified. |
| FR-E7 | `payback_years = total likely cost ÷ annual_net_cash_flow`; if cash flow ≤ 0, show "Does not pay back from rent alone" instead of a number. Financing (loan payments) is out of scope for v1; the summary says figures are before financing. |
| FR-E8 | Earnings confidence per §4.3; every scenario lists its assumption ids and dates. |

## 8b. Cross-cutting functional requirements
| ID | Requirement |
|---|---|
| FR-X1 | Address search: autocomplete over `address-index.json`, tolerant of "St/Street", unit numbers, case, and missing "Portland". Selecting a result loads `lots/<lot_id>.json`. |
| FR-X2 | Every lot report contains the CONTRACT `disclaimer`, `generated_at` and `data_versions`, and the web/print views show them. |
| FR-X3 | Free summary = the five answer summaries + confidence + map. Paid report = full detail (line items, scenarios, all citations, edge-case notes) + reviewer notes, as a printable page/PDF. |
| FR-X4 | Order and waitlist: the report page links to the external payment link and the waitlist form (email, optional address, intent, timeline), the same fields as `discovery-kit/landing-page.html`. |
| FR-X5 | Lead consent: an owner's details are passed to a builder **only** after the owner ticks an explicit, unticked-by-default consent box naming that the details go to builders/lenders. v1 hand-off is manual by the founder. |
| FR-X6 | Human review checklist (paid report), done by the founder before sending: (1) parcel and zone match the city's map viewer; (2) every limiting rule's citation is opened and read; (3) caveats/warnings each addressed or kept; (4) buildable area looks sane on aerial imagery; (5) cost assumptions are current-year; (6) edge-case flags (§9) handled; (7) refund decision if the lot cannot be answered. Result logged with date and reviewer. **(v1.1)** Also applies to every paid permit packet, plus: (8) the site plan PDF matches the lot JSON; (9) each `reviews_triggered` entry has its citation opened. |

## 8c. Functional requirements: (f) Best use of the whole lot **(v1.1)**

Output: `answers.best_use` per CONTRACT v1.1. Option ids, in fixed display order:

| Option id | Meaning | Units added |
|---|---|---|
| `adu_detached` | One detached ADU in the buildable area (§6.2) | 1 |
| `adu_attached_or_internal` | One ADU as an addition or inside the existing structure | 1 |
| `two_adus` | Two ADUs (any mix of detached / attached / internal), city max 2 per lot | 2 |
| `convert_to_duplex` | Convert the existing single-family principal building to 2 principal units | 1 |
| `second_principal_building` | A new detached principal dwelling (1–2 units) on the lot | 1–2 |
| `max_units` | The most units the rules allow: principal units up to the zone cap (4 mainland, 3 island) plus up to 2 ADUs, minus existing units | `max_total_units − existing_units` |

| ID | Requirement |
|---|---|
| FR-F1 | The engine evaluates **all six options** for every lot and emits each one, including disallowed ones, with `allowed` (true/false/null), `blockers[]` naming the rule or data gap, and `citations` (limiting rules first). |
| FR-F2 | **Zone gate.** If the lot's zone does not permit new 1–4 family dwellings (from rules YAML; today RN-5, RN-6, and B/TOD zones for single-family per the rules report §1.6), then `convert_to_duplex`, `second_principal_building` and `max_units` get `allowed=false`, a blocker citing the zone rule, and **must never be recommended**. ADU options are still evaluated (ADUs are allowed on any lot with a legal residential use, Sec. 6.6.2(A)(1)). Island zones IR-1/IR-2 allow only 1–2 family buildings, so `second_principal_building` is limited to what the island unit cap (3, excl. ADUs) and lot area allow. |
| FR-F3 | **Per-option checks** (all values from the rules YAML; null → `allowed=null` + caveat; never guessed): see the per-option list below this table. |
| FR-F4 | **Money per option** (from `config/cost_assumptions.yaml`; missing assumptions → null + caveat): `est_cost` low/likely/high, `est_monthly_income` (long-term rent scenario for the added units), `annual_net_cash_flow`, `payback_years` (same definitions as FR-E7). **`value_added_estimate`** = (added annual NOI ÷ `value_cap_rate`) − `est_cost`, computed at low/likely/high. Pessimistic means low income with high cost. `value_cap_rate` is a new named assumption. It is a planning figure, labelled "not an appraisal". |
| FR-F5 | **Option confidence** follows §4.3, with these caps: `adu_detached` uncapped. `adu_attached_or_internal`, `two_adus` and `convert_to_duplex` are capped at **0.74 (medium)**, because their layout isn't drawn (the engine applies a stricter 0.5 since the 2026-12-15 audit, because the interior layout is never known from data). `second_principal_building` and `max_units` are capped at **0.49 (low)** unless a footprint check fits all principal setbacks. Any `conflicting` limiting rule caps the option at low. |
| FR-F6 | **Recommendation logic.** Among options with `allowed=true` **and** `confidence ≥ 0.5` (medium or high) **and whose feasibility is confirmed by geometry + rules** (`adu_detached`, and `second_principal_building` / `max_units` when their footprint check passed; **audit 2026-12-15**), `recommended_option_id` is the one with the highest `value_added_estimate.likely`. Layout-dependent options (`adu_attached_or_internal`, `two_adus`, `convert_to_duplex`) are never recommended: each carries the blocker "Interior layout unknown — verify on site visit" and a confidence ≤ 0.5; if one of them would beat the recommendation on value it is named in `site_visit_option_id` and the summary ("Worth checking on the site visit: …"). Ties go to fewer reviews triggered, then to fewer units (simpler). If no option qualifies, `recommended_option_id = null` and the summary says **"Needs info"** and names the missing rule or data that would unlock an option. Options blocked by FR-F2 are never recommended, whatever their value. |
| FR-F7 | `best_use.summary` is one plain sentence naming the recommended option and its likely value added, or "Needs info", plus the count of allowed options. Example: "Best use: a detached ADU (likely adds about $X after cost); 3 of 6 options are allowed." `best_use.confidence` = the recommended option's confidence, or ≤ 0.25 if none. |
| FR-F8 | The UI shows a comparison table of all six options (allowed, units, footprint, likely cost, value added, confidence, blockers) with the recommended option marked in words, not only by color. Disallowed options show their blocker text. |

**FR-F3 per-option checks.** All values come from the rules YAML; a null value gives `allowed=null` plus a caveat and is never guessed.
- `adu_detached`:
  - `can_i.adu_allowed`;
  - a buildable component of at least the state minimum ADU size (190 sq ft);
  - the 2/3 GFA cap;
  - not a cottage-court lot (Sec. 7.4.2(D)(3)).

  `buildable_footprint_sqft` = `where.max_adu_footprint_sqft`.
- `adu_attached_or_internal`:
  - `can_i.adu_allowed`;
  - principal GFA known (2/3 cap);
  - attached ADUs use the principal-dwelling setbacks (§4364-B(4)(B)).

  Not drawn. `buildable_footprint_sqft` is the remaining principal-setback area, or null.
- `two_adus`:
  - city max ADUs ≥ 2;
  - total detached ADU GFA ≤ principal GFA;
  - either two detached footprints fit with the separation rule, or one detached plus one attached/internal.
- `convert_to_duplex`:
  - zone permits 2-family;
  - existing principal is single-family (assessor units = 1);
  - min lot area / lot area per unit for 2 units;
  - flagged as a building-code change of occupancy.
- `second_principal_building`:
  - zone permits the building type;
  - lot area and frontage for the added principal units;
  - principal setbacks and building separation fit a reference footprint (`planning_ref_principal_footprint_sqft`, planning assumption);
  - shoreland per-unit area if in shoreland.
- `max_units`:
  - unit cap from `max_total_units`;
  - existing units;
  - island cap;
  - shoreland per-unit area.

  Count only; no layout.

## 8d. Functional requirements: (g) Permit readiness **(v1.1)**

Output: `answers.permit_readiness` per CONTRACT v1.1. It is computed for the **recommended best-use option**. If there is no recommendation, it is computed for `adu_detached`, and the summary says so.

| ID | Requirement |
|---|---|
| FR-G1 | **Status logic**, evaluated in order: see the list below this table. The summary names the deciding item(s). |
| FR-G2 | **Checklist items** are derived from data and rules, each with `id`, `item`, `status` (have / needed / unknown / blocker), `source` (data / rule / owner / builder), `note` and `citation`. Minimum set: see the item table below this table. Items `needed` from owner or builder are normal and don't stop `ready_to_design`. |
| FR-G3 | **Reviews triggered**: one entry per type that applies, with `why` and `citation`. See the review table below this table. |
| FR-G4 | `planning_board` is **never** emitted for any best-use option (ADUs and structures of ≤ 4 units are exempt under 30-A §4364-A(5-A), LD 2173 / P.L. 2025 c.733; c.385 for ≤ 4 units from 2026-07-01; ADU provision effective 2027-07-01). Instead, checklist item `planning_board_not_required` has `status: have`, `source: rule`, with that citation and the effective-date note. If the rules YAML ever marks this rule `conflicting`, permit_readiness confidence is capped at low. |
| FR-G5 | **Permit path** (`permit_path[]`): ordered steps with `who` and `typical_duration`. Durations are named assumptions (`permit_duration_*`, founder estimates until validated); null → "unknown". Steps: (1) survey and design (builder/designer); (2) historic CoA, if triggered (staff or HPB); (3) shoreland / flood permits, if triggered; (4) building permit application to Permitting & Inspections, with site plan, plans and sewer/water info; (5) review and fees paid; (6) inspections; (7) certificate of occupancy, with water/wastewater proof (§4364-B(7)). |
| FR-G6 | **Fees estimate** (`fees_estimate` low/likely/high + `assumption_ids`): sum of building permit fee (`permit_fee_per_1000` × hard cost + `permit_fixed_fees`), impact fees per added unit (Ch. 14 Tables 15-A/15-B, 2018 base adjusted yearly: parks + transportation, by unit type; wastewater by meter size), connection fees (`impact_and_connection_fees`), and review fees for triggered reviews (`fee_historic_coa`, `fee_shoreland`, `fee_flood_permit`; new assumptions, null until sourced). The summary states the fee year and that the city's current schedule governs. |
| FR-G7 | **Site plan PDF** (`site_plan_pdf`), generated by `src/lotcheck/siteplan/` into `web/public/data/plans/<lot_id>.pdf`. Requirements: see the list below this table. `site_plan_pdf: null` if the lot has no buildable area and no allowed option; the checklist then shows `site_plan_preliminary: blocker`. |
| FR-G8 | `permit_readiness.confidence` = min(confidence of the option evaluated, min rule_conf of rules behind triggered reviews) × data-quality factor (§4.3). Label per CONTRACT. |

**FR-G1 status logic.** Evaluated in this order:
1. **`likely_blocked`** if any of these holds:
   - no best-use option has `allowed=true`;
   - the evaluated option has a checklist item with `status: blocker`. Examples:
     - condo without association approval (EC-5);
     - shoreland per-unit area fails (EC-3);
     - lot not on an accepted street of at least 20 ft where Sec. 6.4.1 requires one.
2. **`needs_info`** if any of these holds:
   - `recommended_option_id` is null;
   - the evaluated option's confidence is < 0.5;
   - any checklist item marked *required to decide* has `status: unknown`. Examples: sewer availability on islands, shoreland per-unit standard. (Principal GFA is **not** one of them since the 2026-12-15 audit decision: it is a `needed` owner/builder item, see AC-38. Street acceptance is `unknown` on every lot today and is likewise not used as a status gap until the data exists.)
3. **`ready_to_design`** otherwise.

**FR-G2 minimum checklist items.**

| Item id | What it covers |
|---|---|
| `zone_confirmed` | data |
| `overlays_checked` | data |
| `buildable_area` | data + rule |
| `principal_gfa` | data gap 6: `needed`, owner/builder measures it; the ADU size cap is an estimate until then (AC-38) |
| `existing_units` | assessor |
| `street_access` | Sec. 6.4.1, accepted street ≥ 20 ft; data gap 4 → often `unknown` |
| `sewer_available` | city sewer-access parcels layer; islands EC-1 |
| `water_service` | |
| `ledge` | SSURGO; `unknown` → "test pit advised" |
| `crane_access` | FR-D4 |
| `boundary_survey` | `needed`, builder |
| `site_plan_preliminary` | `have` once the PDF exists |
| `floor_plans_elevations` | `needed`, builder/designer |
| `owner_authorization` | `needed`, owner |
| `historic_coa_application` | if triggered |
| `shoreland_permit` | if triggered |
| `flood_permit_and_elevation_certificate` | if triggered |
| `condo_association_approval` | if condo; `blocker` until given |
| `planning_board_not_required` | FR-G4 |

**FR-G3 reviews triggered.**

| Type | Triggered when | Detail and citation |
|---|---|---|
| `historic_coa` | Lot in a local historic district and the option involves new construction or exterior work visible from a public way | Staff review for ≤ 500 sq ft and Historic Preservation Board above that (Ch. 14 Sec. 16.5.1, Table 16-A). Internal ADUs with no visible exterior change are exempt; note it. |
| `shoreland` | Lot intersects the shoreland overlay | 75 ft structure setback, 20% non-vegetated cap (Sec. 11.4.1); per-unit area (conflicting rule → caveat). |
| `flood` | The option's footprint or buildable area intersects the SFHA | Flood Hazard Development Permit; lowest floor 2 ft above BFE; VE rules (Sec. 12.4). |
| `site_plan` | Only if the rules YAML defines a site-plan-review threshold the option meets | Null threshold → not emitted, with a caveat "site plan review threshold not verified". |
| `sewer_connection` | Every option that adds a dwelling unit on a sewered lot | New or upsized lateral and wastewater impact fee (P&I ADU handout; Table 15-B). On unsewered island lots: septic site evaluation instead (EC-1). |
| `sprinkler` | Only when the option creates a structure containing **more than 2 dwelling units** (25 M.R.S. §2463-B as amended 2025-09-24) | Examples: attached/internal ADU in an existing 2-family; `convert_to_duplex` plus an internal ADU; `max_units`. A detached 1-unit ADU does **not** trigger it. The 2025 city FAQ ("may require") is superseded per rules conflict 7. |

**FR-G7 site plan PDF requirements.**
- Vector PDF, letter or tabloid, at a stated scale (1" = 10/20/30 ft chosen to fit) with a scale bar and a north arrow.
- Shows:
  - lot lines with bearings-free dimensions in feet (EPSG:26856);
  - abutting street names;
  - existing building footprints;
  - setback lines with values and rule ids;
  - buildable area;
  - the proposed footprint of the evaluated option, with distances to lot lines and buildings;
  - overlays hatched (shoreland, SFHA, historic boundary);
  - the crane / truck path, if computed.
- A title block with:
  - address and parcel id (verbatim, including the double space);
  - zone;
  - lot area;
  - `data_versions` and `generated_at`;
  - "Prepared by Lot Check Portland";
  - an optional builder name (FR-H4).
- Every sheet carries **"PRELIMINARY — NOT FOR CONSTRUCTION — verify with a survey and Portland Permitting & Inspections"**.
- No surveyor or engineer stamp, and no "approved" language (NFR-6).

## 8e. Functional requirements: builder flow and homeowner match **(v1.1)**

| ID | Requirement |
|---|---|
| FR-H1 | **Batch input:** paste up to 50 addresses (one per line) or upload a CSV with an `address` column; matching runs in the browser against `address-index.json` (NFR-4: no address leaves the browser). Each row shows matched / not found / several parcels (EC-6, EC-11). |
| FR-H2 | **Results table:** one row per matched address with the columns in §2.1 step 2; sortable; filter by `permit_readiness.status`; export as CSV (generated client-side). |
| FR-H3 | **Packet download:** one action produces the permit-ready packet for a lot: report PDF (answers a–g, citations appendix), `site_plan_pdf`, checklist as PDF and CSV, reviews and fees page. If `site_plan_pdf` is null, the packet is still produced and says why the site plan is missing. Paid packets are released after FR-X6 review (founder emails them in v1.1). |
| FR-H4 | **Branded report:** the builder enters company name, contact and an optional logo (stored only in the browser's local storage). The printable report and packet show them on the cover and footer as "Prepared for you by <builder>, using Lot Check Portland". Disclaimer, confidence and citations cannot be removed. Branding never changes numbers. |
| FR-H5 | **Homeowner "Get matched with a builder":** the primary CTA on the homeowner report. Form fields: email, address (prefilled), goal, timeline, budget range, owner-occupant (yes/no), and an unticked consent box (FR-X5). Submissions go to the same form store as the waitlist. The founder makes matches by hand. No automated routing. |
| FR-H6 | **Usage counting (for pricing tests):** count pre-checks and packet downloads per builder by a builder code entered on the page (no accounts), using cookie-less events that contain no address or lot_id (NFR-4). |

---

## 9. Edge cases (required behavior)

| ID | Case | Detection | Required behavior |
|---|---|---|---|
| EC-1 | **Island lot without public sewer** | Lot in `island` overlay; sewer service layer absent at lot (or unknown) | `can_i` caveat: subsurface wastewater (septic) design and site evaluation needed; island unit cap applied from `island_*` rules; IR zone lot-area rules applied; cost adds septic (and well if no public water) and barge/ferry logistics; `can_i` label ≤ medium. If sewer status unknown → say so and treat as "may need septic". |
| EC-2 | **Historic district** | Lot intersects a local historic district layer | `overlays[]` entry type `historic` with effect "Certificate of Appropriateness required for a detached ADU or exterior changes visible from a public way"; caveat on `can_i` and `where`; cost adds design-review line item; `can_i` label ≤ medium. Does **not** set `adu_allowed=false`. |
| EC-3 | **Shoreland lot (lot area per unit)** | Lot intersects shoreland or resource-protection overlay | Unit count additionally limited by shoreland per-unit lot area and shore frontage, counting only lot area inside the shoreland zone (rules `shoreland_*`); if that leaves room for only the existing unit(s), `adu_allowed=false` unless a rule exempts ADUs, and the summary explains the state rule that ADUs cannot be categorically banned but must meet shoreland rules. Shoreland structure setback subtracted (§6.2 step 6). If shoreland values are null → `adu_allowed=null`, "can't tell yet". |
| EC-4 | **Nonconforming lot** (area, frontage or setback below zone minimum) | Lot area / frontage below zone minimum, or existing building inside setbacks | Flag `nonconforming` in warnings; apply the state rule that an ADU is allowed on a nonconforming lot if it does not increase the nonconformity; buildable area still computed normally (a new ADU must meet setbacks); caveat that the city decides. |
| EC-5 | **Condo / multi-unit building** | Assessor shows condo association or 4+ units; multiple owner records per parcel | Condo: summary "This lot is a condominium. Adding a unit needs the association's approval and changes to the condo declaration"; `adu_allowed=null`, no buildable area or cost shown in free summary; paid report not offered (refund rule). 4+ units: report state/city rules on ADUs for that structure type; if not covered by rules → null with caveat. 2–3 units: normal flow (state law covers ADUs on 2–3 unit lots). |
| EC-6 | **Address not found** | No match in `address-index.json` | Show "We couldn't find that address in Portland, Maine." Offer: check spelling, try without unit number, pick from map (click a parcel), or join the waitlist to be told when it's covered. Addresses outside Portland → "Lot Check covers Portland, Maine only for now." No error stack, no blank page. |
| EC-7 | **Parcel with multiple buildings** | ≥ 2 building footprints on the lot | All footprints subtracted with separation (§6.2 step 4). Principal building = the largest footprint unless assessor data says otherwise; the choice is stated in caveats. Existing detached units count toward `max_total_units` if assessor unit count shows them. Warn "We assumed the largest building is your main house." |
| EC-8 | **Split-zoned lot** | Largest zone covers < 95% of the lot | Use the zone covering the most area, list the other, apply dq 0.7, caveat. |
| EC-9 | **Vacant lot** | No building footprint, 0 units | `can_i` reports total units allowed; ADU-specific answers note that an ADU is accessory to a principal dwelling; buildable area computed for the principal-building setbacks with a caveat. |
| EC-10 | **Flood zone** | Lot intersects SFHA | §6.2 step 6; overlay entry with FIRM zone; cost adds flood construction line item (elevation/V-zone certificate where VE). |
| EC-11 | **Address maps to several parcels / several addresses to one parcel** | Index duplicates | Show a chooser listing parcels with their area; one report per `lot_id`. |

---

## 10. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 Mobile | Works on 360 px wide screens. Answer cards stack; map is at least 60% of viewport height on mobile; no horizontal scroll. Primary flow usable with one thumb. |
| NFR-2 Accessibility | WCAG 2.2 AA: text contrast ≥ 4.5:1, UI/graphics ≥ 3:1; all functions keyboard-operable with visible focus; the map has a text equivalent (table of dimensions, setbacks, areas, overlays); confidence is never color-only (word + number); `prefers-reduced-motion` respected (no animation, 3D view off by default); base font ≥ 18 px (landing page uses 19 px for older readers); form fields have labels and error text. |
| NFR-3 Performance | On a mid-range phone over simulated 4G: LCP ≤ 2.5 s, CLS < 0.1, INP < 200 ms. Address autocomplete responds in < 100 ms after the index loads; `address-index.json` ≤ 500 KB gzipped (shard by first character if larger). Per-lot JSON ≤ 150 KB. three.js is lazy-loaded only when the 3D view is opened. |
| NFR-4 Privacy | Address lookup runs in the browser; the address text is not sent to our server or analytics. Analytics (if any) are cookie-less and record only `lot_id`-free events (e.g., "report viewed", "order clicked"). Emails and addresses from waitlist/order forms are stored in one access-controlled store, used only for the report and follow-up, never sold, and passed to builders only with FR-X5 consent. Deletion on request within 30 days. Paid reports are sent only to the purchaser's email. |
| NFR-5 Reproducibility | Same inputs (data versions + rules YAML + assumptions) → byte-identical lot JSON except `generated_at`. |
| NFR-6 Liability language | No answer uses "guaranteed", "approved", "you can build" without "likely"/"estimate". Every view shows the disclaimer (FR-X2). |
| NFR-7 Freshness | `data_versions` and the rules YAML `meta` date shown in the report footer. A report older than 90 days is regenerated before a paid report is sent. |

---

## 11. Acceptance criteria (Given / When / Then)

Tests live in `tests/acceptance/` (engine) and web e2e tests in `web/`. Each AC maps to requirement IDs.

| AC | Given / When / Then | Maps to |
|---|---|---|
| AC-01 | **Given** any lot in the export, **when** its JSON is validated against the CONTRACT schema, **then** it validates, and every answer has `confidence` in [0,1], a `confidence_label` matching the thresholds, and ≥ 1 citation (or `confidence ≤ 0.25` with a caveat explaining missing rules). | FR-X2, §4 |
| AC-02 | **Given** a rules YAML in which a limiting rule is `verification: secondary` and data quality is 1.0, **when** the engine runs, **then** that answer's confidence equals 0.50 and its label is `medium`. | §4.3 |
| AC-03 | **Given** a rules YAML where a limiting rule's `value` is null, **when** the engine runs, **then** the dependent field is null, `confidence ≤ 0.25`, label `low`, and a caveat names the rule id. No number is substituted. | §4.4 |
| AC-04 | **Given** a limiting rule listed in YAML `conflicts`, **when** the engine runs, **then** the answer's label is `low` and the caveat names both conflicting values. | FR-A3, §4.3 |
| AC-05 | **Given** a typical single-family lot in a mainland RN zone with public sewer and no overlays, **when** the engine runs, **then** `adu_allowed=true`, `max_adus ≥ 1`, `max_total_units ≥` the state floor in YAML, and citations include both the city ADU rule and the state rule. | FR-A1–A4 |
| AC-06 | **Given** a synthetic 100 × 100 ft square lot with one front line, front/side/rear accessory setbacks f/s/r and no buildings, **when** the buildable area is computed, **then** its area equals (100 − f − r) × (100 − 2s) ± 1 sq ft. | FR-B1, §6.2 step 3 |
| AC-07 | **Given** a synthetic corner lot (two street frontages) and a corner-lot rule requiring front setbacks on both streets, **when** computed, **then** both street lines are buffered by the front setback; **and given** the corner rule is null, **then** the same geometry results and a caveat "corner-lot rule not verified" is present. | §6.2 step 2 |
| AC-08 | **Given** a lot with a principal building and a rule forbidding ADUs between the principal structure and the front line, **when** computed, **then** no part of the buildable area intersects the swept region from the building to each front line. | §6.2 step 5 |
| AC-09 | **Given** existing buildings and a separation value S, **when** computed, **then** the minimum distance from the buildable area to any existing footprint is ≥ S − 0.5 ft. | §6.2 step 4, EC-7 |
| AC-10 | **Given** a lot where constraints remove all area, **when** computed, **then** `buildable_area=null`, `buildable_area_sqft=0`, and the summary names the largest constraint and mentions attached/internal options. | FR-B4 |
| AC-11 | **Given** any computed lot, **then** `max_adu_footprint_sqft ≤ min(buildable_area_sqft, coverage allowance, max_adu_size_sqft where not null)`. | FR-B6 |
| AC-12 | **Given** a lot whose SSURGO map unit has no bedrock data, **then** `ledge.risk="unknown"` and the cost `high` uses the high-risk ledge allowance. **Given** depth below the configured high threshold, **then** `risk="high"`. | FR-C1–C3, FR-D3 |
| AC-13 | **Given** any lot with a cost answer, **then** `low ≤ likely ≤ high`, every line item has ≥ 1 assumption id that exists in `config/cost_assumptions.yaml`, and the line items sum to the totals ± $1. | FR-D1, FR-D2, FR-D5 |
| AC-14 | **Given** a lot whose narrowest side-yard path is below the truck threshold and whose buildable area is beyond crane reach, **then** `crane_ok=false` and the note says so; the note always mentions wires/trees were not checked. | FR-D4 |
| AC-15 | **Given** any lot with an earnings answer, **then** exactly the four scenario ids are present, each with ≥ 1 rules note and citation; when cash flow ≤ 0, payback is null and the text says it does not pay back from rent alone. | FR-E1–E7 |
| AC-16 | **Given** any lot, **then** no earnings scenario has id `str`, and the STR note lists each STR rule with its verification label. | FR-E6 |
| AC-17 | **Given** an island lot without public sewer, **then** `overlays` includes type `island`, caveats mention septic/site evaluation, cost includes a septic line item, and `can_i` label is not `high`. | EC-1 |
| AC-18 | **Given** a lot in a historic district, **then** `overlays` includes type `historic` whose effect mentions a Certificate of Appropriateness, `adu_allowed` is not set false by that overlay, and `can_i` label is not `high`. | EC-2, FR-A6 |
| AC-19 | **Given** a shoreland lot whose shoreland-zone area is below two times the per-unit area rule, **then** `adu_allowed=false` (unless a rule exempts ADUs), the shoreland rule is the first citation, and the summary explains why. | EC-3 |
| AC-20 | **Given** a lot below the zone minimum lot area, **then** warnings include "nonconforming" and the state nonconforming-lot rule is cited. | EC-4 |
| AC-21 | **Given** a condominium parcel, **then** `adu_allowed=null`, the summary mentions the association, and the order button is hidden for that lot. | EC-5 |
| AC-22 | **Given** a user types an address not in the index, **when** they submit, **then** the "couldn't find" message and the three recovery options are shown, with no console error. | EC-6 |
| AC-23 | **Given** a lot with two or more buildings, **then** every footprint is subtracted and a caveat states which one was treated as principal. | EC-7 |
| AC-24 | **Given** the report page on a 360 px viewport, **when** audited with axe-core, **then** there are 0 serious/critical violations, no horizontal scroll, and the map's text table is reachable by keyboard. | NFR-1, NFR-2, FR-B3 |
| AC-25 | **Given** a Lighthouse mobile run on a deployed report page, **then** LCP ≤ 2.5 s and CLS < 0.1; `address-index.json` ≤ 500 KB gzipped. | NFR-3 |
| AC-26 | **Given** a user searches an address and opens a report, **when** network requests are inspected, **then** no request contains the address text (only static asset and `lots/<lot_id>.json` requests). | NFR-4 |
| AC-27 | **Given** the export is run twice on the same inputs, **then** outputs are identical except `generated_at`. | NFR-5 |
| AC-28 | **Given** any rendered report (web and print), **then** the disclaimer text appears in the summary and on every printed page, and no answer text contains "guaranteed" or "approved". | FR-X2, NFR-6 |
| AC-29 | **Given** the waitlist/order form, **then** the builder-consent box is unticked by default and leads without consent are not exported to the builder lead sheet. | FR-X5, NFR-4 |
| AC-30 | **Given** each row of `data/test_addresses.csv`, **when** the engine runs, **then** the category expectations in §12 hold. | §12 |
| AC-31 | **Given** the permit-record validation set, **then** the targets in §13.2 are met or the gap is reported in `validation/` with reasons. | §13.2 |

### 11.1 v1.1 acceptance criteria: best use, permit readiness, builder flow **(v1.1)**

| AC | Given / When / Then | Maps to |
|---|---|---|
| AC-32 | **Given** any exported lot, **when** `best_use` is not null, **then** it lists exactly the six option ids in the fixed order, each with `allowed`, `units_added`, `confidence`, `confidence_label`, ≥ 1 citation, and `blockers` non-empty whenever `allowed` is false or null. | FR-F1 |
| AC-33 | **Given** a lot in a zone where the rules YAML says new 1–4 family dwellings are not permitted (e.g., RN-5 or RN-6), **when** the engine runs, **then** `convert_to_duplex`, `second_principal_building` and `max_units` have `allowed=false` with a blocker citing the zone rule, and `recommended_option_id` is not any of them. | FR-F2, FR-F6 |
| AC-34 | **Given** a lot with two allowed options of confidence ≥ 0.5 whose `value_added_estimate.likely` values are A > B, **when** the engine runs, **then** `recommended_option_id` is option A. **Given** the higher-value option has confidence 0.49, **then** the lower-value option with confidence ≥ 0.5 is recommended instead. | FR-F6 |
| AC-35 | **Given** a lot where no option has `allowed=true` with confidence ≥ 0.5, **when** the engine runs, **then** `recommended_option_id=null`, `best_use.summary` contains "Needs info", names at least one missing rule or input, and `permit_readiness.status` is `needs_info` or `likely_blocked`. | FR-F6, FR-G1 |
| AC-36 | **Given** any option, **then** `value_added_estimate.low ≤ likely ≤ high`, `est_cost.low ≤ likely ≤ high`, and `value_added_estimate.likely` equals (12 × likely added NOI per month ÷ `value_cap_rate`) − `est_cost.likely` within $1, or null with a caveat if any input is null. | FR-F4 |
| AC-37 | **Given** options other than `adu_detached`, **then** `adu_attached_or_internal`, `two_adus` and `convert_to_duplex` have confidence ≤ 0.74, and `second_principal_building` and `max_units` ≤ 0.49 unless a footprint check passed (recorded in caveats). | FR-F5 |
| AC-38 | **Given** a lot with a recommended option, confidence ≥ 0.5, no checklist `blocker` and no required `unknown` item, **then** `permit_readiness.status = "ready_to_design"`. **(v1.1 audit decision, 2026-12-15)** Principal GFA is never in our data, so it does **not** change the status: the `principal_gfa` checklist item has `status: "needed"` with `source` owner/builder, and `where.max_adu_size_sqft` is shown as an estimate (`max_adu_size_is_estimate: true`, caveat) or null. **Given** a condo without association approval, **then** status is `likely_blocked`. | FR-G1, FR-G2, EC-5 |
| AC-39 | **Given** a lot in a historic district and an option with visible exterior work, **then** `reviews_triggered` contains `historic_coa` with a Sec. 16.5.1 / Table 16-A citation and the `why` says staff (≤ 500 sq ft) or Board (> 500 sq ft) by the option's size; **given** `adu_attached_or_internal` with no exterior change, **then** the note says the work may be exempt. | FR-G3, EC-2 |
| AC-40 | **Given** a shoreland lot, **then** `reviews_triggered` contains `shoreland`; **given** a lot whose evaluated footprint touches the SFHA, **then** it contains `flood` with the Sec. 12.4 citation. | FR-G3, EC-3, EC-10 |
| AC-41 | **Given** a detached 1-unit ADU on a single-family lot, **then** `sprinkler` is **not** in `reviews_triggered`; **given** an option that makes a structure with 3+ dwelling units (e.g., internal ADU in an existing two-family), **then** `sprinkler` is present with the 25 M.R.S. §2463-B citation. | FR-G3 |
| AC-42 | **Given** any lot and any option, **then** `reviews_triggered` never contains `planning_board`, and the checklist contains `planning_board_not_required` with the §4364-A(5-A) citation. | FR-G4 |
| AC-43 | **Given** any option that adds a unit on a sewered lot, **then** `sewer_connection` is triggered; **given** an island lot with unknown sewer status, **then** checklist `sewer_available` is `unknown` and status is `needs_info`. | FR-G3, EC-1 |
| AC-44 | **Given** any lot with `fees_estimate`, **then** `low ≤ likely ≤ high`, every `assumption_id` exists in `config/cost_assumptions.yaml`, and the summary states the fee year. | FR-G6 |
| AC-45 | **Given** a lot with `site_plan_pdf` not null, **when** the PDF is opened, **then** the file exists at `web/public/data/plans/<lot_id>.pdf`, every page contains "PRELIMINARY — NOT FOR CONSTRUCTION — verify with a survey and Portland Permitting & Inspections", the title block shows the parcel id verbatim and `generated_at`, and a scale bar and north arrow are present. | FR-G7 |
| AC-46 | **Given** a batch of 10 pasted addresses including 1 unknown and 1 that maps to two parcels, **when** the builder runs the batch, **then** the table shows 8 matched rows with status, the unknown row shows the EC-6 options, the multi-parcel row offers a chooser, and no network request contains any address text. | FR-H1, FR-H2, NFR-4 |
| AC-47 | **Given** a builder has entered branding, **when** a branded report is printed, **then** the builder name appears on the cover and every page footer, and the disclaimer, confidence labels and citations are identical to the unbranded report. | FR-H4, FR-X2 |
| AC-48 | **Given** the homeowner report, **then** "Get matched with a builder" is the first call to action, the consent box is unticked by default, and a submission without consent is stored as "no builder contact". | FR-H5, FR-X5 |
| AC-49 | **Given** any lot report or packet text, **then** it contains no "approved" or "guaranteed"; every use of "permit-ready" is in the title "Permit-ready packet (preliminary)"; and "stamped" appears only in the negative disclaimer ("not stamped drawings"). | NFR-6, §14 |

---

## 12. Test addresses **(v1.1: rows filled from `data/test_addresses.csv`)**

The addresses below come from **`data/test_addresses.csv`**, selected by the Data sources workstream on 2026-12-14. The facts in the table were measured from data: lot area from geometry in EPSG:26856, plus the assessor fields and overlay joins. This spec does not invent addresses. If the CSV changes, the CSV wins, and the engine acceptance test (AC-30) reads it directly.

| # | Category | Address · parcel id · zone | Lot facts (from CSV) | v1 expectations (engine must output / flag) | v1.1 expectations (best_use / permit_readiness) |
|---|---|---|---|---|---|
| T01 | Typical residential zone #1 | 46 Birchvale Dr · `272  O006001` · RN-1 | 10,397 sq ft; single family, 1 unit, built 1975; no historic/shoreland/flood | `adu_allowed=true`; `max_adus` and `max_total_units` from YAML for RN-1; non-empty buildable area; no overlays; ledge value or `unknown`; all four scenarios; zone citation. | All six options evaluated. `adu_detached` allowed. RN-1 permits 1–4 family, so conversion and second-building options are evaluated, not blocked by FR-F2. Reviews: `sewer_connection` only. No historic, shoreland, flood or sprinkler. Status `ready_to_design` (principal GFA is a `needed` checklist item, not a status gap: AC-38 v1.1 decision). |
| T02 | Typical residential zone #2 | 83 Columbia Rd · `181  F004001` · RN-3 | 5,404 sq ft; single family, built 1926; no overlays | As T1, with RN-3 setbacks/height/coverage where YAML differs; citations reference `city_zone_*` for RN-3. | `adu_detached` uses RN-3 small-accessory setbacks (5 rear / 3 side). `second_principal_building` is likely not allowed or low confidence (small lot, principal setbacks). Reviews: `sewer_connection`. |
| T03 | Corner lot | 37 Berkshire Rd · `425  G009001` · RN-3 | 7,638 sq ft; corner of Berkshire Rd and St Jude St | `is_corner=true`; ≥ 2 front lot lines; front setback per corner rule, or conservative with the "corner-lot rule not verified" caveat; front-yard exclusion considered on each front. | The site plan PDF labels both streets and shows the corner-side setback. If the corner rule is conflicting or unverified, `adu_detached` confidence is ≤ medium and the reason appears in caveats. |
| T04 | Historic district | 29 Bowdoin St · `069  C012001` · RN-2 | 8,872 sq ft; West End historic district; built 1906 | `overlays` includes `historic` with Certificate of Appropriateness effect and citation; `adu_allowed` not false due to the overlay; `can_i` ≤ medium; design-review cost item. | `reviews_triggered` has `historic_coa` for `adu_detached`: staff for ≤ 500 sq ft, Board above (AC-39). `adu_attached_or_internal` notes a possible exemption for non-visible interior work. The checklist has `historic_coa_application: needed`. |
| T05 | Shoreland | 3 Helene St · `433  D001001` · RN-3 | 6,450 sq ft; shoreland overlay covers 100% | `overlays` includes `shoreland`; per-unit lot area / frontage check on the shoreland portion; shoreland setback subtracted; null values → `adu_allowed=null`, "can't tell yet". | `shoreland` review triggered. The per-unit shoreland rule is `conflicting` (rules conflict 3), so options that add units are capped at low. Expected: `recommended_option_id=null`, summary "Needs info", status `needs_info` (AC-35). |
| T06 | Small peninsula lot (< 3,000 sq ft) | 16 Ponce St · `017  G040001` · RN-4 | 966 sq ft (below the RN-4 2,000 sq ft minimum) | `area_sqft < 3000`; nonconforming warning (EC-4); buildable area small or null with the limiting constraint named; ledge likely `unknown`; access likely `crane_ok=false` or null. | `adu_detached` likely not allowed (no 190 sq ft component). `convert_to_duplex`, `second_principal_building` and `max_units` blocked by lot area. `adu_attached_or_internal` may be allowed if GFA is known. Status `needs_info` or `likely_blocked`; never `ready_to_design` with an option whose footprint is null. |
| T07 | Large lot (> 15,000 sq ft) | 1563 Westbrook St · `256  B005001` · RN-1 | 19,099 sq ft; single family, built 1950; no overlays | `area_sqft > 15000`; large buildable area; `max_adu_footprint_sqft` limited by size cap or coverage, not geometry; `crane_ok=true` unless geometry blocks. | `two_adus` and `second_principal_building` evaluated with footprint checks. The recommendation follows FR-F6 value ranking. Detached-only options don't trigger `sprinkler`. Status `ready_to_design` (GFA `needed` from owner/builder; AC-38). |
| T08 | Existing 2–3 unit building | 46 Carriage Ln · `342  A031001` · RN-3 | 17,634 sq ft; two family (2 units), built 2005 | Existing units counted; additional = `max_total_units − existing`; state ADU rule for 2–3 unit structures cited; rent-control notes mention the owner-occupied 2–4 unit exemption. | `convert_to_duplex` is `allowed=false` (already 2 units), with a blocker. `adu_attached_or_internal` in the existing two-family would make a 3-unit structure, so `sprinkler` is triggered (AC-41). `max_units` = 4 + 2 ADUs − 2 existing, count only. |
| T09 | Flood zone (partial) + shoreland | 16 Levia St · `263  D001001` · RN-1 | 21,385 sq ft; 13% SFHA (AE); 25% shoreland; built 1900 | `overlays` includes `flood` with FIRM zone; SFHA hatched, not subtracted; flood cost item; caveat. | `flood` review triggered only if the evaluated footprint touches the SFHA (otherwise a caveat). `shoreland` is triggered. The site plan PDF hatches both. Option placement should prefer the non-SFHA part of the lot. |
| T10 | Peaks Island | 13 Elizabeth St · `087  Z024001` · IR-2 | 5,600 sq ft; Peaks Island; outside shoreland and SFHA; built 1901 | `overlays` includes `island`; island unit cap from `island_*`; IR-2 lot rules (small island lot); sewer/water status (EC-1); barge/ferry cost; STR note mentions the Peaks NOO cap; `can_i` ≤ medium. | IR-2 allows only 1–2 family, so `second_principal_building` and `max_units` are limited by the island cap and IR-2 lot area. Checklist `sewer_available` is `unknown` unless the sewer-access layer covers it, giving status `needs_info` (AC-43). |

Every test address must also satisfy AC-01, AC-13, AC-15 and AC-28.

---

## 13. Success metrics

### 13.1 Business (go/no-go, 4 weeks from first interview) **(v1.1 rewritten)**
**GO targets (both required; tracked in `discovery-kit/go-no-go-tracker.xlsx`, Go-No-Go tab):**

| Metric | Target | Source |
|---|---|---|
| Builders / modular dealers / design-build firms committing **in writing** to pay per pre-check or by subscription | **≥ 3** | Email "yes" logged on the Builders tab (Willing to pay us? = Yes, Commitment type = Pre-checks / Subscription / both) |
| Builders who **used a sample permit packet on a real job** (live bid, estimate or permit application) | **≥ 2** | Builders tab: Used packet on a real job? = Yes + job reference |

**Supporting metrics (no GO effect):**

| Metric | Target / use | Source |
|---|---|---|
| Builder interviews | ≥ 10 (incl. ≥ 2 modular/prefab, ≥ 2 design-build) | Tracker |
| Sample permit packets sent | ≥ 4 | Tracker |
| Committed price per pre-check / subscription | Compare with hypotheses ($15–$49; $99–$299/mo); packet $199–$399 | Tracker averages |
| Dead site visits per month × hours per visit (builder estimates) | Sizes the pain; used for pricing anchor | Tracker |
| Free trial pre-checks delivered | Tracked (5 per builder) | Tracker / FR-H6 |
| Builder page → trial signup rate | Tracked; benchmark for week 5 | Funnel tab |
| Homeowners paying $79 (not refunded) | ≥ 3 (supporting only, was a v1 GO target) | Payment records |
| Homeowners requesting a builder match (with consent) | Tracked | Match form |
| Homeowners who already used the Maine ADU Guide | Tracked (how commoditized "can I build?" is) | Homeowners tab |
| Packet delivery time (paid) | ≤ 5 business days, 100% | Review log |
| Refunds because "we couldn't answer your lot" | ≤ 1 of first 5 | Review log |

**Product usage metrics (once builders use it):**
- median time from address to pre-check result < 1 minute;
- share of pre-checks with status `needs_info` (target: falling week over week as rules and data gaps close);
- builder agreement with the recommended best-use option (asked after each packet; target ≥ 70% "reasonable");
- permit surprises reported by builders after using a packet (target: 0 reviews missed that the packet said were not triggered).

### 13.2 Product accuracy (validation against permit records, `validation/`)
| Metric | Target for v1 |
|---|---|
| Lots with an issued detached-ADU permit where the engine says `adu_allowed=true` | ≥ 90% |
| Of those, the built ADU footprint (from building footprints/permit site plan) lies ≥ 80% inside the engine's buildable area | ≥ 75% of lots |
| Test addresses passing all §12 expectations | 10 / 10 |
| Limiting rules with `verification` ≥ `primary_snippet` before paid reports go out | ≥ 80% of rules used in limiting positions (otherwise the report labels say so) |
| **(v1.1)** For issued ADU permits, the reviews the permit record shows (historic CoA, shoreland, flood) vs. `reviews_triggered` | 0 missed reviews; false positives reported |
| **(v1.1)** For issued permits with fee records, actual fees within `fees_estimate` low–high | ≥ 70% of lots |
| **(v1.1)** Accuracy published on the builder page and report footer | Updated with each validation run |

---

## 14. Out of scope for v1 (and v1.1)

**(v1.1) Explicitly out of scope for the builder product:**
- **Stamped drawings** or any architect/engineer seal; construction drawings, floor plans or elevations.
- **Structural design**, energy code compliance (beyond cost assumptions), or septic design.
- **Submitting permits on behalf of anyone** (owner or builder), or communicating with the city for them; filling in city forms on their behalf.
- **Payments in the app**, accounts, logins and builder billing (external payment links or invoices only); automated builder subscriptions.
- A **boundary survey** or any statement that lot lines are exact (the site plan is preliminary).
- Laying out or costing `second_principal_building` and `max_units` beyond a count and a reference-footprint check; LD 2003 / §4364 affordable density bonus projects.
- Automated homeowner-to-builder routing, bidding or builder ratings (matches are made by hand).
- Realtor "ADU potential" listing reports (discovery only, Script C).

**Unchanged from v1:**
- Towns other than Portland, Maine (including South Portland, Westbrook, Falmouth).
- Attached or internal ADU **layouts** and garage conversions: evaluated as `best_use` options (count, cap checks, rough cost) but not drawn.
- Short-term rental income modeling (rules notes only).
- Financing/loan modeling, tax advice, appraisal (the `value_added_estimate` is a planning figure, not an appraisal).
- Overhead wire, tree, slope/grading, and street-width analysis (access check is geometric only).
- Utility capacity checks with Portland Water District; soils testing.
- Legal advice or determinations; any statement that a project "will be approved".
- Real-time data (all data is pre-computed with stated data versions).

---

## 15. Boundaries (for implementing agents)

- **Always:** read rule values from the YAML and cost/rent values from `config/cost_assumptions.yaml`; carry citations and assumption ids through to the JSON; return null + caveat for unknowns; keep CRS rules from CONTRACT; write tests for each AC you implement; show the disclaimer.
- **Ask first:** changing the CONTRACT JSON schema or confidence mapping; adding a modeled STR scenario; adding any server-side handling of addresses or emails; adding a new data source host; changing the planning defaults in §6.2.
- **Never:** hard-code a zoning value in code; present `secondary`/`unverified` rules as certain; send addresses to third-party analytics; share owner contact details with builders without consent; charge or describe builder fees as a percentage of a job. **(v1.1)** Never recommend a best-use option that is blocked by the zone gate (FR-F2); never emit `planning_board` as a triggered review; never omit the PRELIMINARY stamp from a site plan; never let builder branding alter disclaimer, confidence or citations.

---

## 16. Risks and open questions

### 16.1 Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Primary code text not yet read (all research is from search snippets; city hosts blocked) | Wrong answers; low confidence everywhere makes the product look weak | Get portlandmaine.gov / content.civicplus.com allowed or read the code manually; the human review step checks each limiting citation; confidence labels stay honest. |
| City vs. state rule conflicts (ADU count, unit floor, setbacks for detached ADUs) | Contradictory answers | FR-A3: cite both, use the governing rule, cap confidence. |
| Corner-lot, separation and front-yard rules unknown | Buildable area too big or too small | Conservative defaults flagged as planning assumptions; validation against built ADUs. |
| SSURGO "Urban land" covers much of the peninsula | Ledge mostly `unknown` where it matters | Show `unknown` honestly, widen range, seek permit/blasting records as a second signal. |
| Liability / unauthorized practice concerns | Legal exposure | Disclaimer everywhere; no "approved" language; human review; refund policy. |
| Real-estate licensing if lead fees look like commissions | Regulatory | Flat per-lead fees only, documented in builder agreements. |
| Small sample (3 payers) is noisy | Wrong go/no-go call | Track objections and order-click rate alongside the hard targets. |
| **(v1.1)** Free Maine ADU Guide wizard is "good enough" for builders | No willingness to pay | Sell what it doesn't give (drawn area, best use, permit packet, accuracy); test in Script A; watch "Used Maine ADU Guide?" answers. |
| **(v1.1)** A permit packet that misses a review or fee damages builder trust | Lost customers, liability | Conservative triggers (unknown → listed as "check"), PRELIMINARY stamp, human review (FR-X6 8–9), validation against permit records (§13.2). |
| **(v1.1)** Best-use values look like appraisals | Liability; owners over-borrow | Label "planning estimate, not an appraisal"; show ranges; cap confidence for undrawn options (FR-F5). |
| **(v1.1)** Principal GFA unknown on most lots (data gap 6) | Many `needs_info` statuses | Ask the builder/owner for GFA in the flow; request assessor building-area fields. |

### 16.2 Open questions (founder / city)
1. **Corner lots:** does Portland apply the front setback to both street sides for accessory structures/detached ADUs? (Engine default: yes, conservatively.)
2. **Building separation:** what separation is required between a detached ADU and the principal building (zoning or building code)? Value for `planning_min_building_separation_ft` until known?
3. **"Not between the house and the front lot line":** confirm the text in Sec. 6.6.2.A and whether it applies to every front line on corner lots.
4. **ADU size cap:** 2/3 of the principal unit's gross floor area vs. "largest principal unit" — which, and does the aggregate cap (detached ADUs ≤ principal GFA) still apply?
5. **Detached ADU height:** 18 ft (P&I table) vs. no taller than the principal structure (Canbury); 25 ft over a garage?
6. **Max units:** does "4 units + 2 ADUs" (secondary) hold under ReCode, and how does it interact with the §4364-A floor? Can ADUs stack with LD 2003 units?
7. **Shoreland:** Portland's own per-unit lot area/frontage in residential shoreland districts vs. DEP Ch. 1000 baseline.
8. **Island sewer:** which Peaks Island parcels have public sewer and water? Is there a layer?
9. **STR new-ADU 5-year exemption:** real or not? (Decides whether STR is worth modeling in v2.)
10. **Rent control:** are new-construction units and furnished 30+ day stays covered? Are exempt ADUs still subject to the 90-day notice rules?
11. **Paid report format:** printable web page vs. PDF? (Spec assumes printable page + PDF export.)
12. **Founder decision:** is a reference 1-bedroom ADU the right default for costing, or should the user pick size/bedrooms in v1?
13. **(v1.1) Site plan review threshold:** does any ADU or ≤ 4-unit project in Portland trigger site plan review (and at what size)? Until known, `site_plan` is not emitted and a caveat is shown.
14. **(v1.1) Current fees:** current Portland building-permit fee schedule, impact-fee adjustment factor since 2018, historic CoA / shoreland / flood permit fees.
15. **(v1.1) Founder decision:** do builders pay for homeowner matches (flat fee per match), or are matches a free perk of the subscription? (Must stay flat, never a percentage.)
16. **(v1.1) Founder decision:** subscription allowance (pre-checks per month) and whether packets are included or extra; set from discovery numbers.
17. **(v1.1) Value-added cap rate:** which `value_cap_rate` and source (local sales of 2–4 unit properties) to use for ranking options.
18. **(v1.1) Second principal building:** does Portland allow two principal buildings on one RN lot (and with what separation), or must added principal units be in one structure?
