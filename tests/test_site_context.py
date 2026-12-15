"""Slope summary (lotcheck.export.slope, numpy part only) and permit benchmarks (lotcheck.export.permits)."""

from datetime import date

import numpy as np

from lotcheck.export.permits import benchmarks
from lotcheck.export.slope import plane_grade_pct, risk_level, slope_pct, summarise


def test_plane_grade_and_slope_of_a_tilted_plane():
    y, x = np.mgrid[0:20, 0:20].astype(float) * 2.0  # 2 m cells
    z = 0.12 * x  # 12 % grade
    s = slope_pct(z, 2.0)
    assert np.allclose(s, 12.0)
    assert abs(plane_grade_pct(x.ravel(), y.ravel(), z.ravel()) - 12.0) < 1e-6
    out = summarise(s.ravel(), z.ravel(), x.ravel(), y.ravel())
    assert out["risk"] == "moderate" and out["grade_pct"] == 12.0
    assert out["relief_ft"] == round(0.12 * 38 * 3.28084, 1)


def test_a_wall_does_not_make_a_flat_yard_steep():
    y, x = np.mgrid[0:20, 0:20].astype(float) * 2.0
    z = np.where(x < 2.5, 2.0, 0.0)  # 2 m wall along one edge, flat elsewhere
    s = slope_pct(z, 2.0)
    out = summarise(s.ravel(), z.ravel(), x.ravel(), y.ravel())
    assert out["risk"] in ("flat", "gentle")


def test_risk_levels():
    assert risk_level(3, 0) == "flat"
    assert risk_level(7, 0.2) == "gentle"
    assert risk_level(12, 0.2) == "moderate"
    assert risk_level(12, 0.6) == "steep"
    assert risk_level(20, 0) == "steep"


def test_permit_benchmarks_from_city_layer():
    b = benchmarks()
    assert b["permits"] >= 50
    ai = b["apply_to_issue_days"]
    assert 20 < ai["median"] < 200 and ai["p25"] <= ai["median"] <= ai["p75"]
    assert {t["type"] for t in b["by_type"]} >= {"detached_new", "attached_or_internal"}
    assert sum(y["count"] for y in b["issued_by_year"]) <= b["permits"]


def test_permit_benchmarks_math():
    recs = [{"permit": str(i), "type": "detached_new", "applied": date(2023, 1, 1), "issued": date(2023, 1, 1 + d),
             "completed": None, "valuation": 100000.0 * (i + 1)} for i, d in enumerate([10, 20, 30])]
    b = benchmarks(recs)
    assert b["apply_to_issue_days"] == {"median": 20, "p25": 15, "p75": 25, "n": 3}
    assert b["issue_to_complete_days"] is None
    assert b["by_type"][0]["valuation"]["median"] == 200000
