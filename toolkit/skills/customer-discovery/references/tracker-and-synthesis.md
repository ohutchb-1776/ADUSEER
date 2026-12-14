# Tracker and synthesis

## Tracker tabs and columns
- **Customers:** ID · Date contacted · How found · Segment · Interviewed? (Yes / No / Scheduled) · Date · Need 1–5 · Shown offer? · Paid? · Amount · Paid date · Refunded? · Best quote · Key objection · Intro given
- **Partners:** ID · Type · Firm size · Date · Pays for leads today? · Current $/lead · Willing to pay us? (Yes / Maybe / No) · Price per lead · Written-yes date · Deal-killers · Intros
- **Funnel (weekly):** visitors · waitlist signups · pay clicks · paid orders · refunds
- **Go-No-Go:** targets (highlighted) · actuals (formulas excluding example rows, e.g. IDs starting with `EX`) · deadline · Decision = GO if all targets are met; NO-GO / rethink if past the deadline and not met; otherwise In progress

Conventions: blue text = input, black text = formula, yellow = targets. Use dropdowns for the categorical fields.

## Synthesis (weekly, about 1 hour)
1. Copy every quote onto its own line, tagged with person ID and segment.
2. Code each quote: trigger · current alternative · pain · money (spend, budget) · decision-maker · objection · deal-killer · feature request.
3. Count by code and segment. Frequency × severity ranks the objections.
4. Hypothesis table:

| Hypothesis | Evidence for (n, quotes) | Evidence against (n) | Status | Next test |
|---|---|---|---|---|

5. Watch for warning signs: lots of compliments and no commitments; Maybes that never convert; need scores ≤ 2 dominating; only friends interviewed; nobody shown the offer.
6. Decision memo:
```markdown
# Week N / final: GO | NO-GO | PIVOT
Targets vs actuals (table) · Top 5 quotes · Top objections · What we learned · What we change (price / audience / offer / channel) · Next experiment + new deadline
```
"People want the answer but not at this price" and "people don't need it" lead to different pivots. Name which one you're seeing.
