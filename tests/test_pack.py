"""Packing (lotcheck.export.pack) is lossless apart from geometry simplification; neighborhood context."""

import copy

from lotcheck.export.neighborhood import add_neighborhood
from lotcheck.export.pack import expand, pack, shard_key, simplify_geom, simplify_report

CIT = {"rule_id": "city_zone_rn3_front_setback", "code_section": "Sec. 14-110", "source_url": "https://example.org/x",
       "verification": "primary_text", "quote": "A long repeated quotation from the land use code text."}


def _report(lid, street, area, detached=True):
    ring = [[-70.3 + i * 1e-7, 43.6 + (i % 2) * 1e-7] for i in range(30)] + [[-70.3, 43.6]]
    return {
        "lot_id": lid, "address": f"{lid} {street}",
        "lot": {"area_sqft": area * 2, "front_streets": [{"street": street}],
                "geometry": {"type": "Polygon", "coordinates": [ring]}},
        "answers": {
            "can_i": {"adu_allowed": True, "citations": [CIT], "summary": f"unique summary for {lid}"},
            "where": {"buildable_area_sqft": area, "citations": [CIT, CIT],
                      "caveats": ["Setbacks are measured from the mapped lot line, which may differ from a survey."]},
            "best_use": {"options": [{"id": "adu_detached", "allowed": detached}]},
        },
    }


def test_shard_key():
    assert shard_key("256-B005001") == "256-B"
    assert shard_key("087-Z024001") == "087-Z"
    assert shard_key("odd id") == "odd"


def test_pack_roundtrip_is_lossless():
    reports = {f"1{i:02d}-A00{i}": _report(f"1{i:02d}-A00{i}", "MAIN ST", 1000 + i) for i in range(6)}
    simplified = {k: simplify_report(copy.deepcopy(v)) for k, v in reports.items()}
    values, packed = pack(copy.deepcopy(simplified))
    assert values, "repeated citations should go into the dictionary"
    for lid, r in packed.items():
        assert expand(r, values) == simplified[lid]
    assert len(str(packed)) < len(str(simplified))


def test_simplify_keeps_closed_ring():
    # A 1e-4 deg square whose bottom edge has 50 nearly collinear points.
    bottom = [[-70.3 + i * 2e-6, 43.6 + (i % 2) * 1e-7] for i in range(51)]
    ring = bottom + [[-70.2999, 43.6001], [-70.3, 43.6001], [-70.3, 43.6]]
    out = simplify_geom({"type": "Polygon", "coordinates": [ring]})["coordinates"][0]
    assert len(out) >= 4 and out[0] == out[-1]
    assert len(out) < len(ring)


def test_neighborhood_street_and_permits():
    reports = {
        "1-A1": _report("1-A1", "MAIN ST", 500),
        "1-A2": _report("1-A2", "MAIN ST", 1500, detached=False),
        "1-A3": _report("1-A3", "MAIN ST", 3000),
        "2-B1": _report("2-B1", "OAK ST", 900),
    }
    coords = {k: (-70.3, 43.6) for k in reports}
    permits = [{"address": "1 Near St", "year": 2024, "year_kind": "completed", "sqft": 600.0, "status": "Complete",
                "neighborhood": None, "lon": -70.3, "lat": 43.601},
               {"address": "9 Far St", "year": 2020, "year_kind": "completed", "sqft": None, "status": None,
                "neighborhood": None, "lon": -70.2, "lat": 43.7}]
    add_neighborhood(reports, coords, permits)
    st = reports["1-A3"]["neighborhood"]["street"]
    assert st["name"] == "Main St" and st["residential_lots"] == 3
    assert st["lots_where_detached_adu_fits"] == 2
    assert st["buildable_area_percentile"] == 100
    assert reports["1-A1"]["neighborhood"]["street"]["buildable_area_percentile"] == 0
    assert reports["2-B1"]["neighborhood"]["street"]["buildable_area_percentile"] is None
    near = reports["1-A1"]["neighborhood"]["nearby_adus"]
    assert near["count"] == 1 and near["nearest"][0]["address"] == "1 Near St"
    assert 300 < near["nearest"][0]["distance_ft"] < 400
    assert "lon" not in near["nearest"][0]


def test_finder_row_columns():
    from lotcheck.export.finder import COLUMNS, row

    r = _report("1-A1", "MAIN ST", 1200)
    r["zone"] = {"code": "RN-3"}
    r["overlays"] = [{"type": "historic"}, {"type": "island"}]
    r["answers"]["permit_readiness"] = {"status": "needs_info", "reviews_triggered": [{"type": "sewer_connection"}, {"type": "flood"}]}
    r["answers"]["best_use"]["options"][0].update(est_cost={"likely": 250000}, payback_years=15.04)
    out = dict(zip(COLUMNS, row(r, -70.1234567, 43.6)))
    assert out["zone"] == "RN-3" and out["buildable_sqft"] == 1200 and out["detached_ok"] is True
    assert out["detached_cost"] == 250000 and out["detached_payback_yrs"] == 15.0
    assert out["flags"] == ["flood", "historic", "island"]  # sewer_connection is on every lot, so left out
    assert out["lon"] == -70.123457 and out["permit_status"] == "needs_info"
