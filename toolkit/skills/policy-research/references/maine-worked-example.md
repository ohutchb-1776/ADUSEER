# Worked example: Maine housing and ADU law

This example is drawn from a real research project (Lot Check Portland, 2026). The statuses below are what that research found and how sure it could be. They are an illustration of method, **not current legal advice**. Re-verify before relying on any of it.

## How Maine publishes
- **Bills:** "LD ####" (Legislative Document) per legislature, plus a paper number (HP/SP). Status page: `legislature.maine.gov/legis/bills/display_ps.asp?LD=<n>&snum=<legislature>` (e.g. snum=132 for the 132nd Legislature, 2025–2026).
- **Chaptered law:** "P.L. YYYY, c. N" (Public Law, chapter). Chapters are numbered across a legislature's sessions, so check the year label the Revisor uses.
- **Codified statutes:** Office of the Revisor of Statutes, e.g. `legislature.maine.gov/statutes/30-A/title30-Asec4364-B.html` (also a PDF with a "Generated MM.DD.YYYY" stamp). The history line lists the amending P.L. chapters.
- **CONFLICT versions:** when two laws amend the same section in one session, the Revisor prints both, labelled with each P.L. chapter. In 2025–2026, §4364 and §4364-A carried conflict versions from c. 385 vs c. 388 and from c. 655 vs c. 733. Compare the versions word for word and cite the one you rely on.
- **Effective dates:** non-emergency laws take effect 90 days after adjournment. Housing laws added *application* dates that differ for municipalities whose legislative body is a council (e.g. Portland) vs. a town meeting. Sources disagreed on whether Portland's date was July 1, 2026 or July 1, 2027, so record it as `conflicting` until the chaptered text is read.
- **Agency guidance:** Maine Office of Community Affairs (MOCA), formerly DECD for LD 2003 guidance. Guidance is `secondary` for what the law says, but useful for implementation intent.
- **Hosts often blocked in sandboxes:** `legislature.maine.gov`, `www.maine.gov`, `mainelegislature.org`. Ask the user to allow them or to download the PDFs.

## The housing law chain (30-A M.R.S. §§4364–4364-D)
| Instrument | What it did (per research, re-verify) | Level reached in research |
|---|---|---|
| LD 2003 → P.L. 2021, c. 672 | Created the per-lot unit allowances (§4364-A), the ADU mandate (§4364-B) and the affordable density bonus (§4364) | Chaptered PDF obtained later |
| LD 1829 → P.L. 2025, c. 385 | Rewrote §4364-A: at least 3 units per lot, or 4 in growth areas or on public water and sewer. Caps on minimum lot size and lot area per unit. Banned ADU owner-occupancy requirements | statute_extract |
| LD 427 (2025) | Limits residential parking minimums (reported as at most 1 per unit) | secondary |
| LD 2173 → P.L. 2025, c. 733 (signed 2026-04-16) | ADUs exempt from planning board review; sprinkler limits; section-specific application dates | secondary / bill text |

Lessons:
- A Planetizen headline said Maine "forces cities to allow at least 2 ADUs". The statute extract supports a floor of **1** ADU, with ADUs counting toward the 3–4 unit floor. Headlines are not law.
- Sources disagreed on which law banned owner occupancy (LD 1829 vs LD 2173). Resolve it from the §4364-B history note.
- The minimum ADU size was reported as 190 sq ft (statute extract) vs. 160 sq ft (a secondary source, citing a rule). Mark it `conflicting` until the rule is read.

## Municipal layer: Portland, ME
- The code is "City of Portland Land Use Code" (Chapter 14), republished with an "effective" date and a Record of Amendments listing council order numbers (e.g. "85-23/24" for the 12/18/23 LD 2003 implementation).
- ReCode Phase II was adopted on 2024-11-04 and took effect on 2024-12-04. The R-zones became RN-zones.
- Council action: the 12/18/2023 vote of 8–1 allowed 4 units per mainland lot and 3 per island lot, over the staff recommendation. The floor amendment differed from the staff draft.
- The inclusionary zoning referendum of 2020 has a voter-enacted protection period.
- Exclude Portland, **Oregon** (portland.gov, Title 33). It contaminated many search results.
