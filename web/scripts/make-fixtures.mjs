// Generates the three FIXTURE lot reports + address index in public/data/.
// These are made-up sample lots for UI development. The engine overwrites them with real files.
// Run: node scripts/make-fixtures.mjs
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "data");
const FT_PER_M = 3.280833333;

function projector([lon0, lat0], rotationDeg) {
  const kx = 111320 * Math.cos((lat0 * Math.PI) / 180) * FT_PER_M;
  const ky = 111132 * FT_PER_M;
  const a = (rotationDeg * Math.PI) / 180;
  return ([x, y]) => {
    const rx = x * Math.cos(a) - y * Math.sin(a);
    const ry = x * Math.sin(a) + y * Math.cos(a);
    return [+(lon0 + rx / kx).toFixed(7), +(lat0 + ry / ky).toFixed(7)];
  };
}
// Rectangle in local feet (x along the street, y back from the street) -> closed GeoJSON ring.
const rect = (p, x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]].map(p);
const polygon = (...rings) => ({ type: "Polygon", coordinates: rings });

const FIXTURE_URL = "https://www.portlandmaine.gov/";
const cite = (rule_id, verification, section = "FIXTURE citation: section to be filled by rules engine") => ({
  rule_id,
  code_section: section,
  source_url: FIXTURE_URL,
  verification,
});
const DISCLAIMER = "Estimate only. Verify with the City of Portland Permitting & Inspections office before building.";
const common = {
  fixture: true,
  disclaimer: DISCLAIMER,
  generated_at: "2026-12-14T12:00:00Z",
  data_versions: { fixture: "2026-12-14" },
};

const lineItems = (scale) =>
  [
    ["Foundation and site work", 38000, 52000, 74000, ["foundation_per_sqft", "sitework_base"]],
    ["Shell and framing", 62000, 78000, 96000, ["shell_per_sqft"]],
    ["Plumbing, electrical, heat pump", 34000, 42000, 55000, ["mep_base"]],
    ["Interior finishes", 28000, 36000, 50000, ["finish_level_mid"]],
    ["Utility connections", 12000, 18000, 30000, ["sewer_tap", "water_tap"]],
    ["Permits, design and survey", 9000, 13000, 18000, ["soft_costs_pct"]],
  ].map(([name, l, m, h, ids]) => ({
    name,
    low: Math.round(l * scale),
    likely: Math.round(m * scale),
    high: Math.round(h * scale),
    assumption_ids: ids,
  }));
const sum = (items, k) => items.reduce((s, i) => s + i[k], 0);

function scenarios({ ltr, mtr, voucher, swap, cost }) {
  const pb = (monthly) => (monthly ? +(cost / (monthly * 12 * 0.62)).toFixed(1) : null);
  return [
    { id: "long_term", label: "Long-term rental (12-month lease)", monthly_income: ltr, annual_net_cash_flow: Math.round(ltr * 12 * 0.62 - cost * 0.07), payback_years: pb(ltr), rules_notes: ["FIXTURE: Portland's rent control ordinance may apply to new units; confirm exemption status."], citations: [cite("rent_control_applicability", "secondary")] },
    { id: "mid_term", label: "Mid-term rental (30+ nights, e.g. travel nurses)", monthly_income: mtr, annual_net_cash_flow: Math.round(mtr * 12 * 0.55 - cost * 0.07), payback_years: pb(mtr * 0.89), rules_notes: ["FIXTURE: stays of 30 nights or more are generally outside short-term rental registration; confirm current rules."], citations: [cite("str_min_nights", "primary_snippet")] },
    { id: "voucher", label: "Housing voucher tenant", monthly_income: voucher, annual_net_cash_flow: Math.round(voucher * 12 * 0.64 - cost * 0.07), payback_years: pb(voucher), rules_notes: ["FIXTURE: rent must pass the housing authority's reasonableness test and unit inspection."], citations: [cite("rent_voucher_payment_standard", "unverified")] },
    { id: "owner_swap", label: "Move into the ADU, rent the main house", monthly_income: swap, annual_net_cash_flow: Math.round(swap * 12 * 0.6 - cost * 0.07), payback_years: pb(swap), rules_notes: ["FIXTURE: owner-occupancy rules for ADUs vary by zone; check whether you must live on site."], citations: [cite("city_adu_owner_occupancy", "conflicting")] },
  ];
}

// ---------- Lot 1: typical interior lot, room out back ----------
function lot1() {
  const p = projector([-70.2905, 43.6745], -28);
  const items = lineItems(1);
  const cost = sum(items, "likely");
  return {
    lot_id: "fixture-001",
    address: "FIXTURE 1 Example St",
    lot: { geometry: polygon(rect(p, 0, 0, 60, 110)), area_sqft: 6600, frontage_ft: 60, is_corner: false },
    zone: { code: "R-3", name: "FIXTURE Residential zone", citation: cite("city_zone_lookup", "primary_text") },
    overlays: [],
    existing_buildings: [
      { geometry: polygon(rect(p, 14, 22, 46, 54)), footprint_sqft: 1024 },
      { geometry: polygon(rect(p, 48, 30, 58, 50)), footprint_sqft: 200 },
    ],
    answers: {
      can_i: { summary: "Yes. This zone allows accessory dwelling units, and this lot appears to meet the size rules for one.", adu_allowed: true, max_adus: 1, max_total_units: 3, confidence: 0.85, confidence_label: "high", citations: [cite("city_adu_max_count", "primary_text"), cite("state_ld2003_units", "statute_extract", "FIXTURE: 30-A M.R.S. § 4364-B")], caveats: [] },
      where: { summary: "There is room behind the house, about 1,280 sq ft after setbacks and spacing from existing buildings.", buildable_area: polygon(rect(p, 10, 62, 50, 94)), buildable_area_sqft: 1280, max_adu_footprint_sqft: 720, setbacks_ft: { front: 20, side: 10, rear: 16 }, max_lot_coverage_pct: 40, max_height_ft: 24, max_adu_size_sqft: 900, confidence: 0.7, confidence_label: "medium", citations: [cite("city_zone_setbacks", "primary_text"), cite("city_adu_max_size", "primary_snippet")], caveats: ["Lot lines come from tax maps, not a survey. A survey can move them by several feet."] },
      cost: { summary: "A detached one-bedroom ADU here would likely cost about $239,000, with a range of $183,000 to $323,000.", low: sum(items, "low"), likely: cost, high: sum(items, "high"), build_type: "site_built", ledge: { risk: "moderate", depth_to_bedrock_in: 54, source: "SSURGO" }, access: { crane_ok: true, note: "A driveway along the side gives trucks a path to the back yard." }, line_items: items, confidence: 0.6, confidence_label: "medium", citations: [], caveats: ["Costs use 2026 southern Maine averages, not contractor bids."] },
      earnings: { summary: "As a long-term rental, a one-bedroom here could bring in about $1,750 a month.", scenarios: scenarios({ ltr: 1750, mtr: 2600, voucher: 1680, swap: 2900, cost }), confidence: 0.55, confidence_label: "medium", caveats: ["Rents are based on recent listings near this lot, not an appraisal."] },
    },
    warnings: [],
    ...common,
  };
}

// ---------- Lot 2: corner lot in shoreland overlay, no buildable area ----------
function lot2() {
  const p = projector([-70.262, 43.685], 15);
  const items = lineItems(1.12);
  return {
    lot_id: "fixture-002",
    address: "FIXTURE 2 Sample Ave",
    lot: { geometry: polygon(rect(p, 0, 0, 72, 80)), area_sqft: 5760, frontage_ft: 72, is_corner: true },
    zone: { code: "R-5", name: "FIXTURE Residential zone", citation: cite("city_zone_lookup", "primary_text") },
    overlays: [
      { type: "shoreland", name: "FIXTURE Shoreland zone (250 ft)", effect: "Extra setbacks from the water and a cap on new impervious surface.", citation: cite("shoreland_setback", "primary_snippet") },
    ],
    existing_buildings: [{ geometry: polygon(rect(p, 18, 16, 56, 58)), footprint_sqft: 1596 }],
    answers: {
      can_i: { summary: "Probably, but the shoreland rules may limit where it can go.", adu_allowed: true, max_adus: 1, max_total_units: 2, confidence: 0.62, confidence_label: "medium", citations: [cite("city_adu_max_count", "primary_text"), cite("shoreland_adu", "secondary")], caveats: ["Shoreland rules can override the zone's ADU rules. Ask the city how they apply here."] },
      where: { summary: "We could not find a spot that clears every setback. Two street frontages and the shoreland setback leave no buildable area on the lot as drawn.", buildable_area: null, buildable_area_sqft: 0, max_adu_footprint_sqft: null, setbacks_ft: { front: 20, side: 10, rear: 20 }, max_lot_coverage_pct: 35, max_height_ft: 20, max_adu_size_sqft: 900, confidence: 0.4, confidence_label: "low", citations: [cite("city_zone_setbacks", "primary_text"), cite("shoreland_setback", "primary_snippet")], caveats: ["Corner lots have two front setbacks; which side counts as the rear is a judgment the city makes.", "An attached ADU or one inside the existing house may still be possible."] },
      cost: { summary: "If an ADU is possible, expect about $268,000, possibly more because of shallow ledge.", low: sum(items, "low"), likely: sum(items, "likely"), high: sum(items, "high"), build_type: "site_built", ledge: { risk: "high", depth_to_bedrock_in: 20, source: "SSURGO" }, access: { crane_ok: false, note: "No clear path to the back of the lot; equipment may need to come over the neighbor's side." }, line_items: items, confidence: 0.45, confidence_label: "low", citations: [], caveats: ["Bedrock this shallow often means blasting or a slab design. A geotechnical check would firm this up."] },
      earnings: { summary: "Earnings depend on whether an ADU fits at all; figures assume a one-bedroom unit.", scenarios: scenarios({ ltr: 1850, mtr: 2750, voucher: 1680, swap: 3100, cost: sum(items, "likely") }), confidence: 0.35, confidence_label: "low", caveats: ["Only a handful of comparable rentals nearby."] },
    },
    warnings: ["FIXTURE: Shoreland overlay boundary is approximate."],
    ...common,
  };
}

// ---------- Lot 3: small historic-district lot, tight access ----------
function lot3() {
  const p = projector([-70.2705, 43.6555], -40);
  const items = lineItems(1.25);
  const cost = sum(items, "likely");
  return {
    lot_id: "fixture-003",
    address: "FIXTURE 3 Placeholder Ln",
    lot: { geometry: polygon([[0, 0], [48, 0], [52, 96], [2, 92], [0, 0]].map(p)), area_sqft: 4700, frontage_ft: 48, is_corner: false },
    zone: { code: "R-6", name: "FIXTURE Residential zone", citation: cite("city_zone_lookup", "primary_text") },
    overlays: [
      { type: "historic", name: "FIXTURE Historic district", effect: "Exterior design of new buildings needs historic preservation review.", citation: cite("historic_review", "primary_snippet") },
    ],
    existing_buildings: [{ geometry: polygon(rect(p, 8, 10, 40, 52)), footprint_sqft: 1344 }],
    answers: {
      can_i: { summary: "Maybe. Sources disagree on whether this lot is large enough for a detached ADU.", adu_allowed: null, max_adus: 1, max_total_units: 2, confidence: 0.35, confidence_label: "low", citations: [cite("city_adu_min_lot", "conflicting"), cite("state_ld2003_units", "statute_extract", "FIXTURE: 30-A M.R.S. § 4364-B")], caveats: ["The city's code and a 2025 staff memo give different minimum lot sizes. Ask the Permitting & Inspections office which applies."] },
      where: { summary: "A small area behind the house clears the setbacks, enough for a compact cottage.", buildable_area: polygon([[6, 60], [44, 60], [45, 84], [7, 82], [6, 60]].map(p)), buildable_area_sqft: 870, max_adu_footprint_sqft: 600, setbacks_ft: { front: 5, side: 5, rear: 10 }, max_lot_coverage_pct: 60, max_height_ft: 35, max_adu_size_sqft: 900, confidence: 0.55, confidence_label: "medium", citations: [cite("city_zone_setbacks", "primary_text")], caveats: [] },
      cost: { summary: "Tight access and historic review push the likely cost to about $299,000.", low: sum(items, "low"), likely: cost, high: sum(items, "high"), build_type: "modular", ledge: { risk: "unknown", depth_to_bedrock_in: null, source: "SSURGO" }, access: { crane_ok: false, note: "Houses on both sides are close; a crane would need to set modules from the street." }, line_items: items, confidence: 0.5, confidence_label: "medium", citations: [], caveats: ["Soil data does not cover this block, so ledge risk is unknown."] },
      earnings: { summary: "Close to downtown, a one-bedroom could rent for about $1,950 a month.", scenarios: scenarios({ ltr: 1950, mtr: 3000, voucher: 1680, swap: 3300, cost }), confidence: 0.6, confidence_label: "medium", caveats: [] },
    },
    warnings: [],
    ...common,
  };
}

mkdirSync(join(OUT, "lots"), { recursive: true });
const lots = [lot1(), lot2(), lot3()];
const index = [];
for (const lot of lots) {
  writeFileSync(join(OUT, "lots", `${lot.lot_id}.json`), JSON.stringify(lot, null, 2) + "\n");
  const ring = lot.lot.geometry.coordinates[0];
  const lon = ring.slice(0, -1).reduce((s, c) => s + c[0], 0) / (ring.length - 1);
  const lat = ring.slice(0, -1).reduce((s, c) => s + c[1], 0) / (ring.length - 1);
  index.push({ address: lot.address, lot_id: lot.lot_id, lon: +lon.toFixed(6), lat: +lat.toFixed(6) });
}
writeFileSync(join(OUT, "address-index.json"), JSON.stringify(index, null, 2) + "\n");
console.log(`Wrote ${lots.length} fixture lots to ${OUT}`);
