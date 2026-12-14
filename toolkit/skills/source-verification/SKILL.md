---
name: source-verification
description: Fact-checking and primary-source verification workflow. It covers claim extraction, tracing each claim to a primary source, disambiguating same-name entities (e.g. Portland, Maine vs. Portland, Oregon), checking dates and statute or code versions, labelling every claim with a verification level, and producing a verification table. Use it whenever the user asks to fact-check, verify, "double-check", source or cite claims, or to audit a research memo, brief, pitch deck, AI or search summary, or rules file. Also use it before publishing numbers or legal or regulatory statements, and whenever research relied on secondary sources, search snippets or memory.
---

# Source verification

Goal: every factual claim ends up with (a) a verification level, (b) a source URL or document path, (c) the exact quoted text it rests on, and (d) an honest note about anything unresolved. **Never fill a gap with a guess.** Record `null` plus a note saying what is missing and where it would be found.

## Why this matters
Secondary and AI-search summaries confidently mix up places, versions and dates. Real failures this workflow exists to catch:
- Summaries of "Portland ADU rules" mixed in Portland, **Oregon** rules, fees and code chapters (portland.gov, Title 33) with Portland, **Maine** rules.
- One statute section existed in **two chaptered versions at once**. The Maine Revisor printed "CONFLICT" versions of 30-A §4364-A from two different 2025 public laws.
- **Effective dates differed by municipality type** (council-governed vs. town-meeting), and secondary sources disagreed on which applied.
- An analyst *inferred* that detached ADUs count toward lot coverage. The primary code text, read later, says ADUs are **exempt** from lot coverage. Inferences are not findings.

## Verification levels (use exactly these labels)
| Label | Meaning | Default confidence |
|---|---|---|
| `primary_text` | You read the operative text in the official, current, adopted source (code PDF, statute page, chaptered law, official dataset) | 0.9 |
| `statute_extract` | Verbatim extract of official statute or code text (e.g. from a search extract of the Revisor page) where you couldn't open the full document | 0.8 |
| `primary_snippet` | A fragment of a primary document (search snippet, garbled PDF extraction, informational handout) whose context you couldn't fully read | 0.65 |
| `secondary` | News, vendor, advocacy, guide or AI summary, or a primary source you only know through someone else | 0.5 |
| `conflicting` | Credible sources disagree and you can't resolve it yet. List every value and its source | 0.35 |
| `unverified` | Background knowledge or an inference with no source checked in this session | 0.25 |

Upgrade a label only when you have actually read the stronger source. Downgrade to `conflicting` as soon as a credible source disagrees, even if you think you know which one is right. Explain your preferred reading in the note.

## Workflow
1. **Extract claims.** Split the document into atomic, checkable claims: one number, one rule, one date or one attribution each. Give each an id (C1, C2, ...). Mark load-bearing claims, the ones the conclusion depends on, and verify those first.
2. **Disambiguate entities.** For each claim, pin down jurisdiction (country, state, county, municipality), the legal instrument (bill vs. chaptered law vs. codified section; ordinance vs. council order) and the time. See `references/disambiguation.md` for same-name traps.
3. **Trace to primary.** Follow citations down to the issuing body: legislature or revisor, city clerk or code publisher, agency dataset, court opinion, original study. A secondary source is a pointer to the primary source, not evidence in its own right.
4. **Check version and date.** Confirm that the text is the version in force on the date that matters: amendment history, "effective" vs. "enacted" vs. "adopted", repeal-and-replace, conflict versions, and sunset clauses. Record `effective_date` and the version you read.
5. **Quote, don't paraphrase.** Store the shortest verbatim excerpt that proves the claim, with page or section.
6. **Label and note.** Assign the level, the URL or path, and a note on what is still unverified.
7. **Look for disconfirmation.** For each load-bearing claim, spend at least one search trying to prove it wrong, for example a newer amendment, a competing source or a local override.
8. **Report** using the table format below.

## Network blocks: say so, don't degrade silently
Sandboxed sessions often block government hosts (e.g. `legislature.maine.gov`, `www.maine.gov`, `portlandmaine.gov`, `content.civicplus.com`, `www.huduser.gov`). When a fetch fails:
- Record the **exact host** and the error (DNS failure, proxy 403, WAF challenge).
- **Tell the user right away** and ask them to allow the host, or to download the document into the repo, e.g. under `docs/research/primary/`. Don't quietly switch to search snippets and present the result as if it were verified.
- If you continue anyway, label the affected claims honestly (`statute_extract`, `primary_snippet` or `secondary`) and list the blocked hosts in the output.
- If the project has a place for this (such as a "Blocked hosts" section in integration notes), append the host there.

## Output: verification table
```markdown
| ID | Claim (as stated) | Verdict | Level | Evidence (verbatim, with page/section) | Source URL / path | Effective / as-of | Notes |
|----|----|----|----|----|----|----|----|
| C1 | "Up to 2 ADUs per lot" | Supported | primary_text | "Up to two ADUs shall be permitted per qualifying property." §6.6.2.A.3, p. 6-28 | docs/research/primary/... | eff. 2026-08-24 | |
| C2 | "ADUs count toward lot coverage" | Contradicted | primary_text | "ADUs shall be exempt from maximum lot coverage..." §6.6.2.A.6 | ... | ... | Earlier inference was wrong |
```
Verdicts: Supported, Partly supported, Contradicted, Unresolved (conflicting), Unverifiable (blocked or no source). After the table, add a summary: counts by level, the claims that would change the conclusion if wrong, blocked hosts, and the next sources to obtain.

## Machine-readable variant
When the target is a data file such as a rules YAML or assumptions YAML, write `verification`, `source_ids` or `source.url`, `effective_date` and `notes` on each record. Don't keep them in a separate memo that will drift out of date. Use `value: null` when the value is unknown.

## References
- `references/disambiguation.md`: same-name places, laws and agencies; version and date traps; PDF extraction traps.
- `references/primary-source-finder.md`: where primary sources live, by type (statute, ordinance, dataset, study).
