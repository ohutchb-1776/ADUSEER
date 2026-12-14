---
name: economic-policy-analysis
description: An economics toolkit for evaluating public policy, especially housing policy (rent control or stabilization, zoning reform and upzoning, ADU legalization, short-term rental caps, inclusionary zoning, parking minimums, vouchers, impact fees, property and land-value taxes). It covers tax and cost incidence, cost-benefit analysis, supply and demand reasoning, the evidence hierarchy (RCTs, natural experiments, diff-in-diff, synthetic control), and how to summarize an empirical literature honestly, with uncertainty. The output is a balanced analysis that separates evidence from value judgments. Use it whenever the user asks whether a policy works, who wins and loses, what economists say, what the evidence shows, or wants an op-ed, testimony or memo on an economic policy question.
---

# Economic policy analysis

Output: a **balanced analysis** that keeps three things apart: (1) **mechanisms** (theory: what should happen and why), (2) **evidence** (what studies found, how credible, how transferable), and (3) **values and trade-offs** (who gains, who loses, and what a reader must weigh). The reader should be able to disagree with your values and still trust your summary of the evidence.

## Principles
- **Describe before you prescribe.** Set out the mechanisms and evidence before any recommendation, and label the recommendation as conditional on stated values.
- **Incidence.** Ask who bears the cost and who captures the benefit. The answer depends on relative elasticities, not on who writes the check. Consider tenants vs. landlords, incumbents vs. future residents, owners vs. renters, and local vs. regional effects.
- **General equilibrium and time horizon.** Look at short run vs. long run; spillovers to neighboring areas and other segments; supply responses (conversion, maintenance, new construction); and capitalization into land values.
- **Rank the evidence.** Weight studies with `references/evidence-hierarchy.md`. A single well-identified study in a different market is not proof for this market. Say what transfers and what doesn't.
- **Honest literature summaries.** Report the range of estimates, where they agree and disagree, the dates and places studied, and open questions. Avoid "studies show" without naming the studies. Never invent a citation: if you can't verify that a paper exists and says what you claim, say so, or leave it out.
- **Quantify uncertainty.** Give ranges, confidence intervals where available, and a qualitative confidence level for each conclusion.
- **Verification labels** apply here too: primary_text (you read the paper or data), secondary (a review or press summary), unverified (recalled), conflicting.

## Workflow
1. **State the policy precisely.** Design details change everything, e.g. vacancy decontrol, exemptions for new construction, the in-lieu fee level, the cap formula. Get the actual text (see the policy-research skill).
2. **Set out the counterfactual.** Compared with what? Status quo, the alternative policy, or doing nothing.
3. **Map the mechanisms** with supply and demand: which curves shift and how elastic they are locally. Use the housing-specific frameworks in `references/housing-policy-frameworks.md`.
4. **Gather the evidence.** Look for meta-analyses and reviews first, then the best-identified individual studies, then descriptive data. Note each study's place, period, design and effect size.
5. **Do the incidence and distribution table.** For each group, list the effect, its direction and size, the evidence, and the time horizon.
6. **Cost-benefit, if useful.** Monetize where credible, list what is unquantified, discount future flows (state the rate), and run sensitivity.
7. **Values section.** Name the trade-offs explicitly, e.g. stability for incumbent tenants vs. availability for newcomers, local control vs. regional housing need, efficiency vs. distribution. Present how different value weights lead to different conclusions.
8. **Write it up** with the template below.

## Output template
```markdown
# [Policy] in [place]: economic analysis (as of YYYY-MM-DD)
**Summary:** What the evidence supports (with confidence), what's contested, what depends on values.
## The policy (exact design; status)
## Mechanisms (theory) — diagram in words; key elasticities
## Evidence (table: study | place/period | design | finding | credibility | transferability)
## Who gains, who loses (incidence table, short vs long run)
## Costs and benefits (quantified / unquantified)
## Design choices that change the outcome
## Value judgments and trade-offs (clearly labelled)
## Uncertainty and what would change our mind
## Sources (with verification level)
```

## References
- `references/evidence-hierarchy.md`: study designs, credibility checklist, how to summarize a literature.
- `references/housing-policy-frameworks.md`: mechanisms and the main evidence threads for rent control, zoning reform, ADUs, STR caps, inclusionary zoning, parking, vouchers and LVT.
