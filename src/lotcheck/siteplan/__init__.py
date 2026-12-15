"""Preliminary site plan PDF for a CONTRACT lot report (v1.1 permit readiness).

    from lotcheck.siteplan import generate_site_plan
    generate_site_plan(report_dict, "web/public/data/plans/<lot_id>.pdf")
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from .geometry import SitePlan, build_plan
from .render import BANNER, render_pdf

__all__ = ["BANNER", "SitePlan", "build_plan", "generate_site_plan"]


def generate_site_plan(report: dict, out_path, paper: str = "letter", generated_on: dt.date | None = None) -> Path:
    """Write a one-page preliminary site plan PDF for `report` to `out_path`. Returns the path."""
    plan = build_plan(report)
    return render_pdf(plan, report, out_path, paper=paper, generated_on=generated_on)
