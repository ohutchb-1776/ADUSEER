---
name: development-pro-forma
description: Feasibility analysis and pro formas for small-scale real estate (ADUs, backyard cottages, 2–4 unit buildings, small multifamily). Covers hard and soft costs, site risks such as ledge, utilities, access and flood, financing, operating costs, cash flow, cap rate and yield on cost, NPV, IRR and payback. It produces sensitivity tables and low, likely and high ranges, backed by an assumption register with sources and verification flags, and bundles a Python helper for the math. Use it whenever the user asks whether a building project pencils out, what it would cost or earn, or what the payback or return would be, or wants to build or review a pro forma or cost model, even if they just say "is it worth building".
---

# Development pro forma

Output: (1) an **assumption register** in which every input is named, sourced, editable, ranged and flagged, (2) cost and cash-flow results as **low, likely and high** ranges, (3) **sensitivity** showing what drives the answer, and (4) a plain-language verdict that says how much to trust it.

## Principles
- **Every number is an assumption with an id.** Fields: `id, value {low, likely, high}, unit, source {title, url}, as_of, verification, notes`. Verification is one of `primary_text | statute_extract | primary_snippet | secondary | unverified | conflicting`. Analyst estimates are allowed: label them `estimate` / `founder_estimate` and explain the reasoning. Unknown means `null` + a note; the model refuses to run on null rather than guessing.
- **Ranges, not points.** The pessimistic case pairs high costs with low income, and the optimistic case does the reverse. Always show the likely case next to both.
- **Site risk is where small projects die.** Ledge or bedrock, utility laterals and service upgrades, crane or truck access, flood construction, sprinklers, impact fees, design review time. Widen ranges when a site input is unknown, and say so.
- **Small units carry fixed costs.** Kitchen, bath and mechanicals cost about the same regardless of size, so small ADUs cost more per sq ft. Model a fixed per-unit cost plus a per-sq-ft cost.
- **An ADU often can't be sold separately.** Without a condo conversion, value is captured through cash flow or the whole property's appraisal. Don't add an exit value unless it is legally possible, and state that assumption.
- **Rules feed the model.** Rent control, STR caps, registration fees, owner-occupancy rules and sprinkler triggers change income and cost. Cite them with their verification level, and carry the rule's uncertainty into the confidence label.
- **Blocked data hosts.** Rent, FMR and fee sources are often blocked in sandboxes. Record the host, ask the user, and don't substitute remembered numbers.

## Workflow
1. **Define the project.** Unit count, size, bedrooms, build type (site-built or modular), lot facts (ledge, access, flood, utilities), owner strategy (long-term rent, mid-term furnished, voucher, owner moves in and rents the main house), and financing (cash, HELOC, renovation or construction loan).
2. **Build the cost stack** with `references/cost-checklist.md`: hard costs, site, utilities, soft costs, fees, contingency, financing costs during construction.
3. **Build the income and operating stack.** Rent by strategy (see the housing-market-analysis skill for sources), vacancy, property tax increase from added assessed value, insurance, repairs reserve, utilities, management, registration and licensing fees, capex reserve.
4. **Write the register** in the YAML or JSON format of `references/assumption-register.md`.
5. **Run the numbers:**
   ```bash
   python scripts/proforma.py --example > deal.json   # then edit with real, sourced values
   python scripts/proforma.py deal.json --grid monthly_rent,total_cost
   ```
   It outputs pessimistic, likely and optimistic NPV, IRR, simple and discounted payback, yield on cost, cash-on-cash and DSCR, plus a tornado sensitivity table, an optional 2-way NPV grid, and warnings about the register (missing sources, unverified values, low > likely).
6. **Interpret.** Name the 2–3 assumptions that swing the answer most and say what evidence would narrow them, e.g. a builder quote, a test pit for ledge, or a utility service letter. Compare yield on cost with the market cap rate: development should earn a spread of about 1–2 points to be worth the risk.
7. **Report** with the template below.

## Report template
```markdown
# [Project] feasibility — as of YYYY-MM-DD
**Verdict:** pencils / marginal / doesn't pencil at likely; confidence low/med/high and why.
| | Pessimistic | Likely | Optimistic |   (total cost, NOI, cash flow, NPV, IRR, payback)
## What drives it (tornado top 3) and what would narrow each
## Cost stack (line items with assumption ids)
## Income by strategy (long-term / mid-term / voucher / owner-swap), with rules notes
## Site risks and unknowns
## Assumption register (or link to file) — count by verification level
## Not included (taxes, depreciation, appreciation of main house, financing fees ...)
```

## References
- `references/cost-checklist.md`: cost and operating line items for small residential, with typical risk notes.
- `references/assumption-register.md`: register format, verification and quality labels, and confidence weighting.
- `scripts/proforma.py`: the NPV, IRR, payback and sensitivity helper (standard library only).
