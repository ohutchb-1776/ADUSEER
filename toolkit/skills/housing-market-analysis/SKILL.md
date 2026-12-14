---
name: housing-market-analysis
description: Analyze a local housing market and write a sourced market memo. Covers rents and prices, affordability (AMI, income limits, cost burden), HUD Fair Market Rents and Small Area FMRs, voucher payment standards, Census ACS tables, vacancy, building permits and the supply pipeline, and demographics such as aging, downsizing and household size. Use it whenever the user asks what rents or home prices are in a place, whether housing is affordable, what a voucher would pay, how much is being built, who lives there or is moving, or needs market inputs for a rental pro forma or a housing pitch, even if they don't say "market analysis".
---

# Housing market analysis

Output: a **market memo**. Every number shows its source, geography, vintage, units, and a verification level (`primary_text`, `statute_extract`, `primary_snippet`, `secondary`, `unverified`, `conflicting`). If an input feeds a model, it goes into an assumption register as a named, sourced, editable assumption with low, likely and high values.

## Principles
- **Geography first.** City, county, metro (CBSA), HUD FMR area, ZIP and tract all give different answers. Say which you used and why. Small cities sit inside metros whose figures are dominated by other places.
- **Vintage and definitions.** ACS 1-year vs. 5-year; FMR fiscal year (it starts Oct 1); gross rent (includes utilities) vs. contract rent; asking rent (listings) vs. in-place rent (ACS); median vs. mean; nominal vs. real.
- **Triangulate.** Use at least two independent sources for a key number, such as rent for the unit type, and report the spread rather than one point.
- **Disambiguate place names.** Portland ME vs. Portland OR is a real, recurring contamination in search results. Check state, FIPS and ZIP.
- **No guessing.** Missing means `null` + a note. A founder's estimate is allowed if it is labelled as one (e.g. `quality: founder_estimate`).
- **Blocked hosts.** `www.huduser.gov` often serves an automated-request (WAF) challenge. Zillow, Rentometer, FRED and NLIHC are often proxy-blocked, and so are PHA sites. Record the exact host, tell the user, and ask them to allow it or paste or download the table. Don't fill the gap with a remembered number.

## Workflow
1. **Scope.** Geography, unit type (bedrooms, size, new vs. existing), the decision being supported (pricing an ADU, a policy argument, an investment), and the as-of date.
2. **Pull the core indicators** using `references/sources.md`:
   - Rents: ACS B25064 / B25031 (by bedrooms), HUD FMR / SAFMR, listings (secondary), local surveys.
   - Prices: assessor or registry sales, MLS or realtor-association reports, FHFA HPI, Zillow ZHVI (secondary).
   - Affordability: HUD income limits (AMI and 30/50/80%), CHAS cost burden, ACS B25070 / B25091, a price-to-income ratio.
   - Vouchers: PHA payment standards (usually 90–110% of FMR or SAFMR), utility allowances.
   - Vacancy: ACS B25004 / B25002, HVS (metro only), USPS vacancy (HUD aggregated).
   - Supply: Census BPS permits (place or county), local permit records, pipeline lists, demolitions.
   - Demographics: ACS age (B01001), household size and type, tenure by age (B25007), migration (B07001), seniors living alone; projections from the state demographer.
3. **Compute derived metrics** with the formulas in `references/formulas-and-pitfalls.md`.
4. **Sanity-check.** Rent ≈ 0.4–1.0% of value per month for small residential (outside that range, recheck). FMR is the 40th percentile, not the median. ACS includes long-tenure, below-market leases.
5. **Write the memo** using the template below.

## Memo template
```markdown
# [Place] housing market memo — [unit type], as of YYYY-MM-DD
**Bottom line:** 3 bullets (rent range for the unit type, affordability gap, supply trend), each with confidence.
## Rents (table: source | geography | vintage | value | level)
## Prices and values
## Affordability (AMI, cost burden, who can afford what)
## Vouchers (payment standard by bedroom, PHA, date)
## Vacancy and supply pipeline
## Demographics and demand drivers (e.g. aging owners → downsizing, ADU demand)
## Assumption register excerpt (id, low/likely/high, unit, source, as_of, verification)
## Caveats, conflicts, blocked hosts, next data to get
```

## References
- `references/sources.md`: standard sources, ACS table ids, and where each lives.
- `references/formulas-and-pitfalls.md`: formulas (cost burden, affordable rent, gross yield) and common pitfalls.
