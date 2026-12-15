import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { AddressIndexSchema, confidenceLabelFor, parseLotReport } from "@/lib/lot-report";
import { buildPlan } from "@/lib/plan";
import { matchAddress, searchIndex } from "@/lib/search";
import { rowsToCsv, summarizeLot } from "@/lib/lot-summary";
import { ReportRequestInputSchema, builderContact } from "@/lib/report-requests/schema";

const dataDir = path.join(__dirname, "..", "public", "data");
const lotFiles = readdirSync(path.join(dataDir, "lots")).filter((f) => f.endsWith(".json"));
const load = (f: string) => JSON.parse(readFileSync(path.join(dataDir, "lots", f), "utf8"));

describe("lot report contract", () => {
  it.each(lotFiles)("%s validates and produces a drawable plan", (f) => {
    const res = parseLotReport(load(f));
    expect(res.ok).toBe(true);
    if (!res.ok) return;
    const plan = buildPlan(res.report);
    if (res.report.answers.where.buildable_area) {
      // Either an ADU is drawn, or the plan says why not (e.g. a sliver too narrow to use).
      expect(plan.aduLocal !== null || /too narrow|not known/.test(plan.aduMissingReason ?? "")).toBe(true);
    } else {
      expect(plan.aduMissingReason).toMatch(/No buildable area/);
    }
  });

  it("rejects malformed engine output with readable issues", () => {
    const bad = load(lotFiles[0]);
    bad.answers.cost.low = "cheap";
    delete bad.lot.geometry;
    const res = parseLotReport(bad);
    expect(res.ok).toBe(false);
    if (!res.ok) expect(res.issues.join("\n")).toMatch(/answers\.cost\.low/);
  });

  it("derives a missing confidence label from the number", () => {
    const r = load(lotFiles[0]);
    r.answers.where.confidence_label = "";
    r.answers.where.confidence = 0.3;
    const res = parseLotReport(r);
    expect(res.ok && res.report.answers.where.confidence_label).toBe("low");
    expect(confidenceLabelFor(0.75)).toBe("high");
    expect(confidenceLabelFor(0.5)).toBe("medium");
  });
});

describe("address search", () => {
  const readIndex = (f: string) => AddressIndexSchema.parse(JSON.parse(readFileSync(path.join(dataDir, f), "utf8")));
  // Same merge as lib/data.ts: engine index plus the fixture index.
  const index = [...readIndex("address-index.json"), ...readIndex("fixture-address-index.json")];
  it("matches abbreviations and prefixes", () => {
    expect(searchIndex(index, "1 example street")[0]?.lot_id).toBe("fixture-001");
    expect(searchIndex(index, "placeh")[0]?.lot_id).toBe("fixture-003");
    expect(searchIndex(index, "nowhere road")).toEqual([]);
  });
  it("matches pasted lines for bulk checks without guessing", () => {
    expect(matchAddress(index, "FIXTURE 1 Example Street, Portland, ME 04101")?.lot_id).toBe("fixture-001");
    expect(matchAddress(index, "fixture 2 sample ave apt 3")?.lot_id).toBe("fixture-002");
    expect(matchAddress(index, "FIXTURE")).toBeNull(); // ambiguous: three lots
    expect(matchAddress(index, "999 Nowhere Rd")).toBeNull();
  });
});

describe("report request validation", () => {
  const base = { lot_id: "fixture-001", address: "FIXTURE 1 Example St" };
  it("accepts email with blank optional fields", () => {
    expect(ReportRequestInputSchema.safeParse({ ...base, email: "a@b.co", phone: "", timeline: "" }).success).toBe(true);
  });
  it("rejects a bad email and a bad timeline", () => {
    expect(ReportRequestInputSchema.safeParse({ ...base, email: "nope" }).success).toBe(false);
    expect(ReportRequestInputSchema.safeParse({ ...base, email: "a@b.co", timeline: "soon" }).success).toBe(false);
  });
  it("defaults a missing kind to report_request and accepts builder_match", () => {
    const r = ReportRequestInputSchema.safeParse({ ...base, email: "a@b.co" });
    expect(r.success && r.data.kind).toBe("report_request");
    expect(ReportRequestInputSchema.safeParse({ ...base, kind: "builder_match", email: "a@b.co" }).success).toBe(true);
    expect(ReportRequestInputSchema.safeParse({ ...base, kind: "spam", email: "a@b.co" }).success).toBe(false);
  });
  it("builder consent defaults to false (FR-X5, AC-29/AC-48)", () => {
    const r = ReportRequestInputSchema.safeParse({ ...base, kind: "builder_match", email: "a@b.co" });
    expect(r.success && "builder_consent" in r.data && r.data.builder_consent).toBe(false);
    const y = ReportRequestInputSchema.safeParse({ ...base, kind: "builder_match", email: "a@b.co", builder_consent: true });
    expect(y.success && "builder_consent" in y.data && y.data.builder_consent).toBe(true);
    expect(builderContact(false)).toBe("no builder contact");
  });
  it("validates builder signups", () => {
    const ok = { kind: "builder_signup", name: "Pat", company: "Casco Modular", email: "pat@example.com", builder_type: "" };
    expect(ReportRequestInputSchema.safeParse(ok).success).toBe(true);
    expect(ReportRequestInputSchema.safeParse({ ...ok, company: " " }).success).toBe(false);
    expect(ReportRequestInputSchema.safeParse({ ...ok, builder_type: "plumber" }).success).toBe(false);
  });
});

describe("v1.1 best use and permit readiness", () => {
  const fixture = (n: number) => {
    const res = parseLotReport(load(`fixture-00${n}.json`));
    if (!res.ok) throw new Error(res.issues.join("\n"));
    return res.report;
  };

  it("real engine lots never recommend a layout-unverified option (audit 2026-12-15)", () => {
    const real = lotFiles.filter((f) => !f.startsWith("fixture"));
    expect(real.length).toBe(10);
    for (const f of real) {
      const res = parseLotReport(load(f));
      if (!res.ok) throw new Error(res.issues.join("\n"));
      const bu = res.report.answers.best_use;
      expect(bu).not.toBeNull();
      expect(["adu_attached_or_internal", "convert_to_duplex", "two_adus"]).not.toContain(bu?.recommended_option_id);
      if (bu?.site_visit_option_id) expect(bu.summary).toMatch(/Worth checking on the site visit/);
      expect(res.report.answers.permit_readiness?.site_plan_pdf).toBe(`/data/plans/${res.report.lot_id}.pdf`);
    }
  });

  it("fixtures cover the three permit statuses", () => {
    expect(fixture(1).answers.permit_readiness?.status).toBe("ready_to_design");
    expect(fixture(1).answers.permit_readiness?.site_plan_pdf).toBe("/data/plans/fixture-001.pdf");
    expect(fixture(2).answers.permit_readiness?.status).toBe("likely_blocked");
    expect(fixture(3).answers.permit_readiness?.reviews_triggered[0].type).toBe("historic_coa");
  });

  it("older reports without the new keys still validate", () => {
    const r = load("fixture-001.json");
    delete r.answers.best_use;
    r.answers.permit_readiness = null;
    const res = parseLotReport(r);
    expect(res.ok && res.report.answers.best_use).toBeNull();
    expect(res.ok && res.report.answers.permit_readiness).toBeNull();
  });

  it("rejects an unknown permit status", () => {
    const r = load("fixture-001.json");
    r.answers.permit_readiness.status = "approved";
    expect(parseLotReport(r).ok).toBe(false);
  });

  it("summarizes a lot for the builder table and CSV", () => {
    const s = summarizeLot(fixture(1));
    expect(s).toMatchObject({ zone: "R-3", adu_allowed: true, permit_status: "ready_to_design", best_use: "Detached ADU in the back yard" });
    expect(s.confidence_label).toBe("medium"); // weakest of can_i (high), best_use and permit (medium)
    const csv = rowsToCsv(
      [
        { input: "FIXTURE 1 Example St", status: "matched", summary: s },
        { input: 'Bad, "quoted" line', status: "unmatched" },
      ],
      "https://example.test",
    );
    const lines = csv.trim().split("\r\n");
    expect(lines).toHaveLength(3);
    expect(lines[1]).toContain("Ready to design");
    expect(lines[1]).toContain("https://example.test/lot/fixture-001");
    expect(lines[2]).toBe('"Bad, ""quoted"" line",No match,,,,,,');
  });
});
