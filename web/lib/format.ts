import type { ConfidenceLabel } from "./lot-report";

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export const money = (n: number | null | undefined) => (n == null ? "Not known" : usd.format(n));
/** $263k style, for headlines. */
export const kmoney = (n: number | null | undefined) =>
  n == null ? "Not known" : Math.abs(n) >= 1000 ? `$${Math.round(n / 1000).toLocaleString("en-US")}k` : usd.format(n);
export const sqft = (n: number | null | undefined) => (n == null ? "Not known" : `${int.format(n)} sq ft`);
export const feet = (n: number | null | undefined) => (n == null ? "Not known" : `${int.format(n)} ft`);
export const years = (n: number | null | undefined) =>
  n == null ? "Not known" : `${n.toFixed(n < 10 ? 1 : 0)} years`;

export const CONFIDENCE_TEXT: Record<ConfidenceLabel, { title: string; meaning: string }> = {
  high: { title: "High confidence", meaning: "From code text" },
  medium: { title: "Medium confidence", meaning: "Partial or secondary sources" },
  low: { title: "Low confidence", meaning: "Unconfirmed. Ask the city." },
};

const VERIFICATION_TEXT: Record<string, string> = {
  primary_text: "Code text",
  statute_extract: "Maine statute",
  primary_snippet: "Code excerpt",
  secondary: "Secondary source",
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
