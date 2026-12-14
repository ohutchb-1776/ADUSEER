import { z } from "zod";

export const TIMELINES = ["within_6_months", "6_to_12_months", "1_to_2_years", "just_exploring"] as const;

export const TIMELINE_LABELS: Record<(typeof TIMELINES)[number], string> = {
  within_6_months: "Within 6 months",
  "6_to_12_months": "In 6 to 12 months",
  "1_to_2_years": "In 1 to 2 years",
  just_exploring: "Just exploring",
};

/**
 * What a saved request is for:
 * - report_request: homeowner asks for the reviewed full report on a lot
 * - builder_match: homeowner asks to be matched with a local builder for a lot
 * - builder_signup: a builder starts the free trial (no lot)
 */
export const REQUEST_KINDS = ["report_request", "builder_match", "builder_signup"] as const;
export type RequestKind = (typeof REQUEST_KINDS)[number];

export const BUILDER_TYPES = ["adu_builder", "modular_dealer", "design_build", "other"] as const;
export const BUILDER_TYPE_LABELS: Record<(typeof BUILDER_TYPES)[number], string> = {
  adu_builder: "ADU builder or general contractor",
  modular_dealer: "Modular or manufactured home dealer",
  design_build: "Architect or design-build firm",
  other: "Something else",
};

const blankToUndefined = (v: unknown) => (typeof v === "string" && v.trim() === "" ? undefined : v);

const email = z.string().trim().max(254).pipe(z.email({ error: "Enter an email address like name@example.com." }));
const phone = z.preprocess(
  blankToUndefined,
  z
    .string()
    .trim()
    .max(40)
    .regex(/^[0-9+().\-\s]{7,}$/, { error: "Enter a phone number using digits, like 207-555-0123." })
    .optional(),
);
/** Honeypot: real people leave this empty. */
const website = z.string().max(200).optional();

const lotRequest = {
  lot_id: z.string().trim().min(1).max(128),
  address: z.string().trim().min(1).max(300),
  email,
  phone,
  timeline: z.preprocess(blankToUndefined, z.enum(TIMELINES).optional()),
  website,
};

export const ReportRequestInputSchema = z.preprocess(
  // Requests from before v1.1 have no kind: they are full-report requests.
  (v) => (v && typeof v === "object" && !("kind" in v) ? { ...v, kind: "report_request" } : v),
  z.discriminatedUnion("kind", [
    z.object({ kind: z.literal("report_request"), ...lotRequest }),
    z.object({ kind: z.literal("builder_match"), ...lotRequest }),
    z.object({
      kind: z.literal("builder_signup"),
      name: z.string().trim().min(1, { error: "Enter your name." }).max(120),
      company: z.string().trim().min(1, { error: "Enter your company name." }).max(160),
      builder_type: z.preprocess(blankToUndefined, z.enum(BUILDER_TYPES).optional()),
      email,
      phone,
      website,
    }),
  ]),
);

export type ReportRequestInput = z.infer<typeof ReportRequestInputSchema>;

export type ReportRequestRecord = DistributiveOmit<ReportRequestInput, "website"> & {
  id: string;
  created_at: string;
};
type DistributiveOmit<T, K extends PropertyKey> = T extends unknown ? Omit<T, K> : never;
