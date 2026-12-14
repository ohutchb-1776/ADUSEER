import type { ConfidenceLabel } from "./lot-report";

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export const money = (n: number | null | undefined) => (n == null ? "Not known" : usd.format(n));
export const sqft = (n: number | null | undefined) => (n == null ? "Not known" : `${int.format(n)} sq ft`);
export const feet = (n: number | null | undefined) => (n == null ? "Not known" : `${int.format(n)} ft`);
export const years = (n: number | null | undefined) =>
  n == null ? "Not known" : `${n.toFixed(n < 10 ? 1 : 0)} years`;

export const CONFIDENCE_TEXT: Record<ConfidenceLabel, { title: string; meaning: string }> = {
  high: {
    title: "High confidence",
    meaning: "Based on the city's own code text. Still confirm it with the city before you build.",
  },
  medium: {
    title: "Medium confidence",
    meaning: "Based on partial or secondary sources. Probably right, but check the details with the city.",
  },
  low: {
    title: "Low confidence",
    meaning: "We could not confirm this. Treat it as a question to ask the city, not an answer.",
  },
};

const VERIFICATION_TEXT: Record<string, string> = {
  primary_text: "Checked against the full code text",
  statute_extract: "Checked against Maine law",
  primary_snippet: "Checked against an excerpt of the code",
  secondary: "From a secondary source, not the code itself",
  conflicting: "Sources disagree",
  unverified: "Not verified",
};
export const verificationText = (v: string) => VERIFICATION_TEXT[v] ?? "Not verified";

export const LEDGE_TEXT: Record<string, string> = {
  low: "Low",
  moderate: "Moderate",
  high: "High",
  unknown: "Unknown",
};
