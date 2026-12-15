/**
 * Preliminary site plan PDF for any lot, drawn in the browser from the same plan data as the map.
 * jsPDF is passed in (loaded on click), so this module stays out of the page bundle and is testable in node.
 * Not a survey: every page says so.
 */
import type { jsPDF as JsPDF } from "jspdf";
import { bboxOf, type Poly, type Ring, type XY } from "./geometry";
import type { PlanData } from "./plan";

export interface SitePlanInput {
  plan: PlanData;
  address: string;
  lotId: string;
  zone: string;
  lotSqft: number | null;
  frontageFt: number | null;
  setbacks: { front: number | null; side: number | null; rear: number | null };
  buildableSqft: number | null;
  maxFootprintSqft: number | null;
  maxHeightFt: number | null;
  slope: { risk: string; grade_pct?: number | null; median_pct: number; relief_ft: number } | null;
  permitStatus: string | null;
  reviews: string[];
  generatedAt: string;
  url: string;
}

const PAGE = { w: 792, h: 612 }; // US letter, landscape, points
const DRAW = { x: 36, y: 92, w: 470, h: 440 };
const PANEL_X = 530;
const SCALES_FT_PER_IN = [5, 10, 20, 30, 40, 50, 60, 80, 100, 150, 200, 300, 400];
const INK = { granite: [43, 49, 53], building: [201, 209, 213], buoy: [237, 178, 42], buoyDark: [154, 111, 11], slate: [94, 110, 120] };

const fmt = (n: number | null | undefined, unit: string) =>
  n == null ? "Not known" : `${Math.round(n).toLocaleString("en-US")}${unit}`;

/** Smallest standard engineering scale (feet per inch) at which the lot fits the drawing area. */
export function pickScale(widthFt: number, heightFt: number): number {
  const need = Math.max(widthFt / (DRAW.w / 72), heightFt / (DRAW.h / 72));
  return SCALES_FT_PER_IN.find((s) => s >= need) ?? Math.ceil(need / 100) * 100;
}

function sides(r: Ring): number[] {
  const out: number[] = [];
  for (let i = 0; i < r.length; i++) {
    const a = r[i];
    const b = r[(i + 1) % r.length];
    out.push(Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  return out;
}

export function buildSitePlanPdf(JsPDFCtor: typeof JsPDF, d: SitePlanInput): JsPDF {
  const doc = new JsPDFCtor({ orientation: "landscape", unit: "pt", format: "letter" });
  const p = d.plan;
  const allPts = p.lotLocal.flatMap((poly) => poly[0]);
  const [minX, minY, maxX, maxY] = bboxOf(allPts);
  const ftPerIn = pickScale(maxX - minX, maxY - minY);
  const k = 72 / ftPerIn; // points per foot
  const cx = DRAW.x + DRAW.w / 2 - ((minX + maxX) / 2) * k;
  const cy = DRAW.y + DRAW.h / 2 + ((minY + maxY) / 2) * k;
  const T = ([x, y]: XY): XY => [cx + x * k, cy - y * k]; // y up in feet, down on paper

  const path = (ring: Ring, style: "S" | "F" | "FD") => {
    if (ring.length < 3) return;
    const pts = ring.map(T);
    const segs = pts.slice(1).map((pt, i) => [pt[0] - pts[i][0], pt[1] - pts[i][1]]);
    doc.lines(segs, pts[0][0], pts[0][1], [1, 1], style, true);
  };
  const polys = (ps: Poly[], style: "S" | "F" | "FD") => ps.forEach((poly) => poly.forEach((r) => path(r, style)));

  // Header
  doc.setTextColor(...(INK.granite as [number, number, number]));
  doc.setFont("helvetica", "bold").setFontSize(16).text(d.address, 36, 40);
  doc.setFont("helvetica", "normal").setFontSize(9).text(
    `Lot ${d.lotId} · Portland, Maine · generated ${d.generatedAt.slice(0, 10)} by Lot Check Portland`, 36, 56);
  doc.setFont("helvetica", "bold").setFontSize(10).setTextColor(163, 38, 27)
    .text("PRELIMINARY: NOT A SURVEY, NOT FOR CONSTRUCTION", 36, 72);
  doc.setTextColor(...(INK.granite as [number, number, number]));

  // Drawing
  doc.setDrawColor(...(INK.slate as [number, number, number])).setLineWidth(0.5).rect(DRAW.x - 6, DRAW.y - 6, DRAW.w + 12, DRAW.h + 12);
  if (p.buildableLocal) {
    doc.setFillColor(251, 236, 200);
    polys(p.buildableLocal, "F");
    doc.setDrawColor(...(INK.buoyDark as [number, number, number])).setLineWidth(1).setLineDashPattern([4, 3], 0);
    polys(p.buildableLocal, "S");
    doc.setLineDashPattern([], 0);
  }
  doc.setFillColor(...(INK.building as [number, number, number])).setDrawColor(...(INK.granite as [number, number, number])).setLineWidth(0.8);
  p.buildingsLocal.forEach((b) => polys(b, "FD"));
  if (p.aduLocal) {
    doc.setFillColor(...(INK.buoy as [number, number, number])).setLineWidth(1);
    path(p.aduLocal, "FD");
    const s = sides(p.aduLocal);
    const [ax, ay] = T(p.aduLocal.reduce((acc, q) => [acc[0] + q[0] / p.aduLocal!.length, acc[1] + q[1] / p.aduLocal!.length], [0, 0]));
    doc.setFontSize(8).text(`ADU ${Math.round(s[0])}' × ${Math.round(s[1])}'`, ax, ay, { align: "center", baseline: "middle" });
  }
  doc.setDrawColor(...(INK.granite as [number, number, number])).setLineWidth(2);
  polys(p.lotLocal, "S");

  // North arrow (local +y is true north) and scale bar
  const nx = DRAW.x + DRAW.w - 20;
  const ny = DRAW.y + 14;
  doc.setFillColor(...(INK.granite as [number, number, number]));
  doc.triangle(nx, ny, nx - 6, ny + 18, nx + 6, ny + 18, "F");
  doc.setFontSize(9).text("N", nx, ny + 30, { align: "center" });
  const barFt = ftPerIn * 2;
  const bx = DRAW.x;
  const by = DRAW.y + DRAW.h + 26;
  doc.setLineWidth(1).line(bx, by, bx + barFt * k, by);
  [0, 0.5, 1].forEach((f) => doc.line(bx + barFt * k * f, by - 4, bx + barFt * k * f, by + 4));
  doc.setFontSize(8).text(`0`, bx, by + 13).text(`${barFt / 2}'`, bx + (barFt * k) / 2, by + 13, { align: "center" })
    .text(`${barFt} ft`, bx + barFt * k, by + 13, { align: "center" });
  doc.text(`Scale 1" = ${ftPerIn}' at 100% print`, bx + barFt * k + 30, by + 3);

  // Facts panel
  const rows: [string, string][] = [
    ["Zone", d.zone],
    ["Lot area", fmt(d.lotSqft, " sq ft")],
    ["Street frontage", fmt(d.frontageFt, " ft")],
    ["Setbacks (front / side / rear)", [d.setbacks.front, d.setbacks.side, d.setbacks.rear].map((v) => (v == null ? "?" : `${v}'`)).join(" / ")],
    ["Buildable area (shaded)", fmt(d.buildableSqft, " sq ft")],
    ["Largest ADU footprint", fmt(d.maxFootprintSqft, " sq ft")],
    ["Example ADU drawn", p.aduSqft ? fmt(p.aduSqft, " sq ft") : (p.aduMissingReason ?? "None")],
    ["Max ADU height", fmt(d.maxHeightFt, " ft")],
    ["Slope of buildable area", d.slope ? `${d.slope.risk} (grade about ${d.slope.grade_pct ?? d.slope.median_pct}%, ${d.slope.relief_ft} ft of fall)` : "Not measured"],
    ["Permit readiness", d.permitStatus ?? "Not assessed"],
    ["Reviews likely", d.reviews.length ? d.reviews.join(", ") : "None found"],
  ];
  let y = DRAW.y;
  doc.setFontSize(11).setFont("helvetica", "bold").text("Site summary", PANEL_X, y);
  y += 18;
  for (const [label, value] of rows) {
    doc.setFont("helvetica", "normal").setFontSize(8).setTextColor(...(INK.slate as [number, number, number])).text(label, PANEL_X, y);
    doc.setFontSize(10).setTextColor(...(INK.granite as [number, number, number]));
    const lines = doc.splitTextToSize(value, PAGE.w - 36 - PANEL_X) as string[];
    doc.text(lines, PANEL_X, y + 12);
    y += 14 + lines.length * 12;
  }
  // Legend
  y += 6;
  const legend: [number[], string, boolean][] = [
    [[255, 255, 255], "Lot line (from city parcel map)", false],
    [INK.building, "Existing buildings", false],
    [[251, 236, 200], "Buildable area (after setbacks and separation)", true],
    [INK.buoy, "Example ADU footprint", false],
  ];
  for (const [rgb, label, dashed] of legend) {
    doc.setFillColor(rgb[0], rgb[1], rgb[2]).setDrawColor(...(INK.granite as [number, number, number])).setLineWidth(dashed ? 0.8 : 1);
    if (dashed) doc.setLineDashPattern([3, 2], 0);
    doc.rect(PANEL_X, y - 7, 14, 9, "FD");
    doc.setLineDashPattern([], 0);
    doc.setFontSize(8).text(label, PANEL_X + 20, y);
    y += 14;
  }

  // Footer
  doc.setFontSize(7).setTextColor(...(INK.slate as [number, number, number]));
  doc.text(doc.splitTextToSize(
    "Estimate from public city, state and federal data. Lot lines come from the assessor's parcel map and can be off by " +
    "several feet; setbacks are measured from those lines. A licensed survey and Portland Permitting & Inspections decide " +
    `what can be built. Full report: ${d.url}`, PAGE.w - 72) as string[], 36, PAGE.h - 30);
  return doc;
}
