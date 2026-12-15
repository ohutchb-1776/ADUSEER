/**
 * City-wide lot finder (spec v1.2): the table written by src/lotcheck/export/finder.py, filtered in the browser.
 * Nothing the user picks or types is sent anywhere (NFR-4); the table is one static file.
 */
import { z } from "zod";

export type PermitStatusId = "ready_to_design" | "needs_info" | "likely_blocked";

export type FinderLot = {
  lot_id: string;
  address: string;
  lon: number | null;
  lat: number | null;
  zone: string | null;
  land_use: string | null;
  land_area: string | null;
  lot_sqft: number | null;
  buildable_sqft: number | null;
  max_adu_footprint_sqft: number | null;
  adu_allowed: boolean | null;
  max_adus: number | null;
  additional_units: number | null;
  recommended: string | null;
  detached_ok: boolean | null;
  detached_cost: number | null;
  detached_payback_yrs: number | null;
  detached_rent: number | null;
  permit_status: PermitStatusId | null;
  flags: string[];
  corner: boolean | null;
  ledge: string | null;
  crane_ok: boolean | null;
  nearby_adus: number | null;
  street_buildable_pct: number | null;
  confidence: string | null;
  slope: "flat" | "gentle" | "moderate" | "steep" | null;
};

const TableSchema = z.object({
  format: z.literal(1),
  generated_at: z.string().default(""),
  columns: z.array(z.string()),
  rows: z.array(z.array(z.unknown())),
});

/** Turn the columnar file into objects. Unknown extra columns are ignored; missing ones read as null. */
export function parseFinderTable(data: unknown): { generatedAt: string; lots: FinderLot[] } {
  const t = TableSchema.parse(data);
  const idx = new Map(t.columns.map((c, i) => [c, i]));
  const get = (row: unknown[], c: string) => {
    const i = idx.get(c);
    return i === undefined ? null : (row[i] ?? null);
  };
  const lots = t.rows.map((row) => {
    const o: Record<string, unknown> = {};
    for (const c of COLUMN_NAMES) o[c] = get(row, c);
    o.flags = Array.isArray(o.flags) ? o.flags : [];
    return o as FinderLot;
  });
  return { generatedAt: t.generated_at, lots: lots.filter((l) => typeof l.lot_id === "string" && typeof l.address === "string") };
}

const COLUMN_NAMES: (keyof FinderLot)[] = [
  "lot_id", "address", "lon", "lat", "zone", "land_use", "land_area", "lot_sqft", "buildable_sqft",
  "max_adu_footprint_sqft", "adu_allowed", "max_adus", "additional_units", "recommended", "detached_ok",
  "detached_cost", "detached_payback_yrs", "detached_rent", "permit_status", "flags", "corner", "ledge",
  "crane_ok", "nearby_adus", "street_buildable_pct", "confidence", "slope",
];

export const AVOID_FLAGS = [
  { id: "shoreland", label: "Shoreland zone" },
  { id: "historic", label: "Historic district" },
  { id: "flood", label: "Flood zone" },
  { id: "resource_protection", label: "Resource protection" },
  { id: "site_plan", label: "Site plan review" },
] as const;

export const SORTS = {
  buildable_desc: "Largest buildable area",
  footprint_desc: "Largest ADU footprint",
  cost_asc: "Lowest detached ADU cost",
  payback_asc: "Fastest payback",
  units_desc: "Most homes the lot allows",
  nearby_desc: "Most ADUs nearby",
  address: "Address",
} as const;
export type SortId = keyof typeof SORTS;

export type FinderFilters = {
  street: string;
  zones: string[]; // empty = any
  area: "any" | "mainland" | "islands";
  landUse: "any" | "vacant" | "built";
  detachedOnly: boolean;
  minBuildable: number | null;
  minFootprint: number | null;
  maxCost: number | null;
  minAdditionalUnits: number | null;
  statuses: PermitStatusId[]; // empty = any
  avoid: string[];
  avoidHighLedge: boolean;
  avoidSteep: boolean;
  craneOnly: boolean;
  sort: SortId;
};

export const DEFAULT_FILTERS: FinderFilters = {
  street: "",
  zones: [],
  area: "any",
  landUse: "any",
  detachedOnly: true,
  minBuildable: null,
  minFootprint: null,
  maxCost: null,
  minAdditionalUnits: null,
  statuses: [],
  avoid: [],
  avoidHighLedge: false,
  avoidSteep: false,
  craneOnly: false,
  sort: "buildable_desc",
};

const words = (s: string) =>
  s.toLowerCase().replace(/[^a-z0-9\s]/g, " ").split(/\s+/).filter(Boolean);

/** The street part of an address ("12 Main St" -> "main st"). */
const streetOf = (address: string) => words(address).filter((w, i) => !(i === 0 && /^\d/.test(w))).join(" ");

export function filterLots(lots: readonly FinderLot[], f: FinderFilters): FinderLot[] {
  const st = words(f.street);
  const zones = new Set(f.zones);
  const statuses = new Set(f.statuses);
  const out = lots.filter((l) => {
    if (st.length) {
      const sw = streetOf(l.address).split(" ");
      if (!st.every((t) => sw.some((w) => w.startsWith(t)))) return false;
    }
    if (zones.size && !(l.zone && zones.has(l.zone))) return false;
    if (f.area === "mainland" && l.land_area !== "Mainland") return false;
    if (f.area === "islands" && (l.land_area === "Mainland" || !l.land_area)) return false;
    if (f.landUse === "vacant" && l.land_use !== "VACANT LAND") return false;
    if (f.landUse === "built" && l.land_use === "VACANT LAND") return false;
    if (f.detachedOnly && l.detached_ok !== true) return false;
    if (f.minBuildable != null && !((l.buildable_sqft ?? 0) >= f.minBuildable)) return false;
    if (f.minFootprint != null && !((l.max_adu_footprint_sqft ?? 0) >= f.minFootprint)) return false;
    if (f.maxCost != null && !(l.detached_cost != null && l.detached_cost <= f.maxCost)) return false;
    if (f.minAdditionalUnits != null && !((l.additional_units ?? 0) >= f.minAdditionalUnits)) return false;
    if (statuses.size && !(l.permit_status && statuses.has(l.permit_status))) return false;
    if (f.avoid.some((x) => l.flags.includes(x))) return false;
    if (f.avoidHighLedge && l.ledge === "high") return false;
    if (f.avoidSteep && (l.slope === "steep" || l.slope === "moderate")) return false;
    if (f.craneOnly && l.crane_ok !== true) return false;
    return true;
  });
  return sortLots(out, f.sort);
}

const desc = (v: number | null) => (v == null ? Infinity : -v);
const asc = (v: number | null) => (v == null ? Infinity : v);

export function sortLots(lots: FinderLot[], sort: SortId): FinderLot[] {
  const key: (l: FinderLot) => number | string = {
    buildable_desc: (l: FinderLot) => desc(l.buildable_sqft),
    footprint_desc: (l: FinderLot) => desc(l.max_adu_footprint_sqft),
    cost_asc: (l: FinderLot) => asc(l.detached_cost),
    payback_asc: (l: FinderLot) => asc(l.detached_payback_yrs),
    units_desc: (l: FinderLot) => desc(l.additional_units),
    nearby_desc: (l: FinderLot) => desc(l.nearby_adus),
    address: (l: FinderLot) => l.address,
  }[sort];
  return [...lots].sort((a, b) => {
    const ka = key(a);
    const kb = key(b);
    if (ka < kb) return -1;
    if (ka > kb) return 1;
    return a.address.localeCompare(b.address, "en", { numeric: true });
  });
}

/** Zones present in the table, residential zones first. */
export function zoneOptions(lots: readonly FinderLot[]): { zone: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const l of lots) if (l.zone) counts.set(l.zone, (counts.get(l.zone) ?? 0) + 1);
  const rank = (z: string) => (/^RN-/.test(z) ? 0 : /^IR-/.test(z) ? 1 : 2);
  return [...counts]
    .map(([zone, count]) => ({ zone, count }))
    .sort((a, b) => rank(a.zone) - rank(b.zone) || a.zone.localeCompare(b.zone, "en", { numeric: true }));
}

// ---------- URL state (filters live in the page URL so a search can be shared; never sent to the server) ----------

const NUM_KEYS = ["minBuildable", "minFootprint", "maxCost", "minAdditionalUnits"] as const;

export function filtersToQuery(f: FinderFilters): string {
  const p = new URLSearchParams();
  if (f.street) p.set("street", f.street);
  if (f.zones.length) p.set("zones", f.zones.join(","));
  if (f.area !== "any") p.set("area", f.area);
  if (f.landUse !== "any") p.set("use", f.landUse);
  if (!f.detachedOnly) p.set("detached", "any");
  for (const k of NUM_KEYS) if (f[k] != null) p.set(k, String(f[k]));
  if (f.statuses.length) p.set("status", f.statuses.join(","));
  if (f.avoid.length) p.set("avoid", f.avoid.join(","));
  if (f.avoidHighLedge) p.set("ledge", "avoid_high");
  if (f.avoidSteep) p.set("slope", "avoid_steep");
  if (f.craneOnly) p.set("crane", "1");
  if (f.sort !== DEFAULT_FILTERS.sort) p.set("sort", f.sort);
  return p.toString();
}

export function filtersFromQuery(q: string): FinderFilters {
  const p = new URLSearchParams(q);
  const list = (k: string) => (p.get(k) ?? "").split(",").filter(Boolean);
  const num = (k: string) => {
    const v = Number(p.get(k));
    return p.has(k) && Number.isFinite(v) && v >= 0 ? v : null;
  };
  const sort = p.get("sort");
  const area = p.get("area");
  const use = p.get("use");
  return {
    street: (p.get("street") ?? "").slice(0, 80),
    zones: list("zones"),
    area: area === "mainland" || area === "islands" ? area : "any",
    landUse: use === "vacant" || use === "built" ? use : "any",
    detachedOnly: p.get("detached") !== "any",
    minBuildable: num("minBuildable"),
    minFootprint: num("minFootprint"),
    maxCost: num("maxCost"),
    minAdditionalUnits: num("minAdditionalUnits"),
    statuses: list("status").filter((s): s is PermitStatusId => ["ready_to_design", "needs_info", "likely_blocked"].includes(s)),
    avoid: list("avoid").filter((s) => AVOID_FLAGS.some((a) => a.id === s)),
    avoidHighLedge: p.get("ledge") === "avoid_high",
    avoidSteep: p.get("slope") === "avoid_steep",
    craneOnly: p.get("crane") === "1",
    sort: sort && sort in SORTS ? (sort as SortId) : DEFAULT_FILTERS.sort,
  };
}

// ---------- CSV ----------

const cell = (v: unknown) => {
  const s = v == null ? "" : String(v);
  const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s; // no spreadsheet formulas
  return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
};

export function finderCsv(lots: readonly FinderLot[], origin: string): string {
  const header = ["Address", "Zone", "Area", "Land use", "Lot sq ft", "Buildable sq ft", "Max ADU footprint sq ft",
    "ADUs allowed", "More homes allowed", "Detached ADU fits", "Detached ADU cost (likely)", "Payback years",
    "Permit status", "Flags", "Slope", "Ledge risk", "Crane access", "ADUs within 1/2 mile", "Lot page"];
  const rows = lots.map((l) => [l.address, l.zone, l.land_area, l.land_use, l.lot_sqft, l.buildable_sqft,
    l.max_adu_footprint_sqft, l.max_adus, l.additional_units, l.detached_ok == null ? "" : l.detached_ok ? "yes" : "no",
    l.detached_cost, l.detached_payback_yrs, l.permit_status?.replace(/_/g, " "), l.flags.join(" "), l.slope, l.ledge,
    l.crane_ok == null ? "" : l.crane_ok ? "yes" : "no", l.nearby_adus, `${origin}/lot/${l.lot_id}`]);
  return [header, ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
}
