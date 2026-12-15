# Portland, Maine ADU and density rules: research report (as of 2026-12-14)

Machine-readable version: `rules/portland-maine-adu-rules.yaml` (94 rules, 10 conflicts, 18 open questions).
Open questions for the city and the state: `docs/research/open-questions.md`.
Primary documents saved in `docs/research/primary/` (PDF/HTML plus extracted `.txt`).

This report covers Portland, **Maine** only. Portland, Oregon material was excluded.

---

## 1. Plain-language summary (for a non-lawyer)

1. **Most Portland house lots can have up to 2 ADUs.** City code Sec. 6.6.2(A) allows up to two ADUs on any lot that has a legal residential use, conforming or not. An ADU can be inside the house, an addition, or a new backyard building. No owner-occupancy rule applies, and state law has banned one since 2025.
2. **Size cap: two-thirds rule.** Each ADU can be at most 2/3 of the floor area of the largest home on the lot. All detached ADUs together cannot exceed the floor area of the main building. There is no flat square-foot cap. State law sets the minimum at 190 sq ft.
3. **Backyard ADUs get small-shed setbacks.** In residential zones, a detached ADU of any size uses the side and rear setbacks for accessory structures under 250 sq ft:
   - 5 ft rear in all RN zones;
   - 3 to 5 ft side, depending on zone.

   It may be 18 ft tall, or 25 ft if built over a garage. It may not sit between the house and the front lot line.
4. **ADUs don't count toward lot coverage or per-unit lot area.** They do still count toward the landscaped open space minimum, which is 30% in RN-1/2/3/5 and 20% in RN-4. They also count toward the shoreland 20% non-vegetated limit. On small lots, the open-space minimum is often the real limit.
5. **No parking is required for anything in Portland** (Sec. 18.1.2).
6. **Unit count.** Mainland lots with 1–4 family homes may have up to 4 units, plus up to 2 ADUs. Island lots may have 3 units plus ADUs (Sec. 6.2.3(B)). Not every zone allows every building type:
   - RN-5 and RN-6 do not allow new 1–4 family buildings.
   - B zones do not allow single-family.
   - Island zones IR-1 and IR-2 allow only single- and two-family buildings.
7. **State law** (30-A M.R.S. §§4364–4364-F) is now mostly a floor that Portland already exceeds. One real tension: since **7/1/2026**, state law caps minimum lot size at **5,000 sq ft** for lots on public water and sewer. Portland's RN-1 (6,500) and RN-2 (6,000) minimums exceed that cap. The city needs to say how it applies this.
8. **Overlays add process or cost, not usually a ban:**
   - **Shoreland** (within 250 ft of tidal water or wetlands): 75 ft setback from the water and a 20% non-vegetated cap.
   - **Flood zones:** 2 ft above base flood elevation; in VE zones, posts or piles and no structural fill.
   - **Historic districts:** staff review for new construction up to 500 sq ft, Historic Preservation Board above that. Interior ADUs and work not visible from the street are exempt.
9. **Short-term rentals.**
   - A new mainland ADU can be a non-owner-occupied STR outside the citywide cap for 5 years after its certificate of occupancy.
   - But on the mainland, a single-family home can host an STR only if owner- or tenant-occupied. It is unclear how a house plus a backyard ADU is treated; ask the city.
10. **Rent control.** ADUs are exempt from Portland's rent-increase caps. So are all units in an owner-occupied building of 2–4 units. Units still must be registered within 14 days of renting. Whether the 90-day notice and one-month deposit rules still apply to exempt units is an open question.

---

## 2. Verification overview

| Level | Count | Meaning |
|---|---|---|
| primary_text | 83 | Read in the full official text (statute pages, chaptered laws, the 383-page Land Use Code effective 8/24/2026, the STR amending order) |
| primary_snippet | 6 | Official city guidance read in full (Rent Control FAQ, Zoning FAQ), not the ordinance itself |
| conflicting | 3 | Front-setback averaging wording; shoreland per-unit lot area; STR per-building table (redline lost) |
| unverified | 2 | ADU-to-house separation distance (none found); list of historic districts |
| secondary / statute_extract | 0 | Remaining secondary figures are folded into notes (e.g., 2026 STR cap = 293; 2027 rent increase = 2.6%) |

**Read in primary text:**
- 30-A M.R.S. §§4364, 4364-A, 4364-B, 4364-C, 4364-D, 4364-E, 4364-F (Revisor, data dated 10/05/2026).
- 38 M.R.S. §§435, 438-A, 439-A.
- Chaptered P.L. 2021 c.672 (LD 2003), P.L. 2023 c.192 (LD 1706), P.L. 2025 c.374 (LD 427), c.385 (LD 1829) and c.733 (LD 2173).
- City of Portland Land Use Code, Ch. 14, compilation effective 8/24/2026. It includes the ReCode readoption (Order 70-24/25) and the 3/16/2026 cleanup (Order 145-25/26).
- STR Order 28-24/25 (Ch. 6 Art. VI).
- P&I Zoning FAQ (1/10/2025), Basic Dimensional Table (1/13/2025) and Rent Control FAQ (10/24/2025).

**Not read (blocked or not found):**
- DEP Chapter 1000 and all MOCA guidance: www.maine.gov returns HTTP 403 (CloudFront).
- Every www.portlandmaine.gov page: the TLS chain is incomplete and the intermediate CA host is blocked.
- Codified Ch. 6 Art. XII (rent control) text.
- P.L. 2025 c.648 and c.655 as chaptered. Their effects are visible in the Revisor text.

**Corrections to earlier snippet-based notes:**
- STR rules are in **Ch. 6 Art. VI** (§§6-150 to 6-155), not Art. X.
- **IR-3 no longer exists.** The island zones are IR-1, IR-2 and I-B.
- The owner-occupancy ban came from **LD 1829 (c.385)**, not LD 2173.
- LD 427 parking is now **§4364-F** and applies from **7/1/2027**.
- The "deadline" dispute is resolved (see §4).

---

## 3. Rule tables

Abbreviations: Ch14 = Portland City Code Ch. 14 Land Use Code (`https://content.civicplus.com/api/assets/a5dcd1dc-4117-40b3-b3da-74a56919e14b`). PT = primary_text.

### 3.1 State law (Maine)

| Rule | Value | Applies | Section | Source URL | Effective | Verif. |
|---|---|---|---|---|---|---|
| Units per lot floor | 3; 4 if growth area or public water+sewer (incl. ADUs) | where residential allowed | 30-A §4364-A(1) | legislature.maine.gov/statutes/30-A/title30-Asec4364-A-2.html | Portland 2026-07-01 (c.385); c.733 version 2027-07-01 | PT |
| Lot size caps | c.385: min lot ≤5,000 sf on water+sewer (in or out of growth area), ≤1,250 sf/unit first 4 in growth area. c.733 (from 7/1/2027): 5,000 in growth area, 10,000 outside | same | §4364-A(2-A) | same + chaptered c.385/c.733 | 2026-07-01 / 2027-07-01 | PT |
| Dimensional parity | multi-unit dims ≤ single-family dims | same | §4364-A(3) | same | 2026-07-01 | PT |
| No planning board | for ≤4 units in a structure; ADUs (c.733) | same | §4364-A(5-A) | same | 2026-07-01 / 2027-07-01 | PT |
| ADU required | ≥1 on lot with SFD (c.385: or multi-unit; c.733: 2–3 unit) | same | §4364-B(1),(3)(A) | .../title30-Asec4364-B.html | 2026-07-01 | PT |
| ADU on nonconforming lot | allowed if no increased nonconformity | same | §4364-B(3)(C) | same | 2024-01-01 | PT |
| One ADU density-exempt | 1 | same | §4364-B(4)(A) | same | 2024-01-01 | PT |
| Attached ADU setbacks | same as SFD | same | §4364-B(4)(B) | same | 2024-01-01 | PT |
| ADU parking | no more than the SFD's | same | §4364-B(4)(C) | same | 2024-01-01 | PT |
| Unpermitted ADU | must be allowed if it meets rules | same | §4364-B(4)(D) | same | 2024-01-01 | PT |
| Owner occupancy | may not be required | same | §4364-B(4)(E) | same | 2026-07-01 | PT |
| Shoreland | must comply; no categorical ban | shoreland | §4364-B(5) | same | 2024-01-01 | PT |
| ADU min size | 190 sf; city may set a max | all | §4364-B(6) | same | 2024-01-01 | PT |
| Water/wastewater proof | before CO | all | §4364-B(7) | same | 2024-01-01 | PT |
| Flood/dune exemption | optional, by municipal ordinance | SFHA, dunes, barriers | §4364-B(8)(D), §4364-A(1-B)(B) | same | 2027-07-01 | PT |
| Sprinklers | not required unless >2 units in structure | all | 25 M.R.S. §2463-B | chaptered c.385/c.733 | 2025-09-24 | PT |
| Affordable bonus | 2.5× density; ≤2 parking per 3 units; +14 ft up to 55 ft | multifamily areas | §4364(2),(2-A) | .../title30-Asec4364.html | 2024-01-01 / 2026-07-01 | PT |
| Parking (LD 427) | ≤1 space/unit minimum in growth areas | growth areas | §4364-F | .../title30-Asec4364-F.html | 2027-07-01 | PT |
| Residential in commercial zones | must allow | B zones | §4364-E | .../title30-Asec4364-E.html | 2027-07-01 | PT |
| STR regulation | municipalities may regulate | all | §4364-C(2) | .../title30-Asec4364-C.html | 2022 | PT |

### 3.2 Portland ADU rules (Ch14 Sec. 6.6.2(A); effective 2024-12-04; all PT)

| Rule | Value | Section |
|---|---|---|
| Where | Lawfully conforming or nonconforming lots with legal residential use | 6.6.2(A)(1) |
| Forms | Detached, addition, within existing structure; no increase in nonconformity | (A)(2) |
| Max ADUs | 2 per property | (A)(3) |
| Max size | 2/3 of GFA of largest principal unit; detached total ≤ principal structure GFA | (A)(5) |
| Exemptions | Exempt from max lot coverage and min lot area per unit | (A)(6) |
| Detached height | 18 ft; 25 ft above a garage | (A)(7) |
| Detached setbacks | Side and rear setbacks for accessory structures under 250 sf (residential zones) | (A)(8) |
| Placement | Not between principal structure and front lot line | (A)(9) |
| Parking | None required (any use) | 18.1.2 |
| Street access | Needs accepted street ≥20 ft (two-way); one interior ADU in an existing SFD exempt | 6.4.1 |
| Cottage courts | No ADUs | 7.4.2(D)(3) |
| Permit | Building permit; impact fees apply (FAQ, primary_snippet) | FAQ; Art. 15 |
| Impact fees (2018 base, adjusted yearly) | SFD/2-fam $1,126 parks + $2,159 transport per unit; 3+/multi $752 + $1,023; wastewater $1,886 (5/8" meter) | Tables 15-A, 15-B |
| Separation from house | **not found** (unverified) | — |

### 3.3 Per-zone dimensional standards (Ch14 Tables 7-A to 7-D, last amended 3/16/2026; PT)

**Residential Neighborhood zones (mainland)**

| | RN-1 | RN-2 | RN-3 | RN-4 | RN-5 | RN-6 |
|---|---|---|---|---|---|---|
| 1–4 family allowed? | yes | yes | yes | yes | **no** | **no** |
| Min lot (1–4 family) | 6,500 | 6,000 | 5,000 | 2,000 | — | — |
| Lot area/unit, multi-family | conversion only | 1,200 | conversion only | 725 | 1,200 (min 40,000 lot) | 435 |
| Townhouse lot/unit | — | 1,500 | — | 1,500 | — | 1,200 |
| Min frontage | 40 | 40 (15/unit TH) | 40 | 20 (15/unit TH) | 50 | 20 (15/unit TH) |
| Front setback | 20 or avg−5 | 20 or avg−5 | 15 or avg−5 | 5 or avg−5 | 25 | — |
| Rear, principal and accessory ≥250 sf | 25 | 20 | 20 | 10 | 25 | 5 |
| Rear, accessory ≤250 sf (and detached ADU) | 5 | 5 | 5 | 5 | 5 | 5 |
| Side, principal | 8 | 8 (one may be 5 if total ≥16) | 7 (4; total ≥14) | 5 (0; total ≥10) | 16 | 5 (0; total ≥10) |
| Side, accessory ≤250 sf (and detached ADU) | 5 | 5 | 3 | 3 | 5 | 3 |
| Corner side | 15 or adj. front-yard depth, whichever is less | 10 or same | 10 or same | — | 25 | — |
| Height, principal | 35 | 35 | 35 | 35; 45 for 3+ units; 35 within 15 ft of rear line abutting RN-1/2/3 | 55 | 65; 45 within 15 ft of RN-1..4/OS |
| Height, detached accessory | 18 | 18 | 18 | 18 | 18 | 18 |
| Max lot coverage (residential) | 60% | 60% | 60% | 60% | 60% | 100% |
| Min landscaped open space (residential) | 30% | 30% | 30% | 20% | 30% | — |
| Max units per lot (excl. ADUs) | 4 | 4 | 4 | 4 | n/a* | n/a* |

\* RN-5 and RN-6 permit only multi-family (and townhouses in RN-6). Treatment of existing 1–4 family lots there is open question 4.

**Island zones**

| | IR-1 | IR-2 | I-B (sewered / unsewered) |
|---|---|---|---|
| Dwelling types | 1–2 family | 1–2 family | 1–4 family; multi-family by conversion (conditional) |
| Min lot | 40,000 with public water; 60,000 without | 20,000; small island lot (Peaks) 3,000 | 5,000 / 20,000 (multi-family 1,200 or 5,000 per unit) |
| Frontage | 100 (easement substitute allowed, 7.6.7) | 50; small lot 30 | 40 |
| Front | 20 | 20 or avg of adjacent, whichever is less | 5 or avg−5, whichever is less |
| Rear principal / small accessory | 30 / 5 | 25 (small lot 15) / 5 (small lot 3) | 10 / 5 |
| Side principal / small accessory | 20 / 5 | 12 (small lot 8; one side to 6 if total ≥16) / 5 (3) | 10 / 5 |
| Corner side | 20 | 12 (small lot 8) | 10 |
| Height / accessory | 35 / 18 | 35 (Little Diamond 27) / 18 | 35 / 18 |
| Lot coverage | 20% | 40% (small lot 60%) | 60% |
| Landscaped open space | 70% | 50% (small lot 30%) | 20% |
| Max units (excl. ADUs) | 3 | 3 | 3 |

Unsewered island lots must also meet the state Minimum Lot Size Law if it is larger (7.6.4(B)). Island height is measured from pre-development grade.

**Mixed-use and TOD zones** (residential: 2–4 family, townhouse, multi-family, live/work; no single-family)

| | B-1 | B-2/B-2b | B-3 | B-4 | B-5 | B-6 | TOD-1 | TOD-2 |
|---|---|---|---|---|---|---|---|---|
| Min lot | — | — | — | 10,000 | — | — | — | — |
| Frontage | 20 | — | — | 60 | — | — | — | — |
| Build-to zone | 0–5 | 0–10 | 0–5 | 0–20 | 0–10 | 0–10 | 0–10 | 0–5 |
| Rear | 0 (10 next to residential) | 0 (10) | — | 0 (20) | — | — | 0 (20) | 0 (20) |
| Side | 0 (5 next to residential) | 0 (5) | — | 0 (10) | — | — | 0 (10) | 0 (10) |
| Height | 55 (35 within 20 ft of RN-1/2/3/OS) | 75 or Height Map (50 within 15 ft of RN) | Height Map | 65 | 75 or Height Map | Height Map | 35–85 (50 within 30 ft of RN) | 35–125 (50 within 30 ft of RN) |
| Landscaped open space | — | B-2 10% | — | 20% | — | — | 10% | — |

Other: setback encroachments (porches 50/250 sf; eaves 2 ft) per 7.6.5(A). Garage opening limit in RN-4 and RN-6 is 9 ft or 30% of the facade, never more than 20 ft.

### 3.4 Overlays (Ch14; PT unless noted)

| Rule | Value | Section | Effective |
|---|---|---|---|
| Shoreland extent | 250 ft (rivers, coastal/freshwater wetlands, all tidal areas); 75 ft streams | 11.2 | 2024-12-04 |
| Shoreland setback | 75 ft (25 ft in B-3, B-5, on-peninsula I-L/I-M; 0 in I-B and waterfront zones) | 11.4.1(A) | 2024-12-04 |
| Non-vegetated max | 20% of shoreland portion of lot (exempt in listed urban zones) | 11.4.1(C) | 2024-12-04 |
| Shoreland FFE | 1 ft above 100-yr flood | 11.4.1(B) | 2024-12-04 |
| Nonconforming expansion | none within 25 ft; under 75 ft ≤1,000 sf or +30%, height ≤20 ft | 11.6.2; 38 M.R.S. §439-A | 2024-12-04 |
| Per-unit shoreland lot area | DEP Ch. 1000 baseline 30,000 sf + 150 ft tidal, 40,000 sf + 200 ft non-tidal (secondary only); none in Portland Art. 11 | Ch. 1000 §15(A) | **secondary**, conflict open (audit 2026-12-15) |
| Flood permit | Flood Hazard Development Permit | 12.4 | 2024-05-06 |
| Flood elevation | lowest floor 2 ft above BFE | 12.4.5(H) | 2024-05-06 |
| VE / Coastal AE | landward of mean high tide; piles/posts; no structural fill | 12.4.5(R) | 2024-05-06 |
| CFROZ | ADU = critical use; DFE 1 ft above SLR-BFE | 8.1.4–8.1.5 | 2024-12-04 |
| Historic approval | needed for new construction, additions and exterior work; interior and not-visible work exempt | 16.5.1 | 2024-12-04 |
| Historic review level | ≤500 sf staff; >500 sf Board | Table 16-A | 2024-12-04 |
| Historic district list | not in code (unverified) | — | — |

### 3.5 Short-term rentals (Ch. 6 Art. VI, Order 28-24/25; source `https://content.civicplus.com/api/assets/44eec6f9-a803-46e7-8ddb-c45cc8dafc2e`)

| Rule | Value | Section | Effective | Verif. |
|---|---|---|---|---|
| Definition | under 30 days | 6-150.1 | 2025-09-01 | PT |
| ADU status | always counts as non-owner-occupied (NOO) | 6-150.1, 6-153(b) | 2025-09-01 | PT |
| NOO mainland cap | 1.5% of registered long-term units (2026 = 293, secondary) | 6-153(b) | 2026-01-01 | PT |
| New-ADU exemption | excluded from cap for 5 yrs after CO | 6-153(b) | 2025-09-01 | PT |
| Single-family home STR | only if owner- or tenant-occupied, or on the islands | 6-153(f) | 2025-09-01 | PT |
| Per-building limits | e.g. 2-unit building: 1 STR | 6-153(g) | 2025-09-01 | conflicting (redline lost) |
| Peaks Island | 40 NOO cap; 1 per property; none in 3+ unit buildings | 6-153(c) | 2026-01-01 | PT |
| Per registrant | max 5 | 6-153(e) | 2025-09-01 | PT |
| Occupancy | 2 per bedroom + 2 | 6-153(a) | 2025-09-01 | PT |
| Tenant-occupied | no new registrations from 2026 | 6-153(d) | 2026-01-01 | PT |
| Fees | OO/island $100, $250, $500, $1,000, $2,000; NOO mainland $200, $500, $1,000, $2,000, $4,000 | 6-152(c) | 2025-09-01 | PT |

### 3.6 Rent control (Ch. 6 Art. XII; city FAQ `https://content.civicplus.com/api/assets/014c1dbc-bccc-47b6-b323-490ffd8e2b5e`; primary_snippet)

| Rule | Value | Section |
|---|---|---|
| Exempt from increase caps | ADUs; units in owner-occupied 2–4 unit buildings; publicly subsidized (Section 8, GA); housing authority; institutional | 6-231 |
| Allowable increase | 2024 2.0%, 2025 2.5%, 2026 2.2%; 2027 2.6% (secondary) | 6-234 |
| Caps | one increase per 12 months; max 10% total; +5% of base on voluntary vacancy; banking allowed | 6-233, 6-234 |
| Base rent | June 2020 rent, or first tenant's rent for new units (no new-construction exemption) | 6-233 |
| Tenant protections | 90-day notice; deposit ≤1 month; no application fees; no source-of-income discrimination | 6-222–6-239 |
| Registration | within 14 days of renting; late fees $50 / $200 | 6-152 |

---

## 4. Conflicts (see YAML `conflicts`)

1. **RN-1/RN-2 minimum lot size versus state cap.** The code shows 6,500/6,000 sf. State law (c.385) caps minimum lot size at 5,000 sf on lots served by public water and sewer, for Portland from 7/1/2026. After 7/1/2027 the cap is 5,000 sf only in growth areas and 10,000 sf elsewhere. Unresolved; ask the city.
2. **Front-setback averaging.** It is unclear whether the RN front setback is the lesser of the base number and the averaged figure. Low-confidence assumption: min(base, average − 5).
3. **Shoreland per-unit lot area.** DEP Ch. 1000 has a per-unit standard (seen only in snippets); Portland Art. 11 has none.
4. **LD 2173 deadline.** Resolved:
   - c.385's changes apply to Portland from 7/1/2026.
   - c.733's own changes apply from 7/1/2027.
   - LD 427 parking applies from 7/1/2027.
5. **STR article number.** Resolved: Art. VI, not Art. X.
6. **STR per-building table.** Redline formatting was lost in extraction. Unresolved.
7. **Sprinklers.** The city FAQ (Jan 2025) predates the state law of 9/24/2025, which governs.
8. **Detached ADU height.** Resolved by primary text: 18 ft, or 25 ft above a garage.
9. **IR-3.** It no longer exists in the code. Check the GIS layer.
10. **Rent control and new construction.** Resolved per the city FAQ: new non-ADU units are covered.

## 5. Could not verify

- **DEP Chapter 1000** text, including per-unit shoreland standards and any 2024–2026 ADU amendments. www.maine.gov returns 403.
- **MOCA guidance** (March 2026, July 2026, slide decks) and the status of MOCA's LD 2173 rule. www.maine.gov returns 403.
- **Portland web pages** (STR cap number, rent control page, historic district map): www.portlandmaine.gov TLS failure.
- **Codified Ch. 6 Art. XII** rent control text. Only the city FAQ was read.
- **Chaptered P.L. 2025 c.648 and c.655** (LD numbers). Their effects are visible in the Revisor text.
- **Whether Portland has state-recognized "designated growth areas."**
- **Historic district list**; use GIS.
- **ADU-to-building separation**, likely set by building/fire code.
- **Current impact fee and registration fee amounts.**
- **Results of the Nov 2024 and Nov 2025 Portland referenda** on STR and rent control. Not checked; the code compilation dated 8/24/2026 shows no referendum changes to Ch. 14 after 11/8/22.
- **Table 6-C/6-D multi-family symbols** were extracted on a separate line. They need a visual re-check.
