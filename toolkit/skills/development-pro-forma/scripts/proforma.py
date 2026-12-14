#!/usr/bin/env python3
"""Small-scale real estate pro forma helper: NPV, IRR, payback, scenarios, sensitivity.

Standard library only (PyYAML is used if installed, for .yaml inputs).

Usage:
    python proforma.py --example > my_deal.json     # write an example input file
    python proforma.py my_deal.json                  # markdown report to stdout
    python proforma.py my_deal.json --json           # machine-readable output
    python proforma.py my_deal.json --grid monthly_rent,total_cost   # add a 2-way NPV grid

Input: {"name", "horizon_years", "assumptions": {id: {low, likely, high, unit, source, as_of, verification, notes}}}
Each assumption may also be a bare number (low = likely = high). Values set to null are refused:
the model will not guess. Pass 0 explicitly if something really is zero.

Required assumption ids:
  total_cost        all-in development cost (hard + soft + contingency), usd
  monthly_rent      gross scheduled rent per month, usd
  vacancy_rate      fraction (0.05 = 5%)
  opex_annual       operating costs per year excl. debt service (tax increase, insurance, repairs,
                    utilities paid by owner, management, registration fees), usd
  discount_rate     fraction, the investor's required return (unlevered unless loan given)
Optional:
  rent_growth, expense_growth (fraction/yr, default 0)
  loan_amount (usd, default 0), interest_rate (fraction), loan_term_years (default 30)
  exit_cap_rate     fraction; if absent or 0 there is NO sale value (typical for ADUs that cannot be
                    sold separately). Value is then only captured via cash flow.
  sale_cost_pct     fraction of sale price (default 0.06)

"Pessimistic" = high cost-side values with low income-side values; "optimistic" = the reverse.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

INCOME_SIDE = {"monthly_rent", "rent_growth"}  # higher = better
FIXED = {"loan_amount", "loan_term_years"}  # financing structure: always the likely value in scenarios
COST_SIDE = {"total_cost", "vacancy_rate", "opex_annual", "expense_growth", "discount_rate",
             "interest_rate", "exit_cap_rate", "sale_cost_pct"}
REQUIRED = ["total_cost", "monthly_rent", "vacancy_rate", "opex_annual", "discount_rate"]
DEFAULTS = {"rent_growth": 0.0, "expense_growth": 0.0, "loan_amount": 0.0, "interest_rate": 0.0,
            "loan_term_years": 30, "exit_cap_rate": 0.0, "sale_cost_pct": 0.06}

EXAMPLE = {
    "name": "Example detached ADU, 600 sq ft 1BR (illustrative numbers only; replace with sourced values)",
    "horizon_years": 15,
    "assumptions": {
        "total_cost": {"low": 210000, "likely": 260000, "high": 330000, "unit": "usd",
                       "source": "builder quotes / cost model", "as_of": "2026-12-14", "verification": "unverified"},
        "monthly_rent": {"low": 1600, "likely": 1850, "high": 2100, "unit": "usd_per_month",
                         "source": "HUD FMR 1BR + listings", "as_of": "2026-12-14", "verification": "unverified"},
        "vacancy_rate": {"low": 0.03, "likely": 0.05, "high": 0.08, "unit": "fraction",
                         "source": "ACS B25004 / local", "verification": "unverified"},
        "opex_annual": {"low": 4500, "likely": 6000, "high": 8000, "unit": "usd_per_year",
                        "source": "tax increase + insurance + repairs reserve", "verification": "unverified"},
        "discount_rate": {"low": 0.06, "likely": 0.08, "high": 0.10, "unit": "fraction",
                          "source": "owner's required return", "verification": "unverified"},
        "rent_growth": {"low": 0.01, "likely": 0.025, "high": 0.035, "unit": "fraction_per_year"},
        "expense_growth": {"low": 0.02, "likely": 0.03, "high": 0.04, "unit": "fraction_per_year"},
        "loan_amount": 0,
        "interest_rate": {"low": 0.065, "likely": 0.075, "high": 0.085, "unit": "fraction"},
        "loan_term_years": 20,
        "exit_cap_rate": 0,
    },
}


# ----------------------------------------------------------------------------- finance primitives
def npv(rate: float, cashflows: list[float]) -> float:
    """NPV with cashflows[0] at t=0 (undiscounted)."""
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(cashflows))


def irr(cashflows: list[float], lo: float = -0.99, hi: float = 1.0, tol: float = 1e-7) -> float | None:
    """IRR by bisection. Returns None if there is no sign change (no unique IRR in [lo, hi])."""
    f_lo, f_hi = npv(lo, cashflows), npv(hi, cashflows)
    while f_lo * f_hi > 0 and hi < 100:
        hi *= 2
        f_hi = npv(hi, cashflows)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid, cashflows)
        if abs(f_mid) < tol:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def payback_years(cashflows: list[float], rate: float | None = None) -> float | None:
    """Simple (rate None) or discounted payback, interpolated within the year. None if never."""
    cum = 0.0
    for t, cf in enumerate(cashflows):
        v = cf if rate is None else cf / (1 + rate) ** t
        prev = cum
        cum += v
        if t > 0 and cum >= 0 > prev:
            return t - 1 + (-prev / v if v else 0)
    return None


def annual_debt_service(principal: float, rate: float, years: int) -> float:
    if principal <= 0:
        return 0.0
    if rate == 0:
        return principal / years
    return principal * rate / (1 - (1 + rate) ** -years)


def loan_balance(principal: float, rate: float, years: int, after_years: int) -> float:
    if principal <= 0:
        return 0.0
    pmt = annual_debt_service(principal, rate, years)
    if rate == 0:
        return max(principal - pmt * after_years, 0.0)
    return max(principal * (1 + rate) ** after_years - pmt * ((1 + rate) ** after_years - 1) / rate, 0.0)


# ----------------------------------------------------------------------------- model
def pick(assumptions: dict, case: str) -> dict:
    """Resolve each assumption to a number for a case: likely | pessimistic | optimistic."""
    out = dict(DEFAULTS)
    for key, spec in assumptions.items():
        if isinstance(spec, dict):
            if case == "likely" or key in FIXED:
                level = "likely"
            elif case == "pessimistic":
                level = "low" if key in INCOME_SIDE else "high"
            else:
                level = "high" if key in INCOME_SIDE else "low"
            val = spec.get(level, spec.get("likely"))
        else:
            val = spec
        if val is None:
            raise ValueError(f"assumption '{key}' is null for case '{case}': supply a sourced value or a "
                             f"labelled estimate; the model will not guess")
        out[key] = float(val)
    missing = [k for k in REQUIRED if k not in out]
    if missing:
        raise ValueError(f"missing required assumptions: {missing}")
    return out


def cashflows(v: dict, horizon: int) -> dict:
    equity = v["total_cost"] - v["loan_amount"]
    term = int(v["loan_term_years"])
    ds = annual_debt_service(v["loan_amount"], v["interest_rate"], term)
    flows, nois = [-equity], []
    for t in range(1, horizon + 1):
        gpr = v["monthly_rent"] * 12 * (1 + v["rent_growth"]) ** (t - 1)
        egi = gpr * (1 - v["vacancy_rate"])
        opex = v["opex_annual"] * (1 + v["expense_growth"]) ** (t - 1)
        noi = egi - opex
        nois.append(noi)
        flows.append(noi - (ds if t <= term else 0.0))
    reversion = 0.0
    if v["exit_cap_rate"] > 0:
        noi_next = (v["monthly_rent"] * 12 * (1 + v["rent_growth"]) ** horizon * (1 - v["vacancy_rate"])
                    - v["opex_annual"] * (1 + v["expense_growth"]) ** horizon)
        price = noi_next / v["exit_cap_rate"]
        reversion = price * (1 - v["sale_cost_pct"]) - loan_balance(v["loan_amount"], v["interest_rate"], term, horizon)
        flows[-1] += reversion
    return {"flows": flows, "nois": nois, "debt_service": ds, "equity": equity, "reversion": reversion}


def metrics(v: dict, horizon: int) -> dict:
    cf = cashflows(v, horizon)
    flows = cf["flows"]
    noi1 = cf["nois"][0]
    r = irr(flows)
    return {
        "equity_invested": round(cf["equity"]),
        "noi_year1": round(noi1),
        "cash_flow_year1": round(flows[1] - (cf["reversion"] if horizon == 1 else 0)),
        "yield_on_cost": round(noi1 / v["total_cost"], 4) if v["total_cost"] else None,
        "cash_on_cash_year1": round((flows[1] - (cf["reversion"] if horizon == 1 else 0)) / cf["equity"], 4) if cf["equity"] > 0 else None,
        "dscr_year1": round(noi1 / cf["debt_service"], 2) if cf["debt_service"] else None,
        "npv": round(npv(v["discount_rate"], flows)),
        "irr": round(r, 4) if r is not None else None,
        "payback_years": _r(payback_years(flows)),
        "discounted_payback_years": _r(payback_years(flows, v["discount_rate"])),
        "reversion": round(cf["reversion"]),
    }


def _r(x):
    return round(x, 1) if x is not None else None


def tornado(assumptions: dict, horizon: int) -> list[dict]:
    base_v = pick(assumptions, "likely")
    base = metrics(base_v, horizon)["npv"]
    rows = []
    for key, spec in assumptions.items():
        if not isinstance(spec, dict) or spec.get("low") is None or spec.get("high") is None:
            continue
        if spec["low"] == spec["high"]:
            continue
        res = {}
        for level in ("low", "high"):
            v = dict(base_v)
            v[key] = float(spec[level])
            res[level] = metrics(v, horizon)["npv"]
        rows.append({"assumption": key, "low_value": spec["low"], "high_value": spec["high"],
                     "npv_at_low": res["low"], "npv_at_high": res["high"],
                     "swing": abs(res["high"] - res["low"]), "base_npv": base})
    return sorted(rows, key=lambda r: -r["swing"])


def grid(assumptions: dict, horizon: int, a: str, b: str, steps: int = 5) -> dict:
    base_v = pick(assumptions, "likely")

    def axis(key):
        s = assumptions[key]
        lo, hi = float(s["low"]), float(s["high"])
        return [lo + (hi - lo) * i / (steps - 1) for i in range(steps)]

    xs, ys = axis(a), axis(b)
    table = []
    for y in ys:
        row = []
        for x in xs:
            v = dict(base_v)
            v[a], v[b] = x, y
            row.append(metrics(v, horizon)["npv"])
        table.append(row)
    return {"x": a, "y": b, "x_values": xs, "y_values": ys, "npv": table}


def register_warnings(assumptions: dict) -> list[str]:
    w = []
    for key, spec in assumptions.items():
        if isinstance(spec, dict):
            if not spec.get("source"):
                w.append(f"{key}: no source recorded")
            if spec.get("verification") in (None, "unverified", "estimate", "founder_estimate"):
                w.append(f"{key}: verification is '{spec.get('verification')}' - label results accordingly")
            lo, li, hi = spec.get("low"), spec.get("likely"), spec.get("high")
            if None not in (lo, li, hi) and not (lo <= li <= hi):
                w.append(f"{key}: expected low <= likely <= high, got {lo}, {li}, {hi}")
        elif key not in ("loan_term_years",):
            w.append(f"{key}: bare number (no range, source or verification)")
    return w


def run(model: dict, grid_keys: list[str] | None = None) -> dict:
    horizon = int(model.get("horizon_years", 10))
    a = model["assumptions"]
    out = {"name": model.get("name", ""), "horizon_years": horizon,
           "scenarios": {c: metrics(pick(a, c), horizon) for c in ("pessimistic", "likely", "optimistic")},
           "cashflows_likely": [round(x) for x in cashflows(pick(a, "likely"), horizon)["flows"]],
           "tornado": tornado(a, horizon), "warnings": register_warnings(a)}
    if grid_keys:
        out["grid"] = grid(a, horizon, *grid_keys)
    return out


# ----------------------------------------------------------------------------- report
def fmt(x, kind="usd"):
    if x is None:
        return "n/a (never / undefined)"
    if kind == "pct":
        return f"{x * 100:.1f}%"
    if kind == "yrs":
        return f"{x:.1f} yrs"
    if kind == "x":
        return f"{x:.2f}x"
    return f"${x:,.0f}"


def markdown(r: dict) -> str:
    rows = [("NPV", "npv", "usd"), ("IRR", "irr", "pct"), ("Payback", "payback_years", "yrs"),
            ("Discounted payback", "discounted_payback_years", "yrs"), ("Equity invested", "equity_invested", "usd"),
            ("NOI, year 1", "noi_year1", "usd"), ("Cash flow, year 1", "cash_flow_year1", "usd"),
            ("Yield on cost", "yield_on_cost", "pct"), ("Cash-on-cash, yr 1", "cash_on_cash_year1", "pct"),
            ("DSCR, yr 1", "dscr_year1", "x"), ("Sale value (net)", "reversion", "usd")]
    s = r["scenarios"]
    lines = [f"# Pro forma: {r['name']}", f"Horizon: {r['horizon_years']} years. Before income taxes.", "",
             "| Metric | Pessimistic | Likely | Optimistic |", "|---|---|---|---|"]
    for label, key, kind in rows:
        lines.append(f"| {label} | {fmt(s['pessimistic'][key], kind)} | {fmt(s['likely'][key], kind)} | {fmt(s['optimistic'][key], kind)} |")
    lines += ["", "## Sensitivity (one assumption at a time, others at likely; sorted by NPV swing)",
              "| Assumption | Low -> NPV | High -> NPV | Swing |", "|---|---|---|---|"]
    for t in r["tornado"]:
        lines.append(f"| {t['assumption']} | {t['low_value']} -> {fmt(t['npv_at_low'])} | {t['high_value']} -> {fmt(t['npv_at_high'])} | {fmt(t['swing'])} |")
    if "grid" in r:
        g = r["grid"]
        lines += ["", f"## NPV grid: {g['y']} (rows) x {g['x']} (columns)",
                  "| " + g["y"] + " \\ " + g["x"] + " | " + " | ".join(f"{x:,.6g}" for x in g["x_values"]) + " |",
                  "|---" * (len(g["x_values"]) + 1) + "|"]
        for y, row in zip(g["y_values"], g["npv"]):
            lines.append(f"| {y:,.6g} | " + " | ".join(fmt(v) for v in row) + " |")
    lines += ["", "## Likely-case cash flows (t=0 is equity in)", ", ".join(f"{x:,}" for x in r["cashflows_likely"])]
    if r["warnings"]:
        lines += ["", "## Assumption register warnings"] + [f"- {w}" for w in r["warnings"]]
    return "\n".join(lines)


def load(path: str) -> dict:
    text = Path(path).read_text()
    if path.endswith((".yaml", ".yml")):
        import yaml  # optional dependency
        return yaml.safe_load(text)
    return json.loads(text)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", nargs="?")
    p.add_argument("--example", action="store_true", help="print an example input JSON")
    p.add_argument("--json", action="store_true", help="output JSON instead of markdown")
    p.add_argument("--grid", help="two assumption ids, comma-separated, for an NPV grid")
    a = p.parse_args(argv)
    if a.example:
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    if not a.input:
        p.error("input file required (or --example)")
    model = load(a.input)
    try:
        res = run(model, a.grid.split(",") if a.grid else None)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=2) if a.json else markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
