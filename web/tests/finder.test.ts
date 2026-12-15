import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  DEFAULT_FILTERS, filterLots, filtersFromQuery, filtersToQuery, finderCsv, parseFinderTable, zoneOptions,
  type FinderFilters, type FinderLot,
} from "@/lib/finder";

const table = JSON.parse(readFileSync(path.join(__dirname, "..", "public", "data", "finder.json"), "utf8"));
const { lots } = parseFinderTable(table);
const with_ = (p: Partial<FinderFilters>): FinderFilters => ({ ...DEFAULT_FILTERS, ...p });

describe("lot finder table", () => {
  it("covers every lot in the address index", () => {
    const idx = JSON.parse(readFileSync(path.join(__dirname, "..", "public", "data", "address-index.json"), "utf8"));
    expect(lots.length).toBe(idx.length);
    expect(lots.length).toBeGreaterThan(15000);
  });

  it("default filters show only lots where a detached ADU fits, largest first", () => {
    const m = filterLots(lots, DEFAULT_FILTERS);
    expect(m.length).toBeGreaterThan(5000);
    expect(m.every((l) => l.detached_ok === true)).toBe(true);
    for (let i = 1; i < 200; i++) expect((m[i - 1].buildable_sqft ?? 0) >= (m[i].buildable_sqft ?? 0)).toBe(true);
  });

  it("combines zone, size, cost, status and avoid filters", () => {
    const f = with_({ zones: ["RN-3"], minBuildable: 1500, maxCost: 300000, statuses: ["ready_to_design"],
      avoid: ["shoreland", "historic", "flood"], area: "mainland", sort: "cost_asc" });
    const m = filterLots(lots, f);
    expect(m.length).toBeGreaterThan(0);
    for (const l of m) {
      expect(l.zone).toBe("RN-3");
      expect(l.buildable_sqft).toBeGreaterThanOrEqual(1500);
      expect(l.detached_cost).toBeLessThanOrEqual(300000);
      expect(l.permit_status).toBe("ready_to_design");
      expect(l.flags.some((x) => ["shoreland", "historic", "flood"].includes(x))).toBe(false);
      expect(l.land_area).toBe("Mainland");
    }
    for (let i = 1; i < m.length; i++) expect(m[i - 1].detached_cost! <= m[i].detached_cost!).toBe(true);
  });

  it("street filter matches the street, not the house number", () => {
    const m = filterLots(lots, with_({ street: "forest av", detachedOnly: false }));
    expect(m.length).toBeGreaterThan(20);
    expect(m.every((l) => /forest av/i.test(l.address))).toBe(true);
  });

  it("slope filter drops moderate and steep lots", () => {
    const all = filterLots(lots, with_({ detachedOnly: false }));
    const flatish = filterLots(lots, with_({ detachedOnly: false, avoidSteep: true }));
    expect(all.filter((l) => l.slope === "steep").length).toBeGreaterThan(500);
    expect(flatish.some((l) => l.slope === "steep" || l.slope === "moderate")).toBe(false);
    expect(flatish.length).toBeLessThan(all.length);
  });

  it("islands filter excludes the mainland", () => {
    const m = filterLots(lots, with_({ area: "islands", detachedOnly: false }));
    expect(m.length).toBeGreaterThan(100);
    expect(m.some((l) => l.land_area === "Mainland")).toBe(false);
  });

  it("round-trips filters through the URL and ignores junk", () => {
    const f = with_({ street: "Main", zones: ["RN-1", "RN-3"], minFootprint: 600, statuses: ["needs_info"],
      avoid: ["flood"], avoidHighLedge: true, avoidSteep: true, detachedOnly: false, sort: "payback_asc", area: "islands", landUse: "vacant" });
    expect(filtersFromQuery(filtersToQuery(f))).toEqual(f);
    expect(filtersToQuery(DEFAULT_FILTERS)).toBe("");
    const junk = filtersFromQuery("sort=evil&status=nope&avoid=x&minBuildable=-5&area=moon");
    expect(junk).toEqual(DEFAULT_FILTERS);
  });

  it("zone options put residential zones first", () => {
    const z = zoneOptions(lots).map((x) => x.zone);
    expect(z[0]).toMatch(/^RN-/);
    expect(z).toContain("RN-3");
  });

  it("CSV escapes and links each lot", () => {
    const l: FinderLot = { ...lots[0], address: '=1 "Quoted", St' };
    const csv = finderCsv([l], "https://example.test");
    expect(csv.split("\n")[1]).toContain(`"'=1 ""Quoted"", St"`);
    expect(csv).toContain(`https://example.test/lot/${l.lot_id}`);
  });
});
