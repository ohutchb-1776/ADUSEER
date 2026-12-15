/**
 * Lot report contract (see /CONTRACT.md, "Lot report JSON").
 *
 * The engine writes one JSON file per lot to public/data/lots/<lot_id>.json and an
 * address index to public/data/address-index.json. Everything the web app reads from
 * those files goes through the zod schemas below, so malformed engine output shows an
 * error state instead of crashing a page.
 *
 * Validation is strict about types the UI depends on, tolerant about extra keys
 * (`.passthrough()` is the zod 4 default for `z.looseObject`), and accepts `null` for
 * numbers the engine may not know yet (CONTRACT: "use null + a note").
 */
import { z } from "zod";

// ---------- shared pieces ----------

const num = z.number().finite();
const nullableNum = num.nullable();

export const VERIFICATION_STATUSES = [
  "primary_text",
  "statute_extract",
  "primary_snippet",
  "secondary",
  "conflicting",
  "unverified",
] as const;

export const CitationSchema = z.looseObject({
  rule_id: z.string(),
  code_section: z.string(),
  source_url: z.string(),
  // Kept as a free string so a new status from the rules team does not break pages;
  // the UI falls back to "Not verified" wording for anything unrecognised.
  verification: z.string(),
});
export type Citation = z.infer<typeof CitationSchema>;

const Position = z.tuple([num, num]).rest(num);
const LinearRing = z.array(Position).min(4);
export const PolygonSchema = z.looseObject({
  type: z.literal("Polygon"),
  coordinates: z.array(LinearRing).min(1),
});
export const MultiPolygonSchema = z.looseObject({
  type: z.literal("MultiPolygon"),
  coordinates: z.array(z.array(LinearRing).min(1)).min(1),
});
const AreaGeometrySchema = z.discriminatedUnion("type", [PolygonSchema, MultiPolygonSchema]);
export type AreaGeometry = z.infer<typeof AreaGeometrySchema>;

/**
 * CONTRACT says "GeoJSON(4326)". Accept a bare Polygon/MultiPolygon or a Feature wrapping
 * one, and normalise to the bare geometry.
 */
export const AreaGeoJSONSchema = z
  .union([
    AreaGeometrySchema,
    z.looseObject({ type: z.literal("Feature"), geometry: AreaGeometrySchema }),
  ])
  .transform((g): AreaGeometry => (g.type === "Feature" ? g.geometry : g));

export const CONFIDENCE_LABELS = ["high", "medium", "low"] as const;
export type ConfidenceLabel = (typeof CONFIDENCE_LABELS)[number];

/** CONTRACT: >=0.75 high, >=0.5 medium, else low. */
export function confidenceLabelFor(confidence: number): ConfidenceLabel {
  if (confidence >= 0.75) return "high";
  if (confidence >= 0.5) return "medium";
  return "low";
}

/** Confidence fields shared by every answer. A missing/blank label is derived from the number. */
const confidenceFields = {
  confidence: num.min(0).max(1),
  confidence_label: z.string().nullish(),
};

function withLabel<T extends { confidence: number; confidence_label?: string | null }>(
  a: T,
): T & { confidence_label: ConfidenceLabel } {
  const given = a.confidence_label as ConfidenceLabel;
  return {
    ...a,
    confidence_label: (CONFIDENCE_LABELS as readonly string[]).includes(given)
      ? given
      : confidenceLabelFor(a.confidence),
  };
}

const stringList = z.array(z.string()).default([]);
const citationList = z.array(CitationSchema).default([]);

// ---------- answers ----------

export const CanIAnswerSchema = z
  .looseObject({
    summary: z.string(),
    adu_allowed: z.boolean().nullable(),
    max_adus: nullableNum,
    max_total_units: nullableNum,
    ...confidenceFields,
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

export const WhereAnswerSchema = z
  .looseObject({
    summary: z.string(),
    buildable_area: AreaGeoJSONSchema.nullable(),
    buildable_area_sqft: nullableNum,
    max_adu_footprint_sqft: nullableNum,
    setbacks_ft: z.looseObject({ front: nullableNum, side: nullableNum, rear: nullableNum }),
    max_lot_coverage_pct: nullableNum,
    max_height_ft: nullableNum,
    max_adu_size_sqft: nullableNum,
    ...confidenceFields,
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

export const LEDGE_RISKS = ["low", "moderate", "high", "unknown"] as const;

export const LineItemSchema = z.looseObject({
  name: z.string(),
  low: num,
  likely: num,
  high: num,
  assumption_ids: z.array(z.string()).default([]),
});
export type LineItem = z.infer<typeof LineItemSchema>;

export const CostAnswerSchema = z
  .looseObject({
    summary: z.string(),
    low: nullableNum,
    likely: nullableNum,
    high: nullableNum,
    build_type: z.string(),
    ledge: z.looseObject({
      risk: z.enum(LEDGE_RISKS),
      depth_to_bedrock_in: nullableNum,
      source: z.string().nullable().default(null),
    }),
    access: z.looseObject({ crane_ok: z.boolean().nullable(), note: z.string() }),
    line_items: z.array(LineItemSchema).default([]),
    ...confidenceFields,
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

export const SCENARIO_IDS = ["long_term", "mid_term", "voucher", "owner_swap"] as const;
export const ScenarioSchema = z.looseObject({
  id: z.enum(SCENARIO_IDS),
  label: z.string(),
  monthly_income: nullableNum,
  annual_net_cash_flow: nullableNum,
  payback_years: nullableNum,
  rules_notes: stringList,
  citations: citationList,
});
export type Scenario = z.infer<typeof ScenarioSchema>;

export const EarningsAnswerSchema = z
  .looseObject({
    summary: z.string(),
    scenarios: z.array(ScenarioSchema),
    ...confidenceFields,
    // Earnings has no top-level citations in CONTRACT.md (they live on scenarios); allow them anyway.
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

// ---------- v1.1: best use + permit readiness (CONTRACT.md "v1.1 scope change") ----------

const moneyRange = z.looseObject({ low: nullableNum, likely: nullableNum, high: nullableNum });

export const BEST_USE_OPTION_IDS = [
  "adu_detached",
  "adu_attached_or_internal",
  "two_adus",
  "convert_to_duplex",
  "second_principal_building",
  "max_units",
] as const;

export const BestUseOptionSchema = z
  .looseObject({
    // Free string so a new option from the engine still renders.
    id: z.string(),
    label: z.string(),
    allowed: z.boolean().nullable(),
    units_added: nullableNum,
    buildable_footprint_sqft: nullableNum.optional().default(null),
    est_cost: moneyRange.nullable().optional().default(null),
    est_monthly_income: nullableNum.optional().default(null),
    annual_net_cash_flow: nullableNum.optional().default(null),
    payback_years: nullableNum.optional().default(null),
    value_added_estimate: moneyRange.nullable().optional().default(null),
    blockers: stringList,
    reviews_triggered: stringList,
    ...confidenceFields,
    citations: citationList,
  })
  .transform(withLabel);
export type BestUseOption = z.infer<typeof BestUseOptionSchema>;

export const BestUseAnswerSchema = z
  .looseObject({
    summary: z.string(),
    recommended_option_id: z.string().nullable(),
    // Audit 2026-12-15: a layout-unverified option (e.g. attached/internal ADU) that would beat the recommendation
    // on value is surfaced as "worth checking on the site visit", never recommended.
    site_visit_option_id: z.string().nullable().optional().default(null),
    options: z.array(BestUseOptionSchema),
    ...confidenceFields,
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

export const PERMIT_STATUSES = ["ready_to_design", "needs_info", "likely_blocked"] as const;
export const CHECKLIST_STATUSES = ["have", "needed", "unknown", "blocker"] as const;

export const PermitReadinessSchema = z
  .looseObject({
    summary: z.string(),
    status: z.enum(PERMIT_STATUSES),
    permit_path: z
      .array(
        z.looseObject({
          step: z.string(),
          who: z.string().nullable().default(null),
          typical_duration: z.string().nullable().default(null),
          citation: CitationSchema.nullable().default(null),
        }),
      )
      .default([]),
    reviews_triggered: z
      .array(z.looseObject({ type: z.string(), why: z.string(), citation: CitationSchema.nullable().default(null) }))
      .default([]),
    checklist: z
      .array(
        z.looseObject({
          id: z.string(),
          item: z.string(),
          status: z.enum(CHECKLIST_STATUSES),
          source: z.string().nullable().default(null),
          note: z.string().nullable().default(null),
          citation: CitationSchema.nullable().default(null),
        }),
      )
      .default([]),
    fees_estimate: z
      .looseObject({ low: nullableNum, likely: nullableNum, high: nullableNum, assumption_ids: z.array(z.string()).default([]) })
      .nullable()
      .default(null),
    site_plan_pdf: z.string().nullable().default(null),
    ...confidenceFields,
    citations: citationList,
    caveats: stringList,
  })
  .transform(withLabel);

// ---------- report ----------

export const OVERLAY_TYPES = [
  "shoreland",
  "resource_protection",
  "historic",
  "flood",
  "island",
] as const;

// v1.2: descriptive context added at pack time (src/lotcheck/export/neighborhood.py). Never changes the answers.
export const NeighborhoodSchema = z.looseObject({
  street: z
    .looseObject({
      name: z.string(),
      residential_lots: num,
      lots_where_detached_adu_fits: num,
      lots_allowing_adus: num,
      buildable_area_percentile: nullableNum,
      lot_size_percentile: nullableNum,
      median_buildable_area_sqft: nullableNum,
    })
    .nullable(),
  nearby_adus: z.looseObject({
    radius_ft: num,
    count: num,
    nearest: z
      .array(
        z.looseObject({
          address: z.string(),
          year: nullableNum,
          year_kind: z.string().nullish(),
          sqft: nullableNum,
          status: z.string().nullish(),
          neighborhood: z.string().nullish(),
          distance_ft: num,
          permit_days: nullableNum.optional(),
        }),
      )
      .default([]),
    source: z.string(),
    note: z.string().default(""),
  }),
});
export type Neighborhood = z.infer<typeof NeighborhoodSchema>;

// v1.3: slope of the buildable area (USGS lidar) and citywide ADU permit benchmarks. Context only.
export const SlopeSchema = z.looseObject({
  grade_pct: nullableNum.optional(),
  median_pct: num,
  p90_pct: nullableNum,
  share_over_15_pct: nullableNum,
  relief_ft: num,
  risk: z.enum(["flat", "gentle", "moderate", "steep"]),
  basis: z.string(),
  note: z.string(),
  source: z.string().nullish(),
});
export type Slope = z.infer<typeof SlopeSchema>;

const quartiles = z.looseObject({ median: num, p25: num, p75: num, n: num }).nullable();
export const PermitBenchmarksSchema = z.looseObject({
  permits: num,
  apply_to_issue_days: quartiles,
  apply_to_issue_days_since_2022: quartiles,
  issue_to_complete_days: quartiles,
  apply_to_complete_days: quartiles,
  by_type: z
    .array(z.looseObject({ type: z.string(), label: z.string(), count: num, apply_to_issue_days: quartiles, valuation: quartiles }))
    .default([]),
  issued_by_year: z.array(z.looseObject({ year: num, count: num })).default([]),
  source: z.string(),
  note: z.string().default(""),
});
export type PermitBenchmarks = z.infer<typeof PermitBenchmarksSchema>;

export const LotReportSchema = z.looseObject({
  /** Not in CONTRACT.md: set to true on hand-made sample files so they are never shown as real. */
  fixture: z.boolean().optional().default(false),
  lot_id: z.string().min(1),
  address: z.string().min(1),
  lot: z.looseObject({
    geometry: AreaGeoJSONSchema,
    area_sqft: nullableNum,
    frontage_ft: nullableNum,
    is_corner: z.boolean().nullable(),
  }),
  zone: z.looseObject({
    code: z.string(),
    name: z.string(),
    citation: CitationSchema.nullable(),
  }),
  overlays: z
    .array(
      z.looseObject({
        // Free string: an unknown overlay type should still render.
        type: z.string(),
        name: z.string(),
        effect: z.string(),
        citation: CitationSchema.nullable(),
      }),
    )
    .default([]),
  existing_buildings: z
    .array(z.looseObject({ geometry: AreaGeoJSONSchema, footprint_sqft: nullableNum }))
    .default([]),
  answers: z.looseObject({
    can_i: CanIAnswerSchema,
    where: WhereAnswerSchema,
    cost: CostAnswerSchema,
    earnings: EarningsAnswerSchema,
    // v1.1: optional/nullable so reports from before the scope change still validate.
    best_use: BestUseAnswerSchema.nullish().transform((v) => v ?? null),
    permit_readiness: PermitReadinessSchema.nullish().transform((v) => v ?? null),
  }),
  warnings: stringList,
  disclaimer: z.string(),
  generated_at: z.string(),
  data_versions: z.record(z.string(), z.string().nullable()).default({}),
  neighborhood: NeighborhoodSchema.nullish().transform((v) => v ?? null),
  site: z.looseObject({ slope: SlopeSchema.nullish().transform((v) => v ?? null) }).nullish().transform((v) => v ?? null),
  permit_benchmarks: PermitBenchmarksSchema.nullish().transform((v) => v ?? null),
});

export type LotReport = z.infer<typeof LotReportSchema>;
export type CanIAnswer = LotReport["answers"]["can_i"];
export type WhereAnswer = LotReport["answers"]["where"];
export type CostAnswer = LotReport["answers"]["cost"];
export type EarningsAnswer = LotReport["answers"]["earnings"];
export type BestUseAnswer = NonNullable<LotReport["answers"]["best_use"]>;
export type PermitReadiness = NonNullable<LotReport["answers"]["permit_readiness"]>;
export type PermitStatus = (typeof PERMIT_STATUSES)[number];
export type ChecklistStatus = (typeof CHECKLIST_STATUSES)[number];
export type Overlay = LotReport["overlays"][number];
export type ExistingBuilding = LotReport["existing_buildings"][number];

// ---------- address index ----------

export const AddressIndexEntrySchema = z.looseObject({
  address: z.string().min(1),
  lot_id: z.string().min(1),
  lon: num,
  lat: num,
});
export const AddressIndexSchema = z.array(AddressIndexEntrySchema);
export type AddressIndexEntry = z.infer<typeof AddressIndexEntrySchema>;

// ---------- helpers ----------

export type ParseResult =
  | { ok: true; report: LotReport }
  | { ok: false; issues: string[] };

/** Validate unknown JSON as a lot report; returns readable issue strings on failure. */
export function parseLotReport(data: unknown): ParseResult {
  const result = LotReportSchema.safeParse(data);
  if (result.success) return { ok: true, report: result.data };
  return {
    ok: false,
    issues: result.error.issues.slice(0, 20).map((i) => {
      const where = i.path.length ? i.path.join(".") : "(root)";
      return `${where}: ${i.message}`;
    }),
  };
}
