"""Plan geometry for the preliminary site plan: projection, lot-line runs, setbacks, ADU placement.

Everything here works in EPSG:26856 (NAD83(HARN) / Maine West, US survey feet). Pure functions, no drawing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import shapely
from pyproj import Transformer
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

PLAN_CRS = 26856
_TO_PLAN = Transformer.from_crs(4326, PLAN_CRS, always_xy=True)

STREET_KINDS = {"front", "corner_side", "through_rear"}
KIND_LABEL = {
    "front": "front",
    "corner_side": "corner side",
    "through_rear": "rear (street)",
    "rear": "rear",
    "side": "side",
    None: "lot line",
}


# ----------------------------------------------------------------------------- helpers


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def project(geojson) -> BaseGeometry | None:
    """GeoJSON (geometry or Feature) in EPSG:4326 -> shapely geometry in EPSG:26856 feet. None if missing/empty."""
    if not geojson:
        return None
    if isinstance(geojson, dict) and geojson.get("type") == "Feature":
        geojson = geojson.get("geometry")
    if isinstance(geojson, dict) and geojson.get("type") == "FeatureCollection":
        geoms = [f.get("geometry") for f in geojson.get("features") or [] if f.get("geometry")]
        if not geoms:
            return None
        geojson = {"type": "GeometryCollection", "geometries": geoms}
    try:
        g = shape(geojson)
    except Exception:
        return None
    if g.is_empty:
        return None
    g = shapely.transform(g, lambda xy: np.column_stack(_TO_PLAN.transform(xy[:, 0], xy[:, 1])))
    if not g.is_valid:
        g = shapely.make_valid(g)
    return g


def polygonal(g: BaseGeometry | None) -> BaseGeometry | None:
    if g is None or g.is_empty:
        return None
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    polys = [p for p in getattr(g, "geoms", []) if p.geom_type in ("Polygon", "MultiPolygon")]
    if not polys:
        return None
    return unary_union(polys)


def parts_of(g: BaseGeometry | None) -> list[Polygon]:
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for p in g.geoms if p.geom_type == "Polygon" and not p.is_empty]


def direction(p0, p1) -> float:
    """Compass direction 0..360 (0 = grid north, clockwise) from p0 to p1."""
    return math.degrees(math.atan2(p1[0] - p0[0], p1[1] - p0[1])) % 360.0


def dir_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def axis_diff(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


# ----------------------------------------------------------------------------- data classes


@dataclass
class Segment:
    p0: tuple[float, float]
    p1: tuple[float, float]
    part: int
    kind: str | None = None
    street: str | None = None
    setback_ft: float | None = None
    inferred: bool = False

    @property
    def length(self) -> float:
        return math.dist(self.p0, self.p1)

    @property
    def dir(self) -> float:
        return direction(self.p0, self.p1)

    @property
    def line(self) -> LineString:
        return LineString([self.p0, self.p1])


@dataclass
class Run:
    """A dimensioned lot line: one or more consecutive ring segments shown with one length."""

    segments: list[Segment]
    curved: bool = False

    @property
    def kind(self) -> str | None:
        return self.segments[0].kind

    @property
    def street(self) -> str | None:
        return self.segments[0].street

    @property
    def setback_ft(self) -> float | None:
        return self.segments[0].setback_ft

    @property
    def inferred(self) -> bool:
        return self.segments[0].inferred

    @property
    def part(self) -> int:
        return self.segments[0].part

    @property
    def is_street(self) -> bool:
        return self.kind in STREET_KINDS

    @property
    def length(self) -> float:
        return sum(s.length for s in self.segments)

    @property
    def line(self) -> LineString:
        pts = [self.segments[0].p0] + [s.p1 for s in self.segments]
        return LineString(pts)

    @property
    def chord_dir(self) -> float:
        return direction(self.segments[0].p0, self.segments[-1].p1)

    @property
    def midpoint(self) -> tuple[float, float]:
        p = self.line.interpolate(0.5, normalized=True)
        return (p.x, p.y)

    def tangent_at_mid(self) -> float:
        """Direction of the segment that holds the run's midpoint."""
        half = self.length / 2
        acc = 0.0
        for s in self.segments:
            acc += s.length
            if acc >= half:
                return s.dir
        return self.segments[-1].dir


@dataclass
class LineDistance:
    distance_ft: float
    p_from: tuple[float, float]
    p_to: tuple[float, float]
    label: str  # e.g. "rear", "side"


@dataclass
class AduPlacement:
    geom: Polygon
    width_ft: float  # along the lot frame x axis (parallel to the front lot line)
    depth_ft: float
    angle_deg: float  # rotation of the frame from grid east, counter-clockwise
    cap_sqft: float
    lot_line_distances: list[LineDistance] = field(default_factory=list)
    house_distance_ft: float | None = None
    house_line: LineDistance | None = None

    @property
    def area_sqft(self) -> float:
        return self.width_ft * self.depth_ft


@dataclass
class Building:
    geom: BaseGeometry
    footprint_sqft: float | None
    is_principal: bool


@dataclass
class Overlay:
    type: str
    name: str
    effect: str
    citation: dict | None
    geom: BaseGeometry | None


@dataclass
class SitePlan:
    lot: BaseGeometry
    parts: list[Polygon]
    runs: list[Run]
    lot_lines_source: str  # "report" | "inferred" | "none"
    setback_envelope: BaseGeometry | None
    buildable: BaseGeometry | None
    buildings: list[Building]
    principal: Building | None
    overlays: list[Overlay]
    adu: AduPlacement | None
    adu_note: str | None
    frame_angle_deg: float
    notes: list[str] = field(default_factory=list)

    @property
    def lot_area_sqft(self) -> float:
        return self.lot.area


# ----------------------------------------------------------------------------- lot lines


def _segments(parts: list[Polygon]) -> list[Segment]:
    segs: list[Segment] = []
    for i, p in enumerate(parts):
        c = list(p.exterior.coords)
        for a, b in zip(c[:-1], c[1:]):
            if math.dist(a, b) > 1e-6:
                segs.append(Segment(tuple(a), tuple(b), i))
    return segs


def _assign_from_report(segs: list[Segment], lot_lines: list[dict]) -> bool:
    """lot_lines (engine output) list one entry per exterior-ring edge, in ring order. Match them by length,
    allowing a cyclic shift or reversed ring. Returns True if assigned."""
    n = len(segs)
    if not lot_lines or len(lot_lines) != n:
        return False
    lens = [_num(l.get("length_ft")) for l in lot_lines]
    if any(v is None for v in lens):
        return False

    def ok(order):
        return all(abs(segs[j].length - lens[k]) <= max(0.6, 0.02 * lens[k]) for k, j in enumerate(order))

    for rev in (False, True):
        base = list(range(n))[::-1] if rev else list(range(n))
        for shift in range(n):
            order = base[shift:] + base[:shift]
            if ok(order):
                for k, j in enumerate(order):
                    ll = lot_lines[k]
                    segs[j].kind = ll.get("kind")
                    segs[j].street = ll.get("street")
                    segs[j].setback_ft = _num(ll.get("setback_ft"))
                return True
    return False


def _infer_kinds(segs: list[Segment], lot: BaseGeometry, frontage_ft: float | None,
                 principal: BaseGeometry | None, setbacks: dict) -> bool:
    """No engine lot lines: guess the front as the edge whose length matches frontage_ft (closest to the house
    when ambiguous); rear/side like the engine (rear = far half, within 45 deg of the front)."""
    if not frontage_ft or frontage_ft <= 0 or not segs:
        return False
    tol = max(1.0, 0.03 * frontage_ft)
    cands = [s for s in segs if abs(s.length - frontage_ft) <= tol]
    if not cands:
        return False
    ref = principal.centroid if principal is not None else lot.centroid
    front = min(cands, key=lambda s: (s.line.distance(ref), -s.length))
    fdir = front.dir
    max_d = max(Point(s.p0).distance(front.line) for s in segs)
    for s in segs:
        s.inferred = True
        if s is front:
            s.kind = "front"
            continue
        mid = s.line.interpolate(0.5, normalized=True)
        far = mid.distance(front.line) >= 0.5 * max_d
        s.kind = "rear" if far and axis_diff(s.dir, fdir) <= 45 else "side"
    for s in segs:
        s.setback_ft = _num((setbacks or {}).get(s.kind))
    return True


def _runs(segs: list[Segment], n_parts: int) -> list[Run]:
    runs: list[Run] = []
    for part in range(n_parts):
        ps = [s for s in segs if s.part == part]
        if not ps:
            continue
        key = lambda s: (s.kind, s.street, s.setback_ft)
        # Start the ring at a break (kind change or corner) so wrap-around runs are not split.
        start = 0
        for i in range(len(ps)):
            prev = ps[i - 1]
            if key(prev) != key(ps[i]) or dir_diff(prev.dir, ps[i].dir) > 10:
                start = i
                break
        ps = ps[start:] + ps[:start]
        straight: list[list[Segment]] = []
        for s in ps:
            if straight and key(straight[-1][0]) == key(s) and dir_diff(straight[-1][0].dir, s.dir) <= 10:
                straight[-1].append(s)
            else:
                straight.append([s])
        # Merge >= 3 consecutive short straight runs with the same lot-line key into one curved run.
        i = 0
        while i < len(straight):
            j = i
            while (j + 1 < len(straight) and key(straight[j + 1][0]) == key(straight[i][0])
                   and sum(x.length for x in straight[j + 1]) < 20 and sum(x.length for x in straight[i]) < 20):
                j += 1
            if j - i >= 2:
                runs.append(Run([s for grp in straight[i:j + 1] for s in grp], curved=True))
            else:
                for grp in straight[i:j + 1]:
                    runs.append(Run(grp))
            i = j + 1
    return runs


def setback_envelope(lot: BaseGeometry, segs: list[Segment]) -> BaseGeometry | None:
    strips = [s.line.buffer(s.setback_ft, cap_style="flat") for s in segs if s.setback_ft and s.setback_ft > 0]
    if not strips:
        return None
    env = lot.difference(unary_union(strips))
    # Flat caps leave slivers at convex corners; drop anything closer to a lot line than its setback allows.
    return polygonal(env)


# ----------------------------------------------------------------------------- ADU placement


def frame_angle(runs: list[Run], lot: BaseGeometry) -> float:
    """Angle (deg, counter-clockwise from grid east) of the lot's 'width' axis: the longest straight front
    lot line if known, else the long side of the lot's minimum rotated rectangle."""
    fronts = [s for r in runs if r.kind == "front" and not r.curved for s in r.segments]
    if fronts:
        s = max(fronts, key=lambda s: s.length)
    else:
        mrr = lot.minimum_rotated_rectangle
        c = list(mrr.exterior.coords)
        s = max((Segment(c[i], c[i + 1], 0) for i in range(4)), key=lambda s: s.length)
    ang = math.degrees(math.atan2(s.p1[1] - s.p0[1], s.p1[0] - s.p0[0]))
    # Normalise to (-45, 135] so the frame is stable and "width" is close to horizontal when possible.
    ang = ((ang + 90) % 180) - 90
    return ang


def _fits(mask: np.ndarray, h: int, w: int) -> np.ndarray:
    """Boolean array of top-left cells where an h x w block of True fits."""
    R, C = mask.shape
    if h > R or w > C or h <= 0 or w <= 0:
        return np.zeros((0, 0), dtype=bool)
    S = np.zeros((R + 1, C + 1), dtype=np.int32)
    S[1:, 1:] = mask.astype(np.int32).cumsum(0).cumsum(1)
    tot = S[h:, w:] - S[:-h, w:] - S[h:, :-w] + S[:-h, :-w]
    return tot == h * w


ASPECTS = (1.5, 1.25, 1.0, 1.75, 2.0, 2.5, 3.0)
MIN_SIDE_FT = 10.0
MIN_AREA_SQFT = 150.0


def place_adu(buildable: BaseGeometry, cap_sqft: float, angle_deg: float,
              front_line: BaseGeometry | None, house: BaseGeometry | None) -> AduPlacement | None:
    """Largest lot-aligned rectangle (whole-foot sides, area <= cap) that fits in the buildable area.

    Shape preference: ~1:1.5 (a typical 1-bedroom detached ADU), then squarer/longer. Position: farthest from the
    front lot line, then farthest from the house."""
    if buildable is None or buildable.is_empty or not cap_sqft or cap_sqft < MIN_AREA_SQFT:
        return None
    origin = buildable.centroid
    rot = affinity.rotate(buildable, -angle_deg, origin=origin)
    minx, miny, maxx, maxy = rot.bounds
    span = max(maxx - minx, maxy - miny)
    res = min(1.0, max(0.25, span / 400.0))
    eroded = rot.buffer(-res * 0.75, join_style="mitre")
    if eroded.is_empty:
        return None
    xs = np.arange(minx, maxx, res) + res / 2
    ys = np.arange(miny, maxy, res) + res / 2
    gx, gy = np.meshgrid(xs, ys)
    shapely.prepare(eroded)
    mask = shapely.contains_xy(eroded, gx, gy)
    if not mask.any():
        return None
    # cells cover [x - res/2, x + res/2]; the rectangle origin is the lower-left corner of cell (r, c)
    rot_front = affinity.rotate(front_line, -angle_deg, origin=origin) if front_line is not None else None
    rot_house = affinity.rotate(house, -angle_deg, origin=origin) if house is not None else None

    scale = 1.0
    while scale > 0.05:
        area = cap_sqft * scale
        for asp in ASPECTS:
            for long_x in (True, False):
                a = math.sqrt(area * asp)
                b = area / a
                w, d = (a, b) if long_x else (b, a)
                w, d = math.floor(w), math.floor(d)
                if min(w, d) < MIN_SIDE_FT or w * d < MIN_AREA_SQFT:
                    continue
                cw, ch = math.ceil(w / res - 1e-9), math.ceil(d / res - 1e-9)
                ok = _fits(mask, ch, cw)
                if ok.size == 0 or not ok.any():
                    continue
                rr, cc = np.nonzero(ok)
                if len(rr) > 1500:
                    pick = np.linspace(0, len(rr) - 1, 1500).astype(int)
                    rr, cc = rr[pick], cc[pick]
                best = None
                for r_, c_ in zip(rr, cc):
                    x0 = xs[c_] - res / 2
                    y0 = ys[r_] - res / 2
                    rect = box(x0, y0, x0 + w, y0 + d)
                    sf = rect.distance(rot_front) if rot_front is not None else 0.0
                    sh = rect.distance(rot_house) if rot_house is not None else 0.0
                    score = (round(sf, 1), round(sh, 1))
                    if best is None or score > best[0]:
                        best = (score, rect)
                rect = affinity.rotate(best[1], angle_deg, origin=origin)
                if not buildable.buffer(0.05).contains(rect):
                    continue
                return AduPlacement(geom=rect, width_ft=float(w), depth_ft=float(d), angle_deg=angle_deg,
                                    cap_sqft=float(cap_sqft))
        scale *= 0.94
    return None


def _ray_distance(origin: tuple[float, float], ang_deg: float, boundary: BaseGeometry, far: float):
    ox, oy = origin
    t = math.radians(ang_deg)
    ray = LineString([(ox, oy), (ox + far * math.cos(t), oy + far * math.sin(t))])
    hit = ray.intersection(boundary)
    if hit.is_empty:
        return None
    pts = [hit] if hit.geom_type == "Point" else [g for g in getattr(hit, "geoms", []) if g.geom_type == "Point"]
    if not pts:
        pts = [Point(c) for c in shapely.get_coordinates(hit)]
    p = min(pts, key=lambda p: Point(ox, oy).distance(p))
    return Point(ox, oy).distance(p), (p.x, p.y)


def measure_adu(adu: AduPlacement, lot: BaseGeometry, runs: list[Run], house: BaseGeometry | None) -> None:
    """Perpendicular distances from each ADU side to the lot line it faces; nearest distance to the house."""
    c = list(adu.geom.exterior.coords)[:4]
    minx, miny, maxx, maxy = lot.bounds
    far = 2 * math.hypot(maxx - minx, maxy - miny)
    boundary = lot.boundary
    out: list[LineDistance] = []
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        edge_ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        # outward normal: try both, keep the one pointing away from the rectangle centre
        cen = adu.geom.centroid
        for n in (edge_ang - 90, edge_ang + 90):
            t = math.radians(n)
            test = (mid[0] + math.cos(t), mid[1] + math.sin(t))
            if Point(test).distance(cen) > Point(mid).distance(cen):
                break
        hit = _ray_distance(mid, n, boundary, far)
        if hit is None:
            continue
        dist, p = hit
        run = min(runs, key=lambda r: r.line.distance(Point(p))) if runs else None
        label = KIND_LABEL.get(run.kind if run else None, "lot line")
        if run is not None and run.is_street and run.street:
            label = f"{label}, {run.street}"
        out.append(LineDistance(dist, mid, p, label))
    out.sort(key=lambda d: d.distance_ft)
    adu.lot_line_distances = out
    if house is not None and not house.is_empty:
        p1, p2 = nearest_points(adu.geom, house)
        adu.house_distance_ft = p1.distance(p2)
        adu.house_line = LineDistance(adu.house_distance_ft, (p1.x, p1.y), (p2.x, p2.y), "house")


# ----------------------------------------------------------------------------- top level


def build_plan(report: dict) -> SitePlan:
    """Derive everything the drawing needs from a CONTRACT lot report. Does not mutate the report."""
    lot_info = report.get("lot") or {}
    answers = report.get("answers") or {}
    where = answers.get("where") or {}
    notes: list[str] = []

    lot = polygonal(project(lot_info.get("geometry")))
    if lot is None:
        raise ValueError("lot report has no usable lot geometry")
    parts = parts_of(lot) if lot.geom_type == "MultiPolygon" else [lot]
    if len(parts) > 1:
        notes.append(f"Lot is recorded as {len(parts)} separate parcels/pieces; each is dimensioned.")

    buildings: list[Building] = []
    for b in report.get("existing_buildings") or []:
        g = polygonal(project((b or {}).get("geometry")))
        if g is None:
            continue
        buildings.append(Building(g, _num(b.get("footprint_sqft")), bool(b.get("is_principal"))))
    principal = next((b for b in buildings if b.is_principal), None)
    if principal is None and buildings:
        principal = max(buildings, key=lambda b: b.geom.area)

    segs = _segments(parts)
    setbacks = where.get("setbacks_ft") or {}
    if _assign_from_report(segs, lot_info.get("lot_lines") or []):
        source = "report"
    elif _infer_kinds(segs, lot, _num(lot_info.get("frontage_ft")), principal.geom if principal else None, setbacks):
        source = "inferred"
        notes.append("Street side inferred from frontage length (lot-line data not in report); confirm on site.")
    else:
        source = "none"
        notes.append("Street side(s) could not be identified from the report data; setback lines not drawn.")
    runs = _runs(segs, len(parts))

    envelope = setback_envelope(lot, segs)
    buildable = polygonal(project(where.get("buildable_area")))

    overlays: list[Overlay] = []
    for o in report.get("overlays") or []:
        o = o or {}
        overlays.append(Overlay(str(o.get("type") or "overlay"), str(o.get("name") or o.get("type") or "Overlay"),
                                str(o.get("effect") or ""), o.get("citation"),
                                polygonal(project(o.get("geometry")))))

    angle = frame_angle(runs, lot)
    cap = _num(where.get("max_adu_footprint_sqft"))
    # Audit 2026-12-15: draw the engine's proposed (and priced) ADU size when it exists, not the largest footprint
    # that fits, so the plan matches the cost estimate. Falls back to the cap for older reports.
    prop = _num((where.get("proposed_adu") or {}).get("footprint_sqft"))
    if cap and prop:
        cap = min(cap, prop)
    adu = None
    adu_note = None
    if buildable is None:
        adu_note = "No buildable area found for a detached ADU (after setbacks and spacing from buildings)."
    elif not cap:
        adu_note = "Report gives no ADU footprint size; no ADU drawn."
    else:
        front_line = unary_union([r.line for r in runs if r.kind == "front"]) if any(r.kind == "front" for r in runs) else None
        adu = place_adu(buildable, cap, angle, front_line, principal.geom if principal else None)
        if adu is None:
            adu_note = (f"No rectangle of at least {MIN_SIDE_FT:.0f} ft x {MIN_SIDE_FT:.0f} ft / {MIN_AREA_SQFT:.0f} sq ft "
                        f"fits in the buildable area; no ADU drawn.")
        else:
            measure_adu(adu, lot, runs, principal.geom if principal else None)

    return SitePlan(lot=lot, parts=parts, runs=runs, lot_lines_source=source, setback_envelope=envelope,
                    buildable=buildable, buildings=buildings, principal=principal, overlays=overlays, adu=adu,
                    adu_note=adu_note, frame_angle_deg=angle, notes=notes)
