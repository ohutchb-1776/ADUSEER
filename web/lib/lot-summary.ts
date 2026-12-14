/**
 * One-row summary of a lot report, for the builder pre-check table and its CSV export.
 * Pure (no file access) so it can be unit tested.
 */
import type { ConfidenceLabel, LotReport, PermitStatus } from "./lot-report";

/** Most addresses one builder pre-check request can hold. */
export const MAX_ADDRESSES = 25;

export const PERMIT_STATUS_TEXT: Record<PermitStatus, string> = {
  ready_to_design: "Ready to design",
  needs_info: "Needs information",
  likely_blocked: "Likely blocked",
};

export interface LotSummary {
  lot_id: string;
  address: string;
  fixture: boolean;
  zone: string;
  adu_allowed: boolean | null;
  best_use: string | null;
  permit_status: PermitStatus | null;
  confidence_label: ConfidenceLabel;
}

const RANK: Record<ConfidenceLabel, number> = { low: 0, medium: 1, high: 2 };

export function summarizeLot(r: LotReport): LotSummary {
  const { can_i, best_use, permit_readiness } = r.answers;
  const recommended = best_use?.options.find((o) => o.id === best_use.recommended_option_id) ?? null;
  // Overall confidence is the weakest of the answers a builder acts on.
  const labels = [can_i.confidence_label, best_use?.confidence_label, permit_readiness?.confidence_label].filter(
    (l): l is ConfidenceLabel => Boolean(l),
  );
  const confidence_label = labels.reduce((a, b) => (RANK[b] < RANK[a] ? b : a));
  return {
    lot_id: r.lot_id,
    address: r.address,
    fixture: r.fixture,
    zone: r.zone.code,
    adu_allowed: can_i.adu_allowed,
    best_use: recommended?.label ?? null,
    permit_status: permit_readiness?.status ?? null,
    confidence_label,
  };
}

export type CheckRow =
  | { input: string; status: "matched"; summary: LotSummary }
  | { input: string; status: "unreadable"; lot_id: string; address: string }
  | { input: string; status: "unmatched" };

const csvCell = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
const yesNo = (v: boolean | null) => (v === true ? "Yes" : v === false ? "No" : "Unclear");

/** CSV with one line per pasted address, in the order pasted. `origin` makes the lot links absolute. */
export function rowsToCsv(rows: CheckRow[], origin: string): string {
  const header = ["Address you entered", "Matched address", "Zone", "ADU allowed", "Best use", "Permit status", "Confidence", "Lot page"];
  const lines = rows.map((r) => {
    if (r.status === "unmatched") return [r.input, "No match", "", "", "", "", "", ""];
    if (r.status === "unreadable") return [r.input, r.address, "", "", "", "Report couldn't be read", "", `${origin}/lot/${r.lot_id}`];
    const s = r.summary;
    return [
      r.input,
      s.address,
      s.zone,
      yesNo(s.adu_allowed),
      s.best_use ?? "Not assessed yet",
      s.permit_status ? PERMIT_STATUS_TEXT[s.permit_status] : "Not assessed yet",
      s.confidence_label,
      `${origin}/lot/${s.lot_id}`,
    ];
  });
  return [header, ...lines].map((l) => l.map(csvCell).join(",")).join("\r\n") + "\r\n";
}
