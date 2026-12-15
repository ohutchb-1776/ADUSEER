import type { Metadata } from "next";
import BulkCheck from "./BulkCheck";

export const metadata: Metadata = { title: "Pre-check addresses" };

export default function CheckPage() {
  return (
    <div className="wrap">
      <section className="lot-title" aria-labelledby="check-title">
        <h1 id="check-title">Pre-check addresses</h1>
        <p className="lede">Paste up to 25 Portland street addresses, one per line. Unit numbers and “Portland, ME” are fine to leave in.</p>
      </section>
      <BulkCheck />
      <div className="verify" role="note" style={{ marginTop: "3rem" }}>
        <p>
          <strong>Pre-checks are estimates.</strong> Verify every answer with the City of Portland Permitting &amp;
          Inspections office before you quote, design or build. They make the final decision.
        </p>
      </div>
    </div>
  );
}
