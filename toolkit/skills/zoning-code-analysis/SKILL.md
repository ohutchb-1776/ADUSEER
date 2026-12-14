---
name: zoning-code-analysis
description: Read a municipal zoning or land-use code together with the state laws that preempt it, and extract per-zone dimensional standards. These include lot area, lot area per unit, frontage, front, side and rear setbacks (including corner lots), lot coverage, height, accessory-structure rules, ADU rules, parking, and overlays such as shoreland, historic and flood. The skill converts them into machine-readable YAML rules with citations and verification levels, and drafts open questions for the permitting office. Use it whenever the user asks what can be built on a lot or in a zone, wants setbacks, ADU or density rules, or a zoning summary, or is building a zoning rules file, rules engine or feasibility tool.
---

# Zoning code analysis

Output: (1) a **rules YAML** in which every value carries a citation, effective date and verification level, (2) a **conflicts** list, and (3) **open questions** for the permitting office. The YAML is meant to feed a rules engine, so an unknown value is `null`, never a guess.

## Principles
- **Read the adopted ordinance**, not the planning department's handout, FAQ or a vendor guide. Handouts say "verify in the ordinance" for a reason; treat them as `primary_snippet`.
- **State law can override local text.** Check the state preemption statutes (ADU mandates, per-lot unit floors, parking caps, minimum lot size caps, shoreland rules). Record both rules, and say which one governs and why. Usually the more permissive applies where the state sets a floor, and the stricter applies where the state sets a ceiling, as with shoreland.
- **Ask which structure type a standard is for.** Principal building, detached accessory structure (often split by size, e.g. < 250 sq ft), detached ADU, attached ADU or addition. Codes often point ADUs to the accessory-structure setbacks.
- **Watch exemptions as closely as limits.** Example: a code can make ADUs *exempt* from lot coverage and per-unit lot area. An analyst who assumes "accessory = counts toward coverage" will get it wrong.
- **Pin the version.** Code effective date, last amending order, map layer date. Zone names change in rewrites, e.g. R-1…R-7 → RN-1…RN-6. Keep a crosswalk.
- **Disambiguate the jurisdiction.** Same-name cities exist (Portland ME vs OR), so check domains and zone names.
- **Blocked hosts.** If the code host (city site, CivicPlus, Municode) is blocked, record the exact host and ask the user to allow it or to save the PDF into the repo (e.g. `docs/research/primary/`). Don't build rules from search snippets without labelling them.

## Workflow
1. **Get the documents.** Adopted code PDF or online code, zoning map layer (record the URL and download date), state statutes, and any recent amendment orders. Save local copies with the date in the filename.
2. **Extract text carefully.** Two-column PDFs interleave in plain extraction, so use column-aware extraction and check tables against the page image. Footnote markers carry exceptions.
3. **Map the code's structure.** Definitions article (lot line, front lot line, corner lot, height measurement, gross floor area, ADU), use tables, dimensional tables per zone, accessory-use standards, overlays, nonconformities, parking.
4. **Fill the checklist** in `references/dimensional-checklist.md` for every zone in scope.
5. **Encode** into the YAML schema in `references/rules-yaml-schema.md`. Use one rule per standard; per-zone values go in a mapping. Put the verbatim text in `notes`, or keep a quote log.
6. **Record conflicts.** City vs. state, handout vs. ordinance, version A vs. B. Each conflict lists all values with their sources.
7. **Draft open questions** with `references/open-questions-template.md`. Each question names the rule id it would resolve and gives the exact code text that is ambiguous.
8. **Self-check.** Every rule has `code_section`, `source_ids`, `verification` and `effective_date` (or a note why it's null). No value is inferred without being labelled. Corner-lot, building separation and front-yard placement rules are all addressed, because these are the usual gaps.

## Commonly missed items
- Corner lots: is there a front setback on both streets, or a "secondary front"? Which line is the rear?
- Separation between buildings: this can be in the building or fire code rather than zoning.
- Placement limits, e.g. "a detached ADU shall not be between the principal structure and a front lot line".
- Size caps expressed as a fraction of the principal unit's GFA ("largest principal unit" vs. "principal structure"), plus aggregate caps.
- Height measurement method, and different caps (e.g. 18 ft, or 25 ft above a garage).
- Overlay arithmetic, e.g. shoreland lot area per unit counting only the area inside the overlay; frontage on the water.
- Nonconforming lots: state law may require ADUs to be allowed if the nonconformity isn't increased.
- Parking: often eliminated. Check the state cap too.
- Geometry and CRS: when measuring setbacks or areas from GIS layers, confirm which state-plane zone covers the county (e.g. `pyproj.CRS(code).area_of_use`), and prefer the source agency's native CRS. Portland, ME is in Maine **West** (EPSG:26856 HARN, ftUS), not Maine East. Note the datum realization and the units (ftUS vs. m).
- Historic overlays: they usually add review (a Certificate of Appropriateness), not a prohibition.
- Flood: SFHA construction standards, and floodway or VE prohibitions.

## References
- `references/rules-yaml-schema.md`: the rules YAML template (from the Lot Check Portland CONTRACT) with domain prefixes and confidence mapping.
- `references/dimensional-checklist.md`: per-zone extraction checklist.
- `references/open-questions-template.md`: question format for the permitting office.
