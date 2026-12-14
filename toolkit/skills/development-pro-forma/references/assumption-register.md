# Assumption register

Keep the register in a file (YAML or JSON) next to the model, never only in prose. The model reads it; humans edit it.

```yaml
meta: {version: 1, as_of: 2026-12-14, currency: USD, region: "Portland, Maine (Cumberland County)",
       blocked_hosts_during_research: ["www.huduser.gov (WAF challenge)", "porthouse.org (proxy 403)"]}
assumptions:
  - id: cost_psf_site_built
    value: {low: 250, likely: 310, high: 390}   # or a number, or null (unknown -> model refuses)
    unit: usd_per_sqft
    source: {title: "...", url: "..."}          # url required unless verification is estimate
    as_of: 2026-12-14
    verification: estimate                      # primary_text | statute_extract | primary_snippet | secondary | unverified | conflicting | estimate
    quality: founder_estimate                   # optional data-quality class: quote_or_local_data | regional_index | national_adjusted | founder_estimate
    notes: "How it was derived; what would verify it."
```

## Rules
- Name each assumption by what it is (`rent_ltr_1br_monthly`, `ledge_allowance_high_risk`) and keep it stable, because line items reference ids.
- `low ≤ likely ≤ high` always. The direction is about the value, not about good or bad.
- One source per assumption. If you combine sources, explain the derivation in `notes`.
- Say whether the vintage is current-year dollars and when it must be refreshed.
- Vendor sources have an interest in the outcome. Note that, and don't treat them as neutral.

## Confidence weighting (example used in Lot Check Portland)
Verification scores: primary 0.9, secondary 0.5, estimate 0.25. Quality factors: quote or local data 1.0, regional index 0.8, national adjusted 0.6, founder estimate 0.4.
Cost confidence = the average score of each line item's assumptions, weighted by that item's likely dollars, minus a penalty for each unknown site input. Labels: ≥ 0.75 high, ≥ 0.5 medium, otherwise low. A low label is honest; don't inflate it.

## Converting to `scripts/proforma.py` input
Aggregate the register into the model ids (`total_cost`, `monthly_rent`, `vacancy_rate`, `opex_annual`, `discount_rate`, ...). Keep the low, likely and high of each aggregate, and record which register ids fed it in `notes`.
