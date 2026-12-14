---
name: portland-maine-adu-rules
description: Maintain Lot Check Portland's machine-readable ADU and zoning rules for Portland, MAINE (rules/portland-maine-adu-rules.yaml). Covers the YAML schema, updating or adding a rule from a new primary source, where primary documents live (docs/research/primary/), the key Maine statutes and Portland code sections, known conflicts from the research notes, and re-running the tests after a rule change. Use it whenever someone in this repo edits, adds, verifies or questions an ADU, zoning, setback, shoreland, historic, island, flood, STR or rent-control rule; reads new code text or a council order; or asks "what does Portland allow".
---

# Portland, Maine ADU rules: maintenance

Source of truth for the formats is `CONTRACT.md`. If this skill and CONTRACT.md disagree, CONTRACT.md wins. Workstream ownership: the rules file and `docs/research/` belong to the Rules research workstream. Other workstreams log requests in `docs/integration-notes.md`, which is append-only.

## Files
| Path | What |
|---|---|
| `rules/portland-maine-adu-rules.yaml` | The rules file. Top-level keys `meta`, `sources`, `rules`, `conflicts`, `open_questions`. **As of 2026-12-14 it did not exist yet**: create it from the template in `references/schema-and-ids.md` |
| `docs/research/primary/portland/` | Downloaded city PDFs, each with a `.txt` extraction. The Land Use Code effective 8/24/2026 has a column-aware extraction in `*.columns.txt`; use that one, because the plain `.txt` interleaves the two columns |
| `docs/research/primary/state/` | Maine chaptered laws (e.g. `PL2021_c672_LD2003_chaptered.pdf`) |
| `docs/research/notes/Portland Maine ADU rules/` | Research notes (state law, land use code, overlays and islands, STR and rent control). These were written from **search snippets** while city and state hosts were blocked. Treat each value in them as a lead to verify, not as a fact |
| `docs/spec.md` §4 (confidence), §5–6 (how the engine uses rules), §16.2 (open questions) | Consumers of the rules |

## Update workflow (one rule)
1. **Get the primary text.** Search the local primary docs first:
   `grep -n -i "<phrase>" docs/research/primary/portland/portland_land_use_code_eff_2026-08-24.columns.txt`
   If the document you need isn't there, fetch it. If the host is blocked (common: `portlandmaine.gov`, `content.civicplus.com`, `legislature.maine.gov`, `www.maine.gov`), **stop and tell the user the exact host** so they can allow it or download the file. Then add the host under "Blocked hosts" in `docs/integration-notes.md` (append only). Never fill the value from memory or from a search snippet labelled as primary.
2. **Check the jurisdiction and version.** The source must be Portland, **Maine** (not portland.gov / Oregon Title 33). Check the code's "effective" date and the Record of Amendments (first pages of the code PDF) for later orders. For state law, check the Revisor's history line and any **CONFLICT** versions.
3. **Edit the rule** (schema in `references/schema-and-ids.md`):
   - `value` (null if unknown), `unit`, `applies_to.zones` using zone codes **exactly as in the zoning layer** (`zone_recod`: RN-1…RN-6, IR-1, IR-2, IR-3, B-1…)
   - `code_section`, `source_ids` (add the source to `sources` with `local_path` and `accessed`), `effective_date`
   - `verification`: `primary_text` only if you read the operative text; handouts and FAQs are `primary_snippet`; news and vendors are `secondary`
   - `notes`: a verbatim quote with page (e.g. "p. 6-28"), plus what remains unverified
   - If it replaces an old value, set `supersedes` and keep the history in the notes
4. **Update `conflicts`.** Add one if credible sources disagree. Remove or resolve one if the primary text settles it, and record the resolution text.
5. **Update `open_questions`** and spec §16.2 (via integration notes if you don't own the spec).
6. **Validate and test** (below), and report the change with before and after values and the confidence effect (e.g. secondary 0.5 → primary_text 0.9).

## Run tests after a rule change
```bash
uv run python -c "import yaml,sys; d=yaml.safe_load(open('rules/portland-maine-adu-rules.yaml')); print(sorted(d))"   # parses, has the 5 top-level keys
uv run pytest                                    # all tests (cost model today; engine + acceptance once they land)
uv run pytest tests/acceptance -k test_addresses # AC-30, once tests/acceptance exists
```
If `uv` is unavailable: `.venv/bin/python -m pytest`. Also run the schema checks in `references/schema-and-ids.md` (every rule has the required keys, the verification label is valid, no guessed values). When the engine exists, regenerate lot JSON for the test addresses and diff the `answers.*.confidence` and `citations` fields.

## Known facts and conflicts
See `references/maine-portland-sources.md`, which lists key sources, what has been read in primary text, and the open conflicts. Headline items:
- **Read in primary text** (Land Use Code eff. 8/24/2026, §6.6.2.A, p. 6-28): up to 2 ADUs per qualifying property. Size ≤ 2/3 of the GFA of the **largest principal unit**; aggregate detached ADU area ≤ GFA of the principal structure. ADUs are **exempt from max lot coverage and min lot area per unit** (the research notes had *inferred* the opposite). Detached ADU height is 18 ft, or 25 ft above a garage. Detached ADUs use the side and rear setbacks for detached accessory structures < 250 sq ft (Article 7) and may not be between a principal structure and a front lot line.
- **Still conflicting or unverified:** the state per-lot unit floor and application date for council municipalities (July 1, 2026 vs. 2027); the state ADU minimum size (190 vs. 160 sq ft); which law banned owner occupancy (LD 1829 vs. LD 2173); corner-lot front setbacks; building separation; shoreland per-unit area; the island rules; the STR new-ADU exemption.

## References
- `references/schema-and-ids.md`: the YAML template, id conventions, required keys, and a validation snippet.
- `references/maine-portland-sources.md`: the source list, verified facts, conflicts, and blocked hosts.
