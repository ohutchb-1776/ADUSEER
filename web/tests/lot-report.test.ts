import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { AddressIndexSchema, confidenceLabelFor, parseLotReport } from "@/lib/lot-report";
import { buildPlan } from "@/lib/plan";
import { searchIndex } from "@/lib/search";
import { ReportRequestInputSchema } from "@/lib/report-requests/schema";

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
      expect(plan.aduLocal).not.toBeNull();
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
  const index = AddressIndexSchema.parse(JSON.parse(readFileSync(path.join(dataDir, "address-index.json"), "utf8")));
  it("matches abbreviations and prefixes", () => {
    expect(searchIndex(index, "1 example street")[0]?.lot_id).toBe("fixture-001");
    expect(searchIndex(index, "placeh")[0]?.lot_id).toBe("fixture-003");
    expect(searchIndex(index, "nowhere road")).toEqual([]);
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
});
