"""Real Portland ADU permit timelines and values, from the city's "Units Constructed (2015-2025)" layer.

Citywide benchmarks are the same for every lot, so the packer stores them once (shared dictionary) and adds them
to each report as `permit_benchmarks`. The ADU type of each record comes from the hand-coded list in
validation/run_validation.py (ADU_TYPE), with its text fallback for records not in that list.

Durations:
  apply_to_issue      Permit_Apply_Date -> Permit_Issue_Date (city review)
  issue_to_complete   Permit_Issue_Date -> completion (finalize or CO date, as the city records it)
Valuation is the value declared on the permit, which is usually below the full project cost.
"""

from __future__ import annotations

import importlib.util
import json
import re
import statistics
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

from lotcheck.pipeline.config import REPO_ROOT

from .neighborhood import ADU_TEXT, PERMITS, SOURCE

TYPE_LABELS = {
    "detached_new": "New detached ADU",
    "detached_conversion": "Garage or outbuilding conversion",
    "attached_or_internal": "Attached, basement or attic ADU",
}


@lru_cache(maxsize=1)
def _validation():
    spec = importlib.util.spec_from_file_location("run_validation", REPO_ROOT / "validation" / "run_validation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["run_validation"] = mod  # dataclasses look the module up by name
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _money(v) -> float | None:
    s = str(v or "").split(";")[0].replace(",", "").replace("$", "").strip()
    try:
        x = float(s)
    except ValueError:
        return None
    return x if x > 0 else None


def _q(vals: list[float]) -> dict | None:
    if not vals:
        return None
    vals = sorted(vals)
    qs = statistics.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0]] * 3
    return {"median": round(statistics.median(vals)), "p25": round(qs[0]), "p75": round(qs[2]), "n": len(vals)}


def load_records(path: Path = PERMITS) -> list[dict]:
    v = _validation()
    out, seen = [], set()
    for f in json.loads(path.read_text())["features"]:
        p = f["properties"]
        desc = " ".join(str(p.get(k) or "") for k in ("Permit_Description", "F_Project_Name_or__Description", "Notes"))
        if not (int(p.get("ADU") or 0) or ADU_TEXT.search(desc)):
            continue
        num = re.split(r"\s+Building", " ".join(str(p.get("Permit__Application__Number") or "").split()))[0].strip()
        if num in seen:
            continue
        seen.add(num)
        typ = (v.ADU_TYPE.get(num) or v._type_from_text(desc))[0]
        applied = v._first_date(p.get("Permit_Apply_Date"))
        issued = v._first_date(p.get("Permit_Issue_Date"))
        done = v._first_date(p.get("Completion_Date__Either_Finalize_Date_or_other_Date_as_available"))
        out.append({"permit": num, "type": typ, "applied": applied, "issued": issued, "completed": done,
                    "valuation": _money(p.get("Permit_Valuation"))})
    return out


def _days(a: date | None, b: date | None) -> int | None:
    if a and b and b >= a:
        return (b - a).days
    return None


def benchmarks(records: list[dict] | None = None, recent_since: date = date(2022, 1, 1)) -> dict:
    recs = load_records() if records is None else records
    ai = [d for r in recs if (d := _days(r["applied"], r["issued"])) is not None]
    ic = [d for r in recs if (d := _days(r["issued"], r["completed"])) is not None]
    ac = [d for r in recs if (d := _days(r["applied"], r["completed"])) is not None]
    recent = [d for r in recs if r["issued"] and r["issued"] >= recent_since
              and (d := _days(r["applied"], r["issued"])) is not None]
    by_type = []
    for t, label in TYPE_LABELS.items():
        rs = [r for r in recs if r["type"] == t]
        if not rs:
            continue
        by_type.append({
            "type": t, "label": label, "count": len(rs),
            "apply_to_issue_days": _q([d for r in rs if (d := _days(r["applied"], r["issued"])) is not None]),
            "valuation": _q([r["valuation"] for r in rs if r["valuation"]]),
        })
    years: dict[int, int] = {}
    for r in recs:
        if r["issued"]:
            years[r["issued"].year] = years.get(r["issued"].year, 0) + 1
    return {
        "permits": len(recs),
        "apply_to_issue_days": _q(ai),
        "apply_to_issue_days_since_2022": _q(recent),
        "issue_to_complete_days": _q(ic),
        "apply_to_complete_days": _q(ac),
        "by_type": by_type,
        "issued_by_year": [{"year": y, "count": years[y]} for y in sorted(years)],
        "source": SOURCE,
        "note": "Days are calendar days. Completion is the finalize or certificate-of-occupancy date the city "
                "recorded. Valuation is the value declared on the permit, usually below the full project cost.",
    }
