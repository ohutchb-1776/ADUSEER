import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

const { expandPacked, readPackedReport, shardKey } = await import("@/lib/packed");
const { parseLotReport, AddressIndexSchema } = await import("@/lib/lot-report");
const { buildPlan } = await import("@/lib/plan");

// The ten lots in data/test_addresses.csv.
const TEST_LOTS = ["272-O006001", "181-F004001", "425-G009001", "069-C012001", "433-D001001", "017-G040001",
  "256-B005001", "342-A031001", "263-D001001", "087-Z024001"];

describe("packed lot data", () => {
  it("shardKey matches the Python packer", () => {
    expect(shardKey("256-B005001")).toBe("256-B");
    expect(shardKey("087-Z024001")).toBe("087-Z");
  });

  it("expandPacked restores shared values without sharing objects", () => {
    const values = ["a long shared string", { rule_id: "x" }];
    const out = expandPacked({ a: { $d: 0 }, list: [{ $d: 1 }, { $d: 1 }], keep: { $d: 1, other: 2 } }, values) as {
      list: { rule_id: string }[];
    };
    expect(out).toEqual({ a: values[0], list: [{ rule_id: "x" }, { rule_id: "x" }], keep: { $d: 1, other: 2 } });
    out.list[0].rule_id = "changed";
    expect(values[1]).toEqual({ rule_id: "x" });
  });

  it.each(TEST_LOTS)("%s is packed, validates and has neighborhood context", async (id) => {
    const raw = await readPackedReport(id);
    expect(raw).not.toBeNull();
    const res = parseLotReport(raw);
    expect(res.ok ? [] : res.issues).toEqual([]);
    if (!res.ok) return;
    expect(res.report.lot_id).toBe(id);
    expect(res.report.neighborhood?.nearby_adus.radius_ft).toBeGreaterThan(0);
    expect(["flat", "gentle", "moderate", "steep"]).toContain(res.report.site?.slope?.risk);
    expect(res.report.permit_benchmarks?.apply_to_issue_days?.median).toBeGreaterThan(14);
    expect(buildPlan(res.report)).toBeTruthy();
    // Audit 2026-12-15: never recommend an option whose layout we can't see; test lots carry a site plan PDF.
    const bu = res.report.answers.best_use;
    expect(bu).not.toBeNull();
    expect(["adu_attached_or_internal", "convert_to_duplex", "two_adus"]).not.toContain(bu?.recommended_option_id);
    if (bu?.site_visit_option_id) expect(bu.summary).toMatch(/Worth checking on the site visit/);
    expect(res.report.answers.permit_readiness?.site_plan_pdf).toBe(`/data/plans/${id}.pdf`);
  });

  it("returns null for an unknown lot", async () => {
    expect(await readPackedReport("999-Z999999")).toBeNull();
  });

  it("the address index covers the whole city and only packed lots", async () => {
    const idx = AddressIndexSchema.parse(
      JSON.parse(readFileSync(path.join(__dirname, "..", "public", "data", "address-index.json"), "utf8")),
    );
    expect(idx.length).toBeGreaterThan(10000);
    for (const e of idx.filter((_, i) => i % 1500 === 0)) expect(await readPackedReport(e.lot_id)).not.toBeNull();
  });
});
