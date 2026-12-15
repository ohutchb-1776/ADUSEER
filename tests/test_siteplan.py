"""Tests for the preliminary site plan PDF generator (src/lotcheck/siteplan)."""

from __future__ import annotations

import copy
import glob
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon, box, mapping, shape

from lotcheck.siteplan import build_plan, generate_site_plan

ROOT = Path(__file__).resolve().parents[1]
LOT_FILES = sorted(glob.glob(str(ROOT / "web/public/data/lots/*.json")))
TO_LL = Transformer.from_crs(26856, 4326, always_xy=True)

# State plane origin near Portland's peninsula (EPSG:26856, US ft).
X0, Y0 = 2_910_000.0, 307_000.0


def _ll(geom):
    from shapely.ops import transform

    return mapping(transform(TO_LL.transform, geom))


def _pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    assert len(reader.pages) == 1
    return " ".join((p.extract_text() or "") for p in reader.pages)


def _norm(s: str) -> str:
    return " ".join(s.split())


def synthetic_report(width=60.0, depth=120.0, *, buildable=True, cap=600, lot_geom=None, permit_readiness=None):
    """A CONTRACT-shaped lot report for a width x depth ft rectangle; street along the south (bottom) edge."""
    lot = lot_geom if lot_geom is not None else box(X0, Y0, X0 + width, Y0 + depth)
    house = box(X0 + 15, Y0 + 25, X0 + 45, Y0 + 55)
    ba = box(X0 + 5, Y0 + 65, X0 + width - 5, Y0 + depth - 5) if buildable else None
    cit = lambda rid, sec: {"rule_id": rid, "code_section": sec, "source_url": "https://example.org", "verification": "primary_text"}
    # Ring order from shapely box(): starts at (maxx, miny) going counter-clockwise: right, top, left, bottom.
    lot_lines = None
    if lot_geom is None:
        lot_lines = [
            {"kind": "side", "street": None, "setback_ft": 5.0, "length_ft": depth},
            {"kind": "rear", "street": None, "setback_ft": 5.0, "length_ft": width},
            {"kind": "side", "street": None, "setback_ft": 5.0, "length_ft": depth},
            {"kind": "front", "street": "TEST ST", "setback_ft": 20.0, "length_ft": width},
        ]
    r = {
        "lot_id": "synthetic-1",
        "address": "1 Test St",
        "parcel_id": "999 A001001",
        "lot": {"geometry": _ll(lot), "area_sqft": round(lot.area), "frontage_ft": width, "is_corner": False},
        "zone": {"code": "RN-3", "name": "RN-3", "citation": cit("city_zone_permitted_dwelling_types", "Ch. 14, Table 6-A")},
        "overlays": [],
        "existing_buildings": [{"geometry": _ll(house), "footprint_sqft": round(house.area), "is_principal": True}],
        "answers": {
            "can_i": {"summary": "", "adu_allowed": True, "max_adus": 2, "max_total_units": 4, "confidence": 0.8,
                      "confidence_label": "high", "citations": [cit("city_adu_max_count", "Sec. 6.6.2(A)(3)")], "caveats": []},
            "where": {"summary": "", "buildable_area": _ll(ba) if ba is not None else None,
                      "buildable_area_sqft": round(ba.area) if ba is not None else 0,
                      "max_adu_footprint_sqft": cap if buildable else 0,
                      "setbacks_ft": {"front": 20, "side": 5, "rear": 5}, "max_lot_coverage_pct": 40, "max_height_ft": 18,
                      "max_adu_size_sqft": 900, "confidence": 0.7, "confidence_label": "medium",
                      "citations": [cit("city_adu_detached_setbacks", "Sec. 6.6.2(A)(8)"),
                                    cit("city_adu_detached_max_height", "Sec. 6.6.2(A)(7)")], "caveats": []},
            "cost": None, "earnings": None, "best_use": None, "permit_readiness": permit_readiness,
        },
        "warnings": [], "disclaimer": "Estimate only.", "generated_at": "2026-12-14T00:00:00+00:00", "data_versions": {},
    }
    if lot_lines is not None:
        r["lot"]["lot_lines"] = lot_lines
    return r


# ---------------------------------------------------------------- fixtures / exported lots


@pytest.mark.parametrize("path", LOT_FILES, ids=[Path(p).stem for p in LOT_FILES])
def test_fixture_lots_make_valid_pdf(path, tmp_path):
    report = json.loads(Path(path).read_text())
    out = tmp_path / f"{report['lot_id']}.pdf"
    generate_site_plan(report, out)
    assert out.read_bytes()[:5] == b"%PDF-"
    text = _norm(_pdf_text(out))
    assert "PRELIMINARY" in text and "NOT FOR CONSTRUCTION" in text
    assert "Lot Check Portland" in text
    assert report["address"] in text or report["address"].upper() in text


def test_fixture_set_is_present():
    assert len(LOT_FILES) >= 3


# ---------------------------------------------------------------- synthetic geometry


def test_rectangle_dimensions_and_street_labels(tmp_path):
    report = synthetic_report(60, 120)
    plan = build_plan(report)
    lengths = sorted(round(r.length, 1) for r in plan.runs)
    assert lengths == [60.0, 60.0, 120.0, 120.0]
    fronts = [r for r in plan.runs if r.kind == "front"]
    assert len(fronts) == 1 and fronts[0].street == "TEST ST" and not fronts[0].inferred
    # Front run is the southern edge.
    assert fronts[0].midpoint[1] == pytest.approx(Y0, abs=0.01)
    assert plan.lot_area_sqft == pytest.approx(7200, rel=1e-4)

    out = tmp_path / "rect.pdf"
    generate_site_plan(report, out)
    text = _norm(_pdf_text(out))
    assert "60.0'" in text and "120.0'" in text
    assert "TEST ST" in text


def test_rectangle_adu_fits_and_is_capped():
    report = synthetic_report(60, 120, cap=600)
    plan = build_plan(report)
    adu = plan.adu
    assert adu is not None
    assert adu.area_sqft <= 600 + 1e-6
    assert adu.area_sqft >= 500  # buildable is 50 x 50, so close to the cap
    assert plan.buildable.buffer(0.05).contains(adu.geom)
    # Axis aligned with the lot: width/depth are whole feet and match the polygon.
    assert adu.width_ft * adu.depth_ft == pytest.approx(adu.area_sqft)
    assert adu.geom.area == pytest.approx(adu.area_sqft, rel=1e-6)
    assert adu.house_distance_ft is not None and adu.house_distance_ft >= 10 - 0.01
    assert all(d.distance_ft >= 5 - 0.01 for d in adu.lot_line_distances)
    assert len(adu.lot_line_distances) >= 2


def test_adu_limited_by_buildable_when_cap_large():
    report = synthetic_report(60, 120, cap=5000)
    plan = build_plan(report)
    assert plan.adu is not None
    assert plan.adu.area_sqft <= 2500 + 1e-6  # buildable is 50 x 50


def test_banner_text_present(tmp_path):
    out = tmp_path / "b.pdf"
    generate_site_plan(synthetic_report(), out)
    text = _norm(_pdf_text(out))
    assert "PRELIMINARY — NOT FOR CONSTRUCTION" in text
    assert "not a survey" in text
    assert "licensed surveyor" in text
    assert "Portland Permitting & Inspections" in text


def test_null_buildable_area(tmp_path):
    report = synthetic_report(buildable=False)
    plan = build_plan(report)
    assert plan.adu is None
    out = tmp_path / "nb.pdf"
    generate_site_plan(report, out)
    text = _norm(_pdf_text(out))
    assert "No buildable area found" in text


def test_missing_citations_and_nulls(tmp_path):
    report = synthetic_report()
    report["zone"]["citation"] = None
    report["answers"]["where"]["citations"] = []
    report["answers"]["can_i"]["citations"] = None
    report["answers"]["where"]["max_height_ft"] = None
    report["answers"]["where"]["setbacks_ft"] = None
    del report["lot"]["lot_lines"]
    out = tmp_path / "mc.pdf"
    generate_site_plan(report, out)
    text = _norm(_pdf_text(out))
    assert "citation not in report" in text


def test_multipolygon_lot(tmp_path):
    a = box(X0, Y0, X0 + 50, Y0 + 100)
    b = box(X0 + 80, Y0, X0 + 120, Y0 + 40)
    report = synthetic_report(lot_geom=MultiPolygon([a, b]))
    plan = build_plan(report)
    assert len(plan.parts) == 2
    assert sorted(round(r.length) for r in plan.runs) == [40, 40, 40, 40, 50, 50, 100, 100]
    out = tmp_path / "mp.pdf"
    generate_site_plan(report, out)
    assert out.stat().st_size > 1000


def test_tiny_lot(tmp_path):
    report = synthetic_report(15, 25, buildable=False)
    report["existing_buildings"] = []
    out = tmp_path / "tiny.pdf"
    generate_site_plan(report, out)
    assert "PRELIMINARY" in _pdf_text(out)


def test_inferred_front_without_lot_lines():
    report = synthetic_report(60, 120)
    del report["lot"]["lot_lines"]
    plan = build_plan(report)
    fronts = [r for r in plan.runs if r.kind == "front"]
    assert len(fronts) == 1 and fronts[0].inferred
    # The front closest to the house (house is near the south edge).
    assert fronts[0].midpoint[1] == pytest.approx(Y0, abs=0.01)
    assert [r.kind for r in plan.runs if r.kind == "rear"] == ["rear"]


def test_permit_readiness_rendered(tmp_path):
    pr = {
        "summary": "Needs a historic review.", "status": "needs_info", "permit_path": [],
        "reviews_triggered": [{"type": "historic_coa", "why": "Lot is in a historic district", "citation": None}],
        "checklist": [
            {"id": "survey", "item": "Boundary survey", "status": "needed", "source": "owner", "note": "", "citation": None},
            {"id": "zone", "item": "Zone allows ADU", "status": "have", "source": "rule", "note": "", "citation": None},
        ],
        "fees_estimate": None, "site_plan_pdf": None, "confidence": 0.5, "confidence_label": "medium", "caveats": [],
    }
    out = tmp_path / "pr.pdf"
    generate_site_plan(synthetic_report(permit_readiness=pr), out)
    text = _norm(_pdf_text(out))
    assert "historic_coa" in text or "Historic" in text
    assert "Boundary survey" in text
    assert "needs_info" in text or "Needs info" in text


def test_permit_readiness_null_is_noted(tmp_path):
    out = tmp_path / "prn.pdf"
    generate_site_plan(synthetic_report(), out)
    assert "not yet available" in _norm(_pdf_text(out))


def test_overlay_with_geometry(tmp_path):
    report = synthetic_report()
    lot = box(X0, Y0, X0 + 60, Y0 + 120)
    report["overlays"] = [{"type": "flood", "name": "AE zone", "effect": "Flood permit", "citation": None,
                           "geometry": _ll(box(X0 - 10, Y0 + 90, X0 + 70, Y0 + 140))},
                          {"type": "historic", "name": "West End", "effect": "CoA", "citation": None}]
    out = tmp_path / "ov.pdf"
    generate_site_plan(report, out)
    text = _norm(_pdf_text(out))
    assert "AE zone" in text and "West End" in text
    assert lot.area > 0


def test_cli(tmp_path):
    src = tmp_path / "lot.json"
    src.write_text(json.dumps(synthetic_report()))
    out = tmp_path / "cli.pdf"
    res = subprocess.run([sys.executable, "-m", "lotcheck.siteplan", str(src), "-o", str(out)],
                         capture_output=True, text=True, cwd=ROOT)
    assert res.returncode == 0, res.stderr
    assert out.read_bytes()[:5] == b"%PDF-"


def test_report_not_mutated():
    report = synthetic_report()
    before = copy.deepcopy(report)
    build_plan(report)
    assert report == before


def test_geometry_roundtrip_sanity():
    # Guard on the helper itself: the synthetic lot reprojects back to a 60 x 120 ft rectangle.
    from shapely.ops import transform

    back = transform(Transformer.from_crs(4326, 26856, always_xy=True).transform,
                     shape(synthetic_report()["lot"]["geometry"]))
    assert back.area == pytest.approx(7200, rel=1e-6)
    assert isinstance(back, Polygon)


def test_plan_draws_engine_proposed_adu_size_not_cap(tmp_path):
    """Audit 2026-12-15: the plan draws the engine's proposed (priced) ADU size, so it matches the cost section,
    and labels the ADU size cap as an estimate when the engine says so."""
    report = synthetic_report(60, 120, cap=1500)
    report["answers"]["where"]["proposed_adu"] = {"footprint_sqft": 400}
    report["answers"]["where"]["max_adu_size_sqft"] = 1500
    report["answers"]["where"]["max_adu_size_is_estimate"] = True
    plan = build_plan(report)
    assert plan.adu is not None and plan.adu.area_sqft <= 400 + 1e-6
    out = tmp_path / "p.pdf"
    generate_site_plan(report, out)
    assert "estimate" in _pdf_text(out).lower()
