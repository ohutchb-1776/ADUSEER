/**
 * Footprint helpers for the 3D view: fit an oriented rectangle to a building footprint so it can be drawn as a
 * house with a pitched roof. Pure functions in local feet (x = east, y = north).
 */
import type { Ring, XY } from "./geometry";

export interface OrientedRect {
  cx: number;
  cy: number;
  /** Long side (ft), along `angle`. */
  length: number;
  /** Short side (ft). */
  width: number;
  /** Radians from +x (east) to the long side. */
  angle: number;
  /** Footprint area / rectangle area: near 1 for a rectangular house, lower for L-shapes. */
  fill: number;
}

function cross(o: XY, a: XY, b: XY) {
  return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
}

export function convexHull(points: readonly XY[]): XY[] {
  const pts = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (pts.length < 3) return pts;
  const lower: XY[] = [];
  for (const p of pts) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
    lower.push(p);
  }
  const upper: XY[] = [];
  for (let i = pts.length - 1; i >= 0; i--) {
    const p = pts[i];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
    upper.push(p);
  }
  return lower.slice(0, -1).concat(upper.slice(0, -1));
}

export function ringArea(r: Ring): number {
  let a = 0;
  for (let i = 0; i < r.length; i++) {
    const [x1, y1] = r[i];
    const [x2, y2] = r[(i + 1) % r.length];
    a += x1 * y2 - x2 * y1;
  }
  return Math.abs(a) / 2;
}

/** Minimum-area rectangle around the ring (rotating calipers over the hull edges). */
export function orientedRect(ring: Ring): OrientedRect | null {
  const hull = convexHull(ring);
  if (hull.length < 3) return null;
  let best: { area: number; angle: number; minU: number; maxU: number; minV: number; maxV: number } | null = null;
  for (let i = 0; i < hull.length; i++) {
    const a = hull[i];
    const b = hull[(i + 1) % hull.length];
    const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
    const c = Math.cos(ang);
    const s = Math.sin(ang);
    let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
    for (const [x, y] of hull) {
      const u = x * c + y * s;
      const v = -x * s + y * c;
      minU = Math.min(minU, u); maxU = Math.max(maxU, u);
      minV = Math.min(minV, v); maxV = Math.max(maxV, v);
    }
    const area = (maxU - minU) * (maxV - minV);
    if (!best || area < best.area) best = { area, angle: ang, minU, maxU, minV, maxV };
  }
  if (!best || best.area <= 0) return null;
  const du = best.maxU - best.minU;
  const dv = best.maxV - best.minV;
  const mu = (best.minU + best.maxU) / 2;
  const mv = (best.minV + best.maxV) / 2;
  const c = Math.cos(best.angle);
  const s = Math.sin(best.angle);
  const longIsU = du >= dv;
  return {
    cx: mu * c - mv * s,
    cy: mu * s + mv * c,
    length: Math.max(du, dv),
    width: Math.min(du, dv),
    angle: longIsU ? best.angle : best.angle + Math.PI / 2,
    fill: ringArea(ring) / best.area,
  };
}

/** Evenly spaced positions along a wall of `len` feet for openings about `spacing` apart, kept off the corners. */
export function openings(len: number, spacing: number, margin = 3): number[] {
  const usable = len - 2 * margin;
  if (usable < 3) return [];
  const n = Math.max(1, Math.floor(usable / spacing) + 1);
  if (n === 1) return [0];
  const step = usable / (n - 1);
  return Array.from({ length: n }, (_, i) => -usable / 2 + i * step);
}
