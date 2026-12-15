import type { Metadata } from "next";
import BulkCheck from "./BulkCheck";

export const metadata: Metadata = { title: "Pre-check addresses" };

export default function CheckPage() {
  return (
    <div className="wrap">
      <section className="lot-title" aria-labelledby="check-title">
        <h1 id="check-title">Pre-check addresses</h1>
        <p className="lede">Up to 25 Portland addresses, one per line. Unit numbers and “Portland, ME” are ignored.</p>
      </section>
      <BulkCheck />
      <div className="verify" role="note" style={{ marginTop: "3rem" }}>
        <p>
          Estimates. Confirm with Portland Permitting &amp; Inspections before quoting or building.
        </p>
      </div>
    </div>
  );
}
