# Key sources, verified facts, conflicts (as of 2026-12-14; audit note 2026-12-15)

> **Audit 2026-12-15:** the rules YAML now exists and is the source of truth for values, verification labels and
> conflicts. The tables below are the original research pointers; where they differ from the YAML, the YAML wins.
> Current open conflicts are listed in SKILL.md ("Still open").

## Local primary documents (docs/research/primary/)
| File | What | Treat as |
|---|---|---|
| `portland/portland_land_use_code_eff_2026-08-24.pdf` (+ `.columns.txt`) | Adopted Land Use Code (Ch. 14), consolidated, effective 8/24/2026, with Record of Amendments | primary_text |
| `portland/pi_basic_dimensional_table_2025-01-13_*.pdf/.txt` | Permitting & Inspections "Basic Dimensional Requirement Table" (RN-1…RN-6, IR-1, IR-2). It says "informational, verify in Chapter 14" | primary_snippet; confirm against Art. 7 tables |
| `portland/pi_zoning_faq_2025-01-10_*.pdf` | P&I zoning FAQ (ADU section pointer, sewer, sprinkler, impact fees) | primary_snippet |
| `portland/ch6_art_VI_STR_order_28-24-25_*.pdf` | STR ordinance amendment (Ch. 6 Art. VI, order 28-24/25) | primary_text for what it amends |
| `portland/rent_control_faq_2025-11-07_*.pdf` | Rent control FAQ | primary_snippet (the ordinance is in Ch. 6) |
| `portland/str_form_*.pdf` | STR registration form (fees) | primary_snippet |
| `state/PL2021_c672_LD2003_chaptered.pdf` | LD 2003 as chaptered (P.L. 2021, c. 672) | primary_text, for the 2021 version only; later amendments supersede it |

Code map: Art. 3 definitions · Art. 6 uses and use standards (§6.6.2.A ADUs) · Art. 7 dimensional standards (§7.2 rules of measurement, incl. lot lines; §7.3 dimensional tables; §7.5 supplemental) · overlays in Art. 8 / shoreland provisions (locate them with grep).

## Read in primary text: Land Use Code eff. 8/24/2026, §6.6.2.A (p. 6-28)
1. ADUs are permitted on all lawfully conforming and nonconforming lots with legal residential uses.
2. They may be new detached structures, additions, or within existing structures, and may not increase nonconformity.
3. "Up to two ADUs shall be permitted per qualifying property."
5. "...2/3 of the gross floor area of the largest principal unit on the lot. The aggregate square footage of detached ADUs on a lot shall not exceed the gross floor area of the principal structure."
6. "ADUs shall be exempt from maximum lot coverage and minimum lot area per dwelling unit requirements." This **contradicts** the research-note inference that ADUs count toward coverage. The engine's coverage term (spec FR-B6) must respect this exemption. Flag it to the spec and engine owners via integration notes.
7. Detached ADU max height 18 ft, or 25 ft above a garage. This resolves the 18 ft vs. "no taller than principal" conflict in favor of 18/25.
8. In residential zones, detached ADUs use the side and rear setbacks for detached accessory structures < 250 sq ft (Art. 7).
9. "Detached ADUs shall not be permitted between a principal structure and a front lot line."
Record of Amendments: 12/18/23, order 85-23/24, amended Art. 6 Table 6-A, §§6.4.2, 6.4.12, 6.6.2(A). This was the LD 2003 implementation.

Before writing these into the YAML, re-open the page and confirm the quote. This list is a pointer, not a substitute.

## Open conflicts / unverified (from research notes)
| Topic | Values | Status |
|---|---|---|
| State per-lot unit floor (§4364-A, P.L. 2025 c. 385/c. 733) | ≥ 3 units per lot; ≥ 4 in a growth area or on public water and sewer | statute_extract; the Revisor shows CONFLICT versions (c. 655 vs c. 733) |
| Application date for council municipalities (Portland) | July 1, 2026 (enacted text) vs. July 1, 2027 (MOCA) | conflicting |
| State ADU minimum size | 190 sq ft (statute extract) vs. 160 sq ft (secondary, "by rule") | conflicting |
| Owner-occupancy ban | LD 1829 (c. 385) vs. LD 2173 (c. 733) | the ban itself is a statute_extract; the attribution conflicts |
| Number of mainland RN zones / R→RN crosswalk | The zoning layer has RN-1…RN-6 | read the layer and Art. 7 tables |
| Per-zone setbacks, lot area, frontage | The P&I table gives accessory rear 5 ft in all zones and accessory side 5 or 3 ft by zone | primary_snippet until checked against Art. 7 |
| Corner lots, building separation | Not found | null; spec defaults are conservative |
| Shoreland per-unit area, frontage, setback | DEP Ch. 1000 baseline (secondary: tidal 30,000 sf + 150 ft; non-tidal 40,000 sf + 200 ft) vs. Portland Art. 11 (none) | secondary + open conflict `conf_shoreland_per_unit` (setback 75 ft is primary_text) |
| Island zones IR-1/2/3 | Conflicting snippets (IR-3: 42,500 / 35,000 sq ft / 20 acres) | conflicting |
| Max units per mainland lot | 12/18/2023 council order: 4 mainland, 3 island | secondary; verify in Table 6-A / Art. 7 |
| STR new-ADU 5-year exemption | Reported, not confirmed | unverified |

## Hosts blocked in earlier sessions
`www.portlandmaine.gov` (TLS chain), `engage.zencity.io`, `portland.civilspace.io`, `www.maine.gov` (403, rechecked 2026-12-15), `cushing.maine.gov`, `regulations.justia.com`, `www.law.cornell.edu`; `legislature.maine.gov` and `content.civicplus.com` WORK, `www.huduser.gov` (WAF challenge), `porthouse.org`, `pressherald.com`. Ask the user to allow them before relying on search snippets.

## Same-name trap
Portland, **Oregon** (portland.gov, Title 33.205, "two ADUs with visitability standards", Oregon SDC fee waivers) contaminated many search results. Exclude it.
