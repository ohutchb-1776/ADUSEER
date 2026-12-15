"""Buildable-area geometry (spec §6.2). Pure shapely, EPSG:26856 US survey feet.

Input lot lines arrive already flagged as front (street) or not by the pipeline; this module
classifies the rest as side/rear/corner-side, builds the setback envelope, subtracts buildings +
separation, the front-yard exclusion, overlay constraints and the minimum-width filter, and
records the area removed by each step.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import shapely
import shapely.errors
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

EMPTY = Polygon()


@dataclass
class Edge:
    geom: LineString
    is_front: bool = False
    street: str | None = None
    kind: str = "side"  # front | corner_side | rear | side | through_rear
    setback_ft: float | None = None
    front_source: str | None = None  # None (pipeline ROW test) | "centerline" (v1.1 fallback)


@dataclass
class Constraint:
    """A subtraction step. `geom` is subtracted from the envelope (None = nothing to subtract)."""

    key: str  # stable id used for 'what limited it' and tests
    label: str
    geom: BaseGeometry | None
    rule_ids: list[str] = field(default_factory=list)


@dataclass
class BuildableResult:
    area: BaseGeometry  # final buildable area (may be empty)
    area_sqft: float
    largest_component_sqft: float
    steps: list[dict]  # [{key, label, removed_sqft, rule_ids}]
    front_exclusion: BaseGeometry | None
    edges: list[Edge]


def _robust(op, a: BaseGeometry, b: BaseGeometry) -> BaseGeometry:
    """Overlay with a fallback for GEOS TopologyExceptions: repair, then snap both inputs to a 0.01 ft grid."""
    try:
        return op(a, b)
    except shapely.errors.GEOSException:
        return op(shapely.set_precision(shapely.make_valid(a), 0.01), shapely.set_precision(shapely.make_valid(b), 0.01))


def difference(a: BaseGeometry, b: BaseGeometry) -> BaseGeometry:
    return _robust(lambda x, y: x.difference(y), a, b)


def intersection(a: BaseGeometry, b: BaseGeometry) -> BaseGeometry:
    return _robust(lambda x, y: x.intersection(y), a, b)


def bearing(line: LineString) -> float:
    (x0, y0), (x1, y1) = line.coords[0], line.coords[-1]
    return math.degrees(math.atan2(x1 - x0, y1 - y0)) % 180.0


def angle_diff(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def as_polygonal(g: BaseGeometry | None) -> BaseGeometry:
    if g is None or g.is_empty:
        return EMPTY
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    if hasattr(g, "geoms"):
        polys = [p for p in g.geoms if p.geom_type in ("Polygon", "MultiPolygon")]
        return unary_union(polys) if polys else EMPTY
    return EMPTY


def classify_edges(lot: BaseGeometry, edges: list[Edge], primary_street: str | None,
                   is_corner: bool, frontage_by_street: dict[str, float]) -> tuple[list[Edge], str | None]:
    """Assign kind to each edge. Returns (edges, front_street).

    - Corner lot (Portland Sec. 7.2): the FRONT lot line is the shorter street line; the longer one is
      the corner side.
    - Otherwise the front is the address street if it has frontage, else the street with most frontage;
      other street lines are 'through_rear' (through lot: other frontage meets the rear setback).
    - Rear: non-street edges roughly parallel (<= 45 deg) to the front and in the far half of the lot.
    - Everything else: side.
    """
    streets = [s for s, f in sorted(frontage_by_street.items(), key=lambda kv: (-kv[1], kv[0])) if f > 0]
    if not streets:
        for e in edges:
            e.kind = "side"
        return edges, None
    if is_corner and len(streets) >= 2:
        big = [s for s in streets if frontage_by_street[s] >= 15]
        front_street = min(big or streets, key=lambda s: (frontage_by_street[s], s))
    elif primary_street and primary_street in frontage_by_street:
        front_street = primary_street
    else:
        front_street = streets[0]

    fronts = [e for e in edges if e.is_front and e.street == front_street]
    front_line = unary_union([e.geom for e in fronts])
    main_front = max(fronts, key=lambda e: e.geom.length)
    fb = bearing(main_front.geom)
    max_d = max((Point(c).distance(front_line) for c in _coords(lot)), default=0.0)
    for e in edges:
        if e.is_front:
            if e.street == front_street:
                e.kind = "front"
            elif is_corner:
                e.kind = "corner_side"
            else:
                e.kind = "through_rear"
            continue
        mid = e.geom.interpolate(0.5, normalized=True)
        far = mid.distance(front_line) >= 0.5 * max_d
        e.kind = "rear" if far and angle_diff(bearing(e.geom), fb) <= 45 else "side"
    return edges, front_street


def _coords(g: BaseGeometry):
    if g.geom_type == "Polygon":
        yield from g.exterior.coords
    elif hasattr(g, "geoms"):
        for p in g.geoms:
            yield from _coords(p)


def setback_strips(lot: BaseGeometry, edges: list[Edge], kinds: set[str] | None = None) -> BaseGeometry:
    """Union of flat-capped buffers of each edge by its setback, clipped to the lot."""
    parts = [e.geom.buffer(e.setback_ft, cap_style="flat", join_style="mitre")
             for e in edges if e.setback_ft and e.setback_ft > 0 and (kinds is None or e.kind in kinds)]
    if not parts:
        return EMPTY
    return intersection(unary_union(parts), lot)


def front_exclusion(lot: BaseGeometry, principal: BaseGeometry | None, front_edges: list[Edge]) -> BaseGeometry:
    """Region between the principal building and each front lot line: the footprint swept
    perpendicular to the front line until it meets the line (convex hull of footprint + translated
    footprint), clipped to the lot. Spec §6.2 step 5."""
    if principal is None or principal.is_empty or not front_edges:
        return EMPTY
    regions = []
    by_street: dict[str | None, list[Edge]] = {}
    for e in front_edges:
        by_street.setdefault(e.street, []).append(e)
    for es in by_street.values():
        line = unary_union([e.geom for e in es])
        main = max(es, key=lambda e: e.geom.length).geom
        (x0, y0), (x1, y1) = main.coords[0], main.coords[-1]
        L = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L  # unit normal; orient it toward the front line
        p_b, p_f = nearest_points(principal.centroid, line)
        if (p_f.x - p_b.x) * nx + (p_f.y - p_b.y) * ny < 0:
            nx, ny = -nx, -ny
        dist = principal.hausdorff_distance(line) + 5.0
        moved = affinity.translate(principal, nx * dist, ny * dist)
        regions.append(unary_union([principal, moved]).convex_hull)
    return as_polygonal(difference(intersection(unary_union(regions), lot), principal))


def min_width_filter(g: BaseGeometry, width_ft: float) -> BaseGeometry:
    if g.is_empty or not width_ft:
        return g
    h = width_ft / 2.0
    return as_polygonal(intersection(g.buffer(-h, join_style="mitre").buffer(h, join_style="mitre"), g))


def drop_small(g: BaseGeometry, min_sqft: float | None) -> BaseGeometry:
    if g.is_empty or not min_sqft:
        return g
    parts = list(g.geoms) if hasattr(g, "geoms") else [g]
    keep = [p for p in parts if p.area >= min_sqft]
    return unary_union(keep) if keep else EMPTY


def largest_component(g: BaseGeometry) -> BaseGeometry:
    if g.is_empty:
        return EMPTY
    parts = list(g.geoms) if hasattr(g, "geoms") else [g]
    return max(parts, key=lambda p: p.area)


def compute_buildable(lot: BaseGeometry, edges: list[Edge], constraints: list[Constraint],
                      min_width_ft: float | None, min_component_sqft: float | None,
                      skip: set[str] | None = None) -> BuildableResult:
    """Run §6.2 steps 3-7. `constraints` are applied in order after the setback envelope.
    `skip` omits constraint keys (and setback kinds 'setback_<kind>') to test which ones are limiting."""
    skip = skip or set()
    steps = []
    E = lot
    kinds = sorted({e.kind for e in edges if e.setback_ft})
    for kind in kinds:
        key = f"setback_{kind}"
        if key in skip:
            continue
        strip = setback_strips(lot, edges, {kind})
        before = E.area
        E = as_polygonal(difference(E, strip))
        steps.append({"key": key, "label": f"{kind.replace('_', ' ')} setback", "removed_sqft": round(before - E.area, 1)})
    fx = None
    for c in constraints:
        if c.key in skip or c.geom is None or c.geom.is_empty:
            continue
        if c.key == "front_exclusion":
            fx = c.geom
        before = E.area
        E = as_polygonal(difference(E, c.geom))
        steps.append({"key": c.key, "label": c.label, "removed_sqft": round(before - E.area, 1), "rule_ids": c.rule_ids})
    if "min_width" not in skip:
        before = E.area
        E = drop_small(min_width_filter(E, min_width_ft or 0), min_component_sqft)
        steps.append({"key": "min_width", "label": f"too narrow (< {min_width_ft:g} ft) or too small for an ADU",
                      "removed_sqft": round(before - E.area, 1)})
    E = as_polygonal(E)
    if not E.is_empty and E.geom_type == "Polygon":
        E = MultiPolygon([E])
    return BuildableResult(area=E, area_sqft=round(E.area, 1), largest_component_sqft=round(largest_component(E).area, 1),
                           steps=steps, front_exclusion=fx, edges=edges)


def limiting_keys(lot: BaseGeometry, edges: list[Edge], constraints: list[Constraint], min_width_ft, min_sqft,
                  base: BuildableResult, tol_sqft: float = 1.0) -> list[str]:
    """Keys whose removal would change the buildable area by more than tol (spec 4.3 'limiting')."""
    keys = [f"setback_{k}" for k in sorted({e.kind for e in edges if e.setback_ft})]
    keys += [c.key for c in constraints if c.geom is not None and not c.geom.is_empty]
    out = []
    for k in keys:
        alt = compute_buildable(lot, edges, constraints, min_width_ft, min_sqft, skip={k})
        if abs(alt.area_sqft - base.area_sqft) > tol_sqft:
            out.append(k)
    return out


def clear_path_width(lot: BaseGeometry, obstacles: BaseGeometry, front_line: BaseGeometry, target: BaseGeometry,
                     widths=(4, 6, 8, 10, 12, 14, 16, 20, 24)) -> float | None:
    """Widest tested corridor width w such that a w-wide path inside the lot, clear of buildings,
    connects the front lot line to the target (buildable area). None if geometry is missing."""
    if target is None or target.is_empty or front_line is None or front_line.is_empty:
        return None
    free = as_polygonal(difference(lot, obstacles)) if obstacles is not None else lot
    best = 0.0
    for w in widths:
        corridor = free.buffer(-w / 2.0).buffer(w / 2.0 + 0.5)
        if corridor.is_empty:
            break
        parts = list(corridor.geoms) if hasattr(corridor, "geoms") else [corridor]
        ok = any(p.intersects(front_line.buffer(w / 2.0 + 1.0)) and p.intersects(target) for p in parts)
        if ok:
            best = float(w)
        else:
            break
    return best


# --------------------------------------------------------------------------- v1.1: proposed ADU placement


@dataclass
class Placement:
    geom: Polygon
    footprint_sqft: float
    width_ft: float
    depth_ft: float
    distance_to_house_ft: float | None
    distance_to_front_ft: float | None
    behind_house: bool


def place_adu(buildable: BaseGeometry, principal: BaseGeometry | None, front_line: BaseGeometry | None,
              footprint_sqft: float, min_width_ft: float = 12.0, min_sqft: float | None = None,
              aspect: float = 1.5, step_ft: float = 2.0) -> Placement | None:
    """Place a rectangular ADU footprint inside `buildable`, as close to the principal building as the
    buildable area allows (the separation is already subtracted from it), preferring spots behind the
    house (farther from the front line than the house's centre). Shorter utility runs are cheaper.

    The rectangle is aligned with the front lot line (both orientations tried). If the full footprint
    does not fit, it is shrunk in steps down to `min_sqft`. Returns None when nothing fits.
    Pure geometry; deterministic (grid search)."""
    if buildable is None or buildable.is_empty or footprint_sqft <= 0:
        return None
    from shapely.prepared import prep

    angle = 0.0
    if front_line is not None and not front_line.is_empty:
        segs = list(front_line.geoms) if hasattr(front_line, "geoms") else [front_line]
        main = max(segs, key=lambda s: s.length)
        (x0, y0), (x1, y1) = main.coords[0], main.coords[-1]
        angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
    pb = prep(buildable.buffer(0.01))
    house_front_d = (principal.centroid.distance(front_line)
                     if principal is not None and front_line is not None and not front_line.is_empty else None)
    floor = max(min_sqft or 0.0, min_width_ft * min_width_ft)
    sizes = [x for x in (footprint_sqft * f for f in (1.0, 0.85, 0.7, 0.55, 0.4)) if x > floor] + [floor]
    minx, miny, maxx, maxy = buildable.bounds
    step_ft = max(step_ft, max(maxx - minx, maxy - miny) / 80.0)  # bound the grid on big lots
    for size in sizes:
        if size > footprint_sqft + 1e-6:
            break
        w = max(min_width_ft, math.sqrt(size / aspect))
        d = size / w
        best = None
        for (rw, rd) in ((w, d), (d, w)):
            rect0 = affinity.rotate(Polygon([(-rw / 2, -rd / 2), (rw / 2, -rd / 2), (rw / 2, rd / 2), (-rw / 2, rd / 2)]),
                                    angle, origin=(0, 0))
            x = minx
            while x <= maxx + 1e-9:
                y = miny
                while y <= maxy + 1e-9:
                    rect = affinity.translate(rect0, x, y)
                    if pb.contains(rect):
                        dh = rect.distance(principal) if principal is not None else 0.0
                        df = rect.centroid.distance(front_line) if front_line is not None and not front_line.is_empty else None
                        behind = house_front_d is None or df is None or df >= house_front_d
                        score = (0 if behind else 1, round(dh, 1), -(df or 0.0))
                        if best is None or score < best[0]:
                            best = (score, rect, rw, rd, dh, df, behind)
                    y += step_ft
                x += step_ft
        if best is not None:
            _, rect, rw, rd, dh, df, behind = best
            return Placement(geom=rect, footprint_sqft=round(rect.area, 1), width_ft=round(rw, 1), depth_ft=round(rd, 1),
                             distance_to_house_ft=None if principal is None else round(dh, 1),
                             distance_to_front_ft=None if df is None else round(df, 1), behind_house=behind)
    return None


# --------------------------------------------------------------------------- v1.1: corner fallback from centerlines


def centerline_fronts(lot: BaseGeometry, edges: list[Edge], streets: list[tuple[str, BaseGeometry]],
                      neighbor_lines: BaseGeometry | None, max_dist_ft: float = 60.0, min_len_ft: float = 15.0,
                      max_angle_deg: float = 30.0) -> tuple[list[Edge], list[str]]:
    """Fallback street-line detection for lots whose ROW polygon is missing (paper streets, gaps in the
    parcel fabric). A non-front lot line becomes a street line ("centerline" source) when
      - it is at least min_len_ft long,
      - less than half of it is shared with a neighbouring parcel,
      - a named street centerline OTHER than the existing front street(s) is within max_dist_ft of its
        midpoint, on the outside of the lot, and runs within max_angle_deg of parallel to it.
    Returns (edges, notes). Notes explain nearby streets that were NOT accepted, so a report can say why
    a lot that looks like a corner on a map is not treated as one."""
    notes: list[str] = []
    fronts = {e.street for e in edges if e.is_front and e.street}
    accepted: set[str] = set()
    for e in edges:
        if e.is_front or e.geom.length < min_len_ft:
            continue
        if neighbor_lines is not None and not neighbor_lines.is_empty:
            shared = intersection(e.geom, neighbor_lines.buffer(1.5)).length
            if shared > 0.5 * e.geom.length:
                continue
        mid = e.geom.interpolate(0.5, normalized=True)
        best = None
        for name, g in streets:
            if not name or name in fronts:
                continue
            d = g.distance(mid)
            if d > max_dist_ft:
                continue
            _, q = nearest_points(mid, g)
            if LineString([mid, q]).intersection(lot).length > 1.0:  # street is on the inside: not this edge
                continue
            local = intersection(g, mid.buffer(max_dist_ft + 20))
            parts = [p for p in (local.geoms if hasattr(local, "geoms") else [local]) if p.geom_type == "LineString" and p.length > 0]
            if not parts:
                continue
            piece = max(parts, key=lambda p: p.length)
            if angle_diff(bearing(piece), bearing(e.geom)) > max_angle_deg:
                continue
            if best is None or d < best[0]:
                best = (d, name)
        if best:
            e.is_front, e.street, e.front_source = True, best[1], "centerline"
            accepted.add(best[1])
    for name, g in streets:
        if name and name not in fronts and name not in accepted:
            d = g.distance(lot)
            if d <= max_dist_ft:
                notes.append(f"{name.title()} is about {d:.0f} ft from the lot, but no lot line faces it (the lines "
                             "toward it are shared with neighbouring parcels, too far from its centerline or not parallel "
                             "to it), so it is not treated as a street side.")
    return edges, notes


def corner_from_fronts(edges: list[Edge], min_len_ft: float = 15.0) -> bool:
    """Corner = two different streets, each with >= min_len_ft of frontage, whose main front lines meet at 45-135 deg."""
    by: dict[str, list[Edge]] = {}
    for e in edges:
        if e.is_front and e.street:
            by.setdefault(e.street, []).append(e)
    mains = [max(es, key=lambda e: e.geom.length) for s, es in by.items() if sum(x.geom.length for x in es) >= min_len_ft]
    for i in range(len(mains)):
        for j in range(i + 1, len(mains)):
            if angle_diff(bearing(mains[i].geom), bearing(mains[j].geom)) >= 45:
                return True
    return False
