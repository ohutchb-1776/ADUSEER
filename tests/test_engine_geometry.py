"""Buildable-area geometry on synthetic lots (spec §6.2, AC-06..AC-11). No database needed."""

import pytest
from shapely.geometry import LineString, box

from lotcheck.engine.geometry import (Constraint, Edge, classify_edges, compute_buildable, front_exclusion,
                                      limiting_keys)


def square_edges(size=100.0, fronts=("S",)):
    """Edges of a size x size square lot at the origin. Front street(s) on the named sides."""
    sides = {
        "S": LineString([(0, 0), (size, 0)]),
        "E": LineString([(size, 0), (size, size)]),
        "N": LineString([(size, size), (0, size)]),
        "W": LineString([(0, size), (0, 0)]),
    }
    names = {"S": "SOUTH ST", "E": "EAST ST", "N": "NORTH ST", "W": "WEST ST"}
    return [Edge(geom=g, is_front=k in fronts, street=names[k] if k in fronts else None) for k, g in sides.items()]


def assign(edges, f, s, r, corner=None):
    for e in edges:
        e.setback_ft = {"front": f, "side": s, "rear": r, "corner_side": corner if corner is not None else f,
                        "through_rear": r}[e.kind]
    return edges


def frontage(edges):
    out = {}
    for e in edges:
        if e.is_front:
            out[e.street] = out.get(e.street, 0) + e.geom.length
    return out


def test_ac06_setback_envelope_area():
    lot = box(0, 0, 100, 100)
    f, s, r = 20.0, 5.0, 10.0
    edges, front = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    assert front == "SOUTH ST"
    assert {e.kind for e in edges} == {"front", "side", "rear"}
    assign(edges, f, s, r)
    res = compute_buildable(lot, edges, [], min_width_ft=12, min_component_sqft=190)
    assert res.area_sqft == pytest.approx((100 - f - r) * (100 - 2 * s), abs=1)


def test_rear_is_opposite_and_parallel_to_front():
    lot = box(0, 0, 100, 100)
    edges, _ = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    kinds = {e.geom.coords[0]: e.kind for e in edges}
    assert kinds[(100.0, 100.0)] == "rear"  # the north edge starts at (100,100)


def test_ac07_corner_lot_both_streets_buffered():
    lot = box(0, 0, 100, 60)
    edges = [Edge(LineString([(0, 0), (100, 0)]), True, "LONG ST"),
             Edge(LineString([(100, 0), (100, 60)]), True, "SHORT ST"),
             Edge(LineString([(100, 60), (0, 60)])), Edge(LineString([(0, 60), (0, 0)]))]
    edges, front = classify_edges(lot, edges, "LONG ST", True, frontage(edges))
    # Portland Sec. 7.2: the FRONT of a corner lot is the shorter street line
    assert front == "SHORT ST"
    kinds = {e.street: e.kind for e in edges if e.is_front}
    assert kinds == {"SHORT ST": "front", "LONG ST": "corner_side"}
    assign(edges, f=15, s=5, r=5, corner=10)
    res = compute_buildable(lot, edges, [], min_width_ft=0, min_component_sqft=None)
    # x from 5 (rear, west... west is the far side from SHORT ST) to 100-15; y from 10 (corner side) to 60-5
    assert res.area_sqft == pytest.approx((100 - 15 - 5) * (60 - 10 - 5), abs=1)


def test_ac08_front_exclusion_has_no_overlap_with_buildable():
    lot = box(0, 0, 100, 150)
    edges, _ = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    edges = [Edge(LineString([(0, 0), (100, 0)]), True, "SOUTH ST"), Edge(LineString([(100, 0), (100, 150)])),
             Edge(LineString([(100, 150), (0, 150)])), Edge(LineString([(0, 150), (0, 0)]))]
    edges, _ = classify_edges(lot, edges, "SOUTH ST", False, {"SOUTH ST": 100})
    assign(edges, 10, 5, 5)
    house = box(30, 40, 70, 70)
    fx = front_exclusion(lot, house, [e for e in edges if e.kind == "front"])
    assert fx.area == pytest.approx(40 * 40, rel=0.01)  # 40 wide, from y=0 to y=40
    res = compute_buildable(lot, edges, [Constraint("building_separation", "sep", house.buffer(10)),
                                         Constraint("front_exclusion", "front", fx)], 12, 190)
    assert res.area_sqft > 0
    assert res.area.intersection(fx).area < 0.5


def test_ac09_separation_from_buildings():
    lot = box(0, 0, 100, 100)
    edges, _ = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    assign(edges, 20, 5, 5)
    sheds = [box(10, 60, 20, 70), box(60, 30, 80, 50)]
    S = 10.0
    from shapely.ops import unary_union
    res = compute_buildable(lot, edges, [Constraint("building_separation", "sep", unary_union([b.buffer(S) for b in sheds]))], 12, 190)
    for b in sheds:
        assert res.area.distance(b) >= S - 0.5


def test_ac10_everything_removed():
    lot = box(0, 0, 30, 30)
    edges, _ = classify_edges(lot, square_edges(30), "SOUTH ST", False, {"SOUTH ST": 30})
    assign(edges, 15, 5, 10)
    res = compute_buildable(lot, edges, [], 12, 190)
    assert res.area_sqft == 0
    assert res.area.is_empty
    assert max(res.steps, key=lambda s: s["removed_sqft"])["key"] == "setback_front"


def test_min_width_drops_slivers():
    lot = box(0, 0, 100, 100)
    edges, _ = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    assign(edges, 20, 5, 5)
    # a building leaves a 6 ft strip on the east side: narrower than 12 ft -> removed
    wall = box(5, 20, 89, 95)
    res = compute_buildable(lot, edges, [Constraint("building_separation", "sep", wall)], 12, 190)
    assert res.area_sqft == 0


def test_limiting_keys_detects_only_binding_constraints():
    lot = box(0, 0, 100, 100)
    edges, _ = classify_edges(lot, square_edges(), "SOUTH ST", False, {"SOUTH ST": 100})
    assign(edges, 20, 5, 5)
    far_away = box(200, 200, 210, 210)  # outside the lot: never binding
    cons = [Constraint("building_separation", "sep", far_away)]
    res = compute_buildable(lot, edges, cons, 12, 190)
    lim = limiting_keys(lot, edges, cons, 12, 190, res)
    assert "building_separation" not in lim
    assert {"setback_front", "setback_side", "setback_rear"} <= set(lim)
