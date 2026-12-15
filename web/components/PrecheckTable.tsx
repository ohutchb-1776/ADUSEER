import Link from "next/link";
import { PERMIT_STATUS_TEXT, type LotSummary } from "@/lib/lot-summary";

const yesNo = (v: boolean | null) => (v === true ? "Yes" : v === false ? "No" : "Unclear");
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

/** Builder pre-check results: one row per matched lot. Used by /builders and /builders/check. */
export default function PrecheckTable({ rows, caption }: { rows: { input?: string; summary: LotSummary }[]; caption: string }) {
  return (
    <div className="table-scroll">
      <table className="data precheck">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Address</th>
            <th scope="col">Zone</th>
            <th scope="col">ADU allowed?</th>
            <th scope="col">Best use</th>
            <th scope="col">Permit status</th>
            <th scope="col">Confidence</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ input, summary: s }, i) => (
            <tr key={`${s.lot_id}-${i}`} data-testid="precheck-row">
              <th scope="row">
                <Link href={`/lot/${s.lot_id}`}>{s.address}</Link>
                {input && input.trim().toLowerCase() !== s.address.toLowerCase() && <span className="sub">You entered: {input}</span>}
              </th>
              <td data-label="Zone">{s.zone}</td>
              <td data-label="ADU allowed?">{yesNo(s.adu_allowed)}</td>
              <td data-label="Best use">{s.best_use ?? <span className="sub">Not assessed yet</span>}</td>
              <td data-label="Permit status">
                {s.permit_status ? (
                  <span className={`status-chip ${s.permit_status}`}>{PERMIT_STATUS_TEXT[s.permit_status]}</span>
                ) : (
                  <span className="sub">Not assessed yet</span>
                )}
              </td>
              <td data-label="Confidence">{cap(s.confidence_label)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
