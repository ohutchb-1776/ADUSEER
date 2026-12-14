---
name: policy-research
description: Legislative and political research at the federal, state and municipal level. It covers tracking a bill, finding the chaptered or enacted law vs. bill text, legislative history, fiscal notes, roll-call votes, sponsors, stakeholder and coalition mapping, ballot measures, council orders, minutes and agendas. The output is a sourced policy brief where every claim carries a verification level. Use it whenever the user asks what a law, bill, ordinance or ballot question does, whether it passed, when it takes effect, who supported or opposed it, how a council voted, or what is pending. Use it for any "research this policy" or "write a policy brief" request, even if the user doesn't say "legislative research".
---

# Policy research

Produce a **sourced policy brief** in which each finding is traceable to the issuing body and labelled with a verification level. Politics and law change by session and by amendment, so the brief must say *which version, as of when*.

## Core rules
1. **Primary over secondary.** The legislature, revisor, clerk or agency is the source. News, advocacy groups, vendors and AI summaries are leads to follow. Cite them only as `secondary`.
2. **Bill ≠ law.** Track the instrument through its stages: introduced bill → committee amendment → engrossed or passed text → chaptered public law → codified section → local implementation. Say which stage each claim comes from.
3. **Version and date.** Record session, LD/HB/SB number, public-law chapter, enacted date, effective date and any section-specific application dates. They often differ by municipality type or population.
4. **Disambiguate.** Pin the jurisdiction. Same-name places and reused bill numbers are a constant trap; one example is Portland, ME vs. Portland, OR.
5. **No gap-filling.** Unknown means `null` + a note + where to find it. Separate **Findings** (sourced) from **Inferences** (your reasoning) from **Gaps**.
6. **Blocked hosts.** If a government site is blocked in the sandbox, report the exact host and ask the user to allow it or to supply the PDF. Don't quietly downgrade to snippets.

Verification levels: `primary_text`, `statute_extract`, `primary_snippet`, `secondary`, `unverified`, `conflicting`. Definitions are in the source-verification skill if it is installed. In short: primary_text = you read the official operative text; conflicting = credible sources disagree, so list all values.

## Workflow
1. **Frame the question.** Jurisdiction, instrument, "as of" date, and the decision the brief supports.
2. **Locate the instrument.** Use `references/source-directory.md` for where each level of government publishes. For state law, start at the codified section, read its history note, then open each amending public law.
3. **Build the timeline.** Introduction → committee (hearing date, testimony, committee vote) → floor votes (roll calls) → governor action → chaptered number → effective and application dates → agency guidance → local adoption.
4. **Legislative history and intent.** Statement of fact or summary, fiscal note, committee amendments, testimony (supporters, opponents and why), and floor debate if it is recorded.
5. **Votes and coalitions.** Roll calls by party and region, sponsors and cosponsors, testimony signers. Map stakeholders with `references/stakeholder-map.md`.
6. **Implementation.** Agency rules or guidance, compliance deadlines, local ordinances adopted in response, litigation, and repeal or amendment efforts.
7. **Local government.** Council orders (number, date, vote), first and second readings, planning board recommendations, minutes. Watch for staff proposals that were amended on the floor: what passed may differ from the staff memo.
8. **Ballot measures.** Petition text, official ballot question wording, fiscal impact statement, results by the official canvass, and any protection period. For example, voter-enacted ordinances may be shielded from council amendment for N years.
9. **Write the brief** with the template below. Run a disconfirmation pass on load-bearing claims: search for later amendments, conflicts and repeals.

## Brief template
```markdown
# [Policy] — brief (as of YYYY-MM-DD)
**Bottom line:** 2–4 sentences, with confidence.
**Status:** stage | instrument ids | effective date(s) | verification level
## What it does (operative provisions)
| Provision | Text (verbatim, short) | Cite (section) | Level | Source |
## History and timeline
## Votes and stakeholders
## Implementation and local interaction (state floor vs. local text; which governs)
## Conflicts and open questions
## Inferences (labelled as such)
## Gaps and next sources (incl. blocked hosts)
## Sources (numbered; URL + accessed date + level)
```

## References
- `references/source-directory.md`: US federal, state and municipal source directory and how legislatures publish statutes.
- `references/maine-worked-example.md`: Maine as a worked example (Revisor, LD numbers, P.L. chapters, conflict versions, LD 2003 → LD 1829 → LD 2173 housing laws).
- `references/stakeholder-map.md`: coalition and stakeholder mapping template.
