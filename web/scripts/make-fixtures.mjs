// Generates the three FIXTURE lot reports + fixture-address-index.json in public/data/.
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


// ---------- v1.1: best use + permit readiness ----------
const range = (low, likely, high) => ({ low, likely, high });
function option(o) {
  return {
    buildable_footprint_sqft: null, est_cost: null, est_monthly_income: null, annual_net_cash_flow: null,
    payback_years: null, value_added_estimate: null, blockers: [], reviews_triggered: [], citations: [],
    ...o,
    confidence_label: o.confidence >= 0.75 ? "high" : o.confidence >= 0.5 ? "medium" : "low",
  };
}
const basePath = (extra = []) => [
  { step: "Pre-application check of zoning, setbacks and utilities", who: "Builder", typical_duration: "1 to 2 weeks", citation: null },
  ...extra,
  { step: "Building permit application with site plan and drawings", who: "Permitting & Inspections", typical_duration: "4 to 8 weeks", citation: cite("city_permit_process", "secondary") },
  { step: "Inspections during construction and certificate of occupancy", who: "Permitting & Inspections", typical_duration: "During the build", citation: null },
];
const item = (id, text, status, source, note = "", citation = null) => ({ id, item: text, status, source, note, citation });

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
      best_use: {
        summary: "A detached one-bedroom ADU out back is the best fit: it uses the open rear yard, adds a rentable unit, and pays back fastest.",
        recommended_option_id: "adu_detached",
        options: [
          option({ id: "adu_detached", label: "Detached ADU in the back yard", allowed: true, units_added: 1, buildable_footprint_sqft: 720, est_cost: range(183000, 239000, 323000), est_monthly_income: 1750, annual_net_cash_flow: 8300, payback_years: 18.4, value_added_estimate: range(140000, 175000, 210000), confidence: 0.68, citations: [cite("city_adu_max_count", "primary_text")] }),
          option({ id: "adu_attached_or_internal", label: "ADU inside or attached to the house", allowed: true, units_added: 1, buildable_footprint_sqft: null, est_cost: range(120000, 165000, 230000), est_monthly_income: 1550, annual_net_cash_flow: 6400, payback_years: 17.1, value_added_estimate: range(95000, 125000, 150000), blockers: ["Needs a separate entrance and a fire separation from the main house."], confidence: 0.55, citations: [cite("city_adu_internal", "primary_snippet")] }),
          option({ id: "two_adus", label: "Two ADUs (one detached, one internal)", allowed: false, units_added: 2, blockers: ["This zone allows one ADU per lot."], confidence: 0.8, citations: [cite("city_adu_max_count", "primary_text")] }),
          option({ id: "max_units", label: "Up to 3 homes under state law", allowed: true, units_added: 2, est_cost: range(390000, 480000, 610000), est_monthly_income: 3300, annual_net_cash_flow: 11200, payback_years: 22.5, value_added_estimate: range(260000, 320000, 380000), blockers: ["Second unit has to fit inside the house footprint; drawings needed to confirm."], reviews_triggered: ["Site plan review may apply to 3 units"], confidence: 0.45, citations: [cite("state_ld2003_units", "statute_extract", "FIXTURE: 30-A M.R.S. § 4364-B")] }),
        ],
        confidence: 0.62, confidence_label: "medium", citations: [], caveats: ["Value added is a rough income-based estimate, not an appraisal."],
      },
      permit_readiness: {
        summary: "Ready to design. Zoning, setbacks and utilities look clear; the builder still needs a stamped survey and drawings.",
        status: "ready_to_design",
        permit_path: basePath(),
        reviews_triggered: [{ type: "sewer_connection", why: "A new detached unit needs its own sewer connection permit from the city.", citation: cite("city_sewer_connection", "secondary") }],
        checklist: [
          item("zoning", "Zone allows an ADU", "have", "rule", "", cite("city_adu_max_count", "primary_text")),
          item("buildable_area", "Buildable area behind the house", "have", "data", "About 1,280 sq ft after setbacks."),
          item("survey", "Boundary survey from a licensed surveyor", "needed", "builder", "Lot lines here come from tax maps."),
          item("drawings", "Floor plans and elevations", "needed", "builder"),
          item("sewer", "Sewer capacity for a second unit", "unknown", "data", "Ask Portland Water District."),
          item("owner_consent", "Owner signs the permit application", "needed", "owner"),
        ],
        fees_estimate: { low: 2800, likely: 4200, high: 6500, assumption_ids: ["permit_fee_per_sqft", "sewer_tap"] },
        site_plan_pdf: "/data/plans/fixture-001.pdf",
        confidence: 0.6, confidence_label: "medium", citations: [cite("city_permit_process", "secondary")], caveats: ["Permit fees use the city's posted schedule; confirm current fees before quoting."],
      },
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
      best_use: {
        summary: "A detached ADU doesn't fit as drawn. An ADU inside the existing house is the only option that looks workable.",
        recommended_option_id: "adu_attached_or_internal",
        options: [
          option({ id: "adu_detached", label: "Detached ADU in the yard", allowed: false, units_added: 1, buildable_footprint_sqft: 0, blockers: ["No area clears the two front setbacks and the shoreland setback."], reviews_triggered: ["Shoreland permit"], confidence: 0.45, citations: [cite("shoreland_setback", "primary_snippet")] }),
          option({ id: "adu_attached_or_internal", label: "ADU inside the house", allowed: true, units_added: 1, est_cost: range(130000, 175000, 240000), est_monthly_income: 1650, annual_net_cash_flow: 6900, payback_years: 17.6, value_added_estimate: range(100000, 130000, 160000), blockers: ["Shoreland rules cap any expansion of the footprint."], reviews_triggered: ["Shoreland permit if the footprint grows"], confidence: 0.4, citations: [cite("shoreland_adu", "secondary")] }),
          option({ id: "convert_to_duplex", label: "Convert the house to a duplex", allowed: true, units_added: 1, est_cost: range(150000, 200000, 270000), est_monthly_income: 1850, annual_net_cash_flow: 7400, payback_years: 18.2, value_added_estimate: range(110000, 140000, 175000), blockers: ["Needs a second egress and fire separation."], confidence: 0.35, citations: [] }),
        ],
        confidence: 0.38, confidence_label: "low", citations: [], caveats: ["Corner-lot setbacks are a judgment the city makes; ask before ruling out a detached unit."],
      },
      permit_readiness: {
        summary: "Likely blocked for a detached ADU. Shoreland setbacks and two street frontages leave no buildable area on the lot as drawn.",
        status: "likely_blocked",
        permit_path: basePath([{ step: "Shoreland zoning permit", who: "Permitting & Inspections", typical_duration: "2 to 6 weeks", citation: cite("shoreland_setback", "primary_snippet") }]),
        reviews_triggered: [{ type: "shoreland", why: "The lot is inside the 250 ft shoreland zone.", citation: cite("shoreland_setback", "primary_snippet") }],
        checklist: [
          item("zoning", "Zone allows an ADU", "have", "rule", "", cite("city_adu_max_count", "primary_text")),
          item("buildable_area", "Buildable area for a detached unit", "blocker", "data", "None found after setbacks."),
          item("front_setback", "City decision on which side is the rear", "unknown", "rule", "Corner lots have two front setbacks."),
          item("ledge", "Geotechnical check for shallow ledge", "needed", "builder", "Bedrock is about 20 in down."),
          item("survey", "Boundary survey showing the high-water line", "needed", "builder"),
        ],
        fees_estimate: { low: 3200, likely: 5000, high: 7800, assumption_ids: ["permit_fee_per_sqft", "shoreland_permit_fee"] },
        site_plan_pdf: null,
        confidence: 0.4, confidence_label: "low", citations: [], caveats: ["Shoreland boundary is approximate."],
      },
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
      best_use: {
        summary: "A compact modular cottage out back is the likely best use, if the city confirms the lot size and the Historic Preservation Board approves the design.",
        recommended_option_id: "adu_detached",
        options: [
          option({ id: "adu_detached", label: "Compact detached cottage", allowed: null, units_added: 1, buildable_footprint_sqft: 600, est_cost: range(229000, 299000, 404000), est_monthly_income: 1950, annual_net_cash_flow: 9500, payback_years: 20.6, value_added_estimate: range(160000, 200000, 240000), blockers: ["Minimum lot size for a detached ADU is disputed."], reviews_triggered: ["Historic Preservation certificate of appropriateness"], confidence: 0.35, citations: [cite("city_adu_min_lot", "conflicting")] }),
          option({ id: "adu_attached_or_internal", label: "ADU inside the house", allowed: true, units_added: 1, est_cost: range(140000, 185000, 250000), est_monthly_income: 1750, annual_net_cash_flow: 7600, payback_years: 17.0, value_added_estimate: range(110000, 140000, 170000), blockers: [], reviews_triggered: ["Historic review only if the exterior changes"], confidence: 0.55, citations: [cite("historic_review", "primary_snippet")] }),
          option({ id: "second_principal_building", label: "Second principal building", allowed: false, units_added: 1, blockers: ["Lot is below the size needed for two principal buildings."], confidence: 0.5, citations: [] }),
        ],
        confidence: 0.42, confidence_label: "low", citations: [], caveats: ["Historic review can change size, materials and placement."],
      },
      permit_readiness: {
        summary: "Needs information. The historic district means a certificate of appropriateness comes before the building permit, and the minimum lot size needs a ruling from the city.",
        status: "needs_info",
        permit_path: basePath([{ step: "Historic Preservation review for a certificate of appropriateness (CoA)", who: "Historic Preservation Board staff", typical_duration: "4 to 10 weeks", citation: cite("historic_review", "primary_snippet") }]),
        reviews_triggered: [{ type: "historic_coa", why: "New exterior construction in a historic district needs a certificate of appropriateness.", citation: cite("historic_review", "primary_snippet") }],
        checklist: [
          item("zoning", "Zone allows an ADU on this lot size", "unknown", "rule", "Code and a staff memo disagree.", cite("city_adu_min_lot", "conflicting")),
          item("buildable_area", "Buildable area behind the house", "have", "data", "About 870 sq ft."),
          item("coa", "Certificate of appropriateness", "needed", "builder", "Bring elevations and materials."),
          item("crane", "Crane plan for setting modules from the street", "needed", "builder"),
          item("ledge", "Ledge depth", "unknown", "data", "Soil data doesn't cover this block."),
        ],
        fees_estimate: { low: 3000, likely: 4600, high: 7000, assumption_ids: ["permit_fee_per_sqft", "historic_review_fee"] },
        site_plan_pdf: null,
        confidence: 0.4, confidence_label: "low", citations: [], caveats: ["Historic review timelines vary with the board's calendar."],
      },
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
// The engine owns address-index.json; fixtures get their own index, merged in by lib/data.ts
// unless HIDE_FIXTURES=1.
writeFileSync(join(OUT, "fixture-address-index.json"), JSON.stringify(index, null, 2) + "\n");
console.log(`Wrote ${lots.length} fixture lots to ${OUT}`);
