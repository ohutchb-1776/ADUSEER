import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

const { jsPDF } = await import("jspdf");
const { buildSitePlanPdf, pickScale } = await import("@/lib/site-plan-pdf");
const { readPackedReport } = await import("@/lib/packed");
const { parseLotReport } = await import("@/lib/lot-report");
const { buildPlan } = await import("@/lib/plan");

describe("browser site plan PDF", () => {
  it("picks the smallest standard scale that fits", () => {
    expect(pickScale(60, 80)).toBe(20); // drawing area is ~6.5 x 6.1 in
    expect(pickScale(300, 200)).toBe(50);
    expect(pickScale(5000, 10)).toBeGreaterThanOrEqual(700);
  });

  it.each(["256-B005001", "087-Z024001", "146-B012001"])("draws a PDF for %s", async (id) => {
    const res = parseLotReport(await readPackedReport(id));
    if (!res.ok) throw new Error(res.issues.join("\n"));
    const r = res.report;
    const doc = buildSitePlanPdf(jsPDF, {
      plan: buildPlan(r), address: r.address, lotId: r.lot_id, zone: r.zone.code, lotSqft: r.lot.area_sqft,
      frontageFt: r.lot.frontage_ft, setbacks: r.answers.where.setbacks_ft, buildableSqft: r.answers.where.buildable_area_sqft,
      maxFootprintSqft: r.answers.where.max_adu_footprint_sqft, maxHeightFt: r.answers.where.max_height_ft,
      slope: r.site?.slope ?? null, permitStatus: "Ready to design", reviews: [], generatedAt: r.generated_at,
      url: `https://example.test/lot/${id}`,
    });
    const bytes = new Uint8Array(doc.output("arraybuffer"));
    expect(new TextDecoder().decode(bytes.slice(0, 5))).toBe("%PDF-");
    expect(bytes.length).toBeGreaterThan(3000);
    expect(doc.getNumberOfPages()).toBe(1);
  });
});
