"""Smoke / regression test for the permit validation (validation/run_validation.py) on a tiny subset.

Permits whose ADU the engine agreed with in the full run (docs/validation.md) must keep agreeing; known
'can't tell' cases must stay categorized (not crash). Skipped when PostGIS is not loaded.
"""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

pytestmark = pytest.mark.db

SCRIPT = Path(__file__).resolve().parents[1] / "validation" / "run_validation.py"
spec = importlib.util.spec_from_file_location("run_validation", SCRIPT)
rv = importlib.util.module_from_spec(spec)
sys.modules["run_validation"] = rv  # dataclasses need the module registered
spec.loader.exec_module(rv)

# permit -> expected outcome in the 2026-12-14 run
MUST_AGREE = ["BLDR2021-02512",  # 23 Alba St, RN-3, attached garage conversion
              "BLDR2024-04696",  # 42 Codman St, RN-1, new detached ADU (footprint check)
              "BLDR2024-04302"]  # 92 Luther St, Peaks Island IR-2
KNOWN_GAP = ["BLDR2024-04256"]   # 6 Samuel Rd, shoreland: null per-unit rule -> can't tell (allowed to improve)


def test_permit_selection():
    ps = rv.select_permits()
    assert len(ps) >= 30
    assert all(p.issue_date >= date(2022, 1, 1) for p in ps)
    nums = {p.permit_no for p in ps}
    assert set(MUST_AGREE + KNOWN_GAP) <= nums
    assert len(nums) == len(ps), "duplicate permit numbers"


def test_wilson_interval():
    lo, hi = rv.wilson(33, 38)
    assert 0.70 < lo < 0.76 and 0.93 < hi < 0.96


def test_subset_regression():
    subset = [p for p in rv.select_permits() if p.permit_no in MUST_AGREE + KNOWN_GAP]
    rows = {r["permit_no"]: r for r in rv.run(permits=subset)}
    for n in MUST_AGREE:
        r = rows[n]
        assert r["match_method"] == "point_in_parcel"
        assert r["outcome"] == "agree", f"{n} {r['address']}: engine no longer allows the permitted ADU ({r.get('category')}: {r.get('cause')})"
    for n in KNOWN_GAP:
        assert rows[n]["outcome"] in ("agree", "cant_tell"), rows[n]
        assert rows[n]["outcome"] != "engine_error"
    codman = rows["BLDR2024-04696"]
    assert codman["adu_type_effective"] == "detached_new"
    assert codman.get("fp_overlap_pct") is not None and 0 <= codman["fp_overlap_pct"] <= 100
