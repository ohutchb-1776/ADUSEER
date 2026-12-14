/**
 * Small planar geometry helpers for drawing a single lot.
 *
 * Lots are tiny (a few hundred feet across), so a local equirectangular projection
 * around the lot centroid is accurate to well under a foot. All local coordinates are
 * in US feet: x = east, y = north.
 */
import type { AreaGeometry } from "./lot-report";

export type XY = [number, number];
export type Ring = XY[];
/** A polygon: outer ring followed by holes. */
export type Poly = Ring[];

const FT_PER_M = 3.280833333; // US survey foot
const M_PER_DEG_LAT = 111_132;
const M_PER_DEG_LON_EQ = 111_320;

export interface Projection {
  origin: XY; // lon, lat
  toLocal: (lonLat: readonly number[]) => XY;
  toLonLat: (xy: XY) => XY;
}

export function makeProjection(originLonLat: XY): Projection {
  const [lon0, lat0] = originLonLat;
  const kx = M_PER_DEG_LON_EQ * Math.cos((lat0 * Math.PI) / 180) * FT_PER_M;
  const ky = M_PER_DEG_LAT * FT_PER_M;
  return {
    origin: originLonLat,
    toLocal: (p) => [(p[0] - lon0) * kx, (p[1] - lat0) * ky],
    toLonLat: ([x, y]) => [lon0 + x / kx, lat0 + y / ky],
  };
}

/** Polygons of a Polygon/MultiPolygon geometry as raw coordinate arrays. */
export function polygonsOf(g: AreaGeometry): number[][][][] {
  return g.type === "Polygon" ? [g.coordinates] : g.coordinates;
}

export function projectGeometry(g: AreaGeometry, proj: Projection): Poly[] {
  return polygonsOf(g).map((poly) => poly.map((ring) => ring.map((p) => proj.toLocal(p))));
}

export function bboxOf(points: readonly (readonly number[])[]): [number, number, number, number] {
  let minX = Infinity,
    minY = Infinity,
    maxX = -Infinity,
    maxY = -Infinity;
  for (const p of points) {
    if (p[0] < minX) minX = p[0];
    if (p[1] < minY) minY = p[1];
    if (p[0] > maxX) maxX = p[0];
    if (p[1] > maxY) maxY = p[1];
  }
  return [minX, minY, maxX, maxY];
}

export function geometryCenter(g: AreaGeometry): XY {
  const pts = polygonsOf(g).flatMap((poly) => poly[0]);
  const [a, b, c, d] = bboxOf(pts);
  return [(a + c) / 2, (b + d) / 2];
}

/** Signed shoelace area (positive for counter-clockwise). */
export function ringArea(ring: Ring): number {
  let s = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    s += (ring[j][0] + ring[i][0]) * (ring[j][1] - ring[i][1]);
  }
  return -s / 2;
}

export function polyArea(poly: Poly): number {
  const [outer, ...holes] = poly;
  return Math.abs(ringArea(outer)) - holes.reduce((s, h) => s + Math.abs(ringArea(h)), 0);
}

function pointInRing([x, y]: XY, ring: Ring): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function pointInPoly(p: XY, poly: Poly): boolean {
  const [outer, ...holes] = poly;
  return pointInRing(p, outer) && !holes.some((h) => pointInRing(p, h));
}

function segmentsIntersect(a: XY, b: XY, c: XY, d: XY): boolean {
  const cross = (o: XY, p: XY, q: XY) => (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0]);
  const d1 = cross(c, d, a);
  const d2 = cross(c, d, b);
  const d3 = cross(a, b, c);
  const d4 = cross(a, b, d);
  return d1 * d2 < 0 && d3 * d4 < 0;
}

function distToSegment(p: XY, a: XY, b: XY): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy;
  const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

function distToBoundary(p: XY, poly: Poly): number {
  let d = Infinity;
  for (const ring of poly) {
    for (let i = 0; i < ring.length - 1; i++) d = Math.min(d, distToSegment(p, ring[i], ring[i + 1]));
  }
  return d;
}

/** True when the closed polygon `inner` (a simple ring) lies completely inside `poly`. */
export function ringInsidePoly(inner: Ring, poly: Poly): boolean {
  if (!inner.every((p) => pointInPoly(p, poly))) return false;
  for (let i = 0; i < inner.length; i++) {
    const a = inner[i];
    const b = inner[(i + 1) % inner.length];
    for (const ring of poly) {
      for (let k = 0; k < ring.length - 1; k++) {
        if (segmentsIntersect(a, b, ring[k], ring[k + 1])) return false;
      }
    }
  }
  // A hole could sit entirely inside the rectangle without crossing its edges.
  return !poly.slice(1).some((hole) => pointInRing(hole[0], closeRing(inner)));
}

function closeRing(r: Ring): Ring {
  const [f, l] = [r[0], r[r.length - 1]];
  return f[0] === l[0] && f[1] === l[1] ? r : [...r, f];
}

/** Bearing (radians) of the longest edge of a ring: lots are usually drawn square to the street. */
export function dominantAngle(ring: Ring): number {
  let best = 0;
  let angle = 0;
  for (let i = 0; i < ring.length - 1; i++) {
    const dx = ring[i + 1][0] - ring[i][0];
    const dy = ring[i + 1][1] - ring[i][1];
    const len = Math.hypot(dx, dy);
    if (len > best) {
      best = len;
      angle = Math.atan2(dy, dx);
    }
  }
  return angle;
}

export function rectangle(center: XY, width: number, depth: number, angle: number): Ring {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  const hw = width / 2;
  const hd = depth / 2;
  return (
    [
      [-hw, -hd],
      [hw, -hd],
      [hw, hd],
      [-hw, hd],
    ] as XY[]
  ).map(([x, y]) => [center[0] + x * c - y * s, center[1] + x * s + y * c]);
}

export interface AduPlacement {
  /** Four corners in local feet (not closed). */
  corners: Ring;
  center: XY;
  width: number;
  depth: number;
  angle: number;
  /** Footprint actually drawn; smaller than requested when the full size did not fit. */
  areaSqft: number;
  reduced: boolean;
}

/**
 * Find a spot for a rectangular ADU of `targetSqft` inside the buildable area.
 *
 * Tries a few proportions, aligned with the lot and at right angles to it, over a grid of
 * candidate centres, and keeps the candidate with the most clearance from the edges. If the
 * full size fits nowhere, it shrinks in 10% steps down to `minSqft`. Returns null when
 * nothing fits. This is an illustration only: it is not a site plan.
 */
export function placeAdu(
  buildable: Poly[],
  targetSqft: number,
  alignAngle: number,
  minSqft = 250,
): AduPlacement | null {
  if (!(targetSqft > 0) || buildable.length === 0) return null;
  // Largest piece of the buildable area.
  const poly = [...buildable].sort((a, b) => polyArea(b) - polyArea(a))[0];
  const usable = polyArea(poly);
  let area = Math.min(targetSqft, usable);
  const ratios = [1.25, 1, 1.5, 2, 2.5];
  const angles = [alignAngle, alignAngle + Math.PI / 2];
  const [minX, minY, maxX, maxY] = bboxOf(poly[0]);
  const span = Math.max(maxX - minX, maxY - minY);
  const step = Math.max(0.5, span / 60);

  while (area >= minSqft) {
    let best: AduPlacement | null = null;
    let bestScore = -Infinity;
    for (const r of ratios) {
      const width = Math.sqrt(area * r);
      const depth = area / width;
      for (const angle of angles) {
        for (let x = minX; x <= maxX; x += step) {
          for (let y = minY; y <= maxY; y += step) {
            const center: XY = [x, y];
            if (!pointInPoly(center, poly)) continue;
            const clearance = distToBoundary(center, poly);
            // Quick reject: the half-diagonal must at least reach inside.
            if (clearance < Math.min(width, depth) / 2) continue;
            const score = clearance - Math.abs(r - 1.25) * 0.5;
            if (score <= bestScore) continue;
            const corners = rectangle(center, width, depth, angle);
            if (!ringInsidePoly(corners, poly)) continue;
            bestScore = score;
            best = { corners, center, width, depth, angle, areaSqft: area, reduced: area < targetSqft };
          }
        }
      }
    }
    if (best) return best;
    area *= 0.9;
  }
  return null;
}
