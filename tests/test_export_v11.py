"""Export v1.1: site plan PDF hook + schema for best_use / permit_readiness. No database."""

import copy

from lotcheck.engine.engine import evaluate
from lotcheck.export import validate_report
from lotcheck.export.__main__ import attach_site_plan
from test_engine_rules import ctx, make_lot  # noqa: F401 (fixture)


def test_attach_site_plan_sets_web_path(ctx, tmp_path):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    calls = []

    def fake_gen(report, path):
        calls.append(path)
        path.write_bytes(b"%PDF-1.4 fake")

    web = attach_site_plan(r, tmp_path, fake_gen)
    assert web == f"/data/plans/{r['lot_id']}.pdf"
    assert (tmp_path / "plans" / f"{r['lot_id']}.pdf").exists() and calls
    assert r["answers"]["permit_readiness"]["site_plan_pdf"] == web
    assert validate_report(r) == []


def test_missing_siteplan_leaves_null(ctx, tmp_path):
    r = evaluate(make_lot(), ctx).report
    assert attach_site_plan(r, tmp_path, None) is None
    assert r["answers"]["permit_readiness"]["site_plan_pdf"] is None


def test_schema_rejects_bad_v11_values(ctx):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    bad = copy.deepcopy(r)
    bad["answers"]["permit_readiness"]["status"] = "approved"
    assert validate_report(bad)
    bad = copy.deepcopy(r)
    bad["answers"]["best_use"]["options"][0]["id"] = "triplex"
    assert validate_report(bad)
    bad = copy.deepcopy(r)
    opts = bad["answers"]["best_use"]["options"]
    low = next((o for o in opts if o["confidence"] < 0.5), None)
    if low:
        bad["answers"]["best_use"]["recommended_option_id"] = low["id"]
        assert any("recommended option" in e for e in validate_report(bad))
    nulls = copy.deepcopy(r)
    nulls["answers"]["best_use"] = None
    nulls["answers"]["permit_readiness"] = None
    assert validate_report(nulls) == []


def test_site_plan_marks_checklist_have(ctx, tmp_path):
    r = evaluate(make_lot(w=100, d=200), ctx).report
    attach_site_plan(r, tmp_path, lambda rep, path: path.write_bytes(b"%PDF"))
    item = next(c for c in r["answers"]["permit_readiness"]["checklist"] if c["id"] == "site_plan_preliminary")
    assert item["status"] == "have"


def test_no_site_plan_when_nothing_to_draw(ctx, tmp_path):
    # spec FR-G7: no buildable area and no allowed option -> null PDF, checklist blocker
    r = evaluate(make_lot(w=100, d=200), ctx).report
    r["answers"]["where"]["buildable_area_sqft"] = 0
    for o in r["answers"]["best_use"]["options"]:
        o["allowed"] = False
    assert attach_site_plan(r, tmp_path, lambda rep, path: path.write_bytes(b"%PDF")) is None
    pr = r["answers"]["permit_readiness"]
    assert pr["site_plan_pdf"] is None and not (tmp_path / "plans").exists()
    assert next(c for c in pr["checklist"] if c["id"] == "site_plan_preliminary")["status"] == "blocker"
