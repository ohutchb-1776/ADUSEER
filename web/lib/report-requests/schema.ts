import { z } from "zod";

export const TIMELINES = ["within_6_months", "6_to_12_months", "1_to_2_years", "just_exploring"] as const;

export const TIMELINE_LABELS: Record<(typeof TIMELINES)[number], string> = {
  within_6_months: "Within 6 months",
  "6_to_12_months": "In 6 to 12 months",
  "1_to_2_years": "In 1 to 2 years",
  just_exploring: "Just exploring",
};

const blankToUndefined = (v: unknown) => (typeof v === "string" && v.trim() === "" ? undefined : v);

export const ReportRequestInputSchema = z.object({
  lot_id: z.string().trim().min(1).max(128),
  address: z.string().trim().min(1).max(300),
  email: z.string().trim().max(254).pipe(z.email({ error: "Enter an email address like name@example.com." })),
  phone: z.preprocess(
    blankToUndefined,
    z
      .string()
      .trim()
      .max(40)
      .regex(/^[0-9+().\-\s]{7,}$/, { error: "Enter a phone number using digits, like 207-555-0123." })
      .optional(),
  ),
  timeline: z.preprocess(blankToUndefined, z.enum(TIMELINES).optional()),
  /** Honeypot: real people leave this empty. */
  website: z.string().max(200).optional(),
});

export type ReportRequestInput = z.infer<typeof ReportRequestInputSchema>;

export interface ReportRequestRecord extends Omit<ReportRequestInput, "website"> {
  id: string;
  created_at: string;
}
