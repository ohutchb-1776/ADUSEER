import type { Metadata } from "next";
import { Suspense } from "react";
import LotFinder from "./LotFinder";

export const metadata: Metadata = { title: "Find lots" };

export default function FindPage() {
  return (
    <div className="wrap">
      <section className="lot-title" aria-labelledby="find-title">
        <h1 id="find-title">Find lots</h1>
        <p className="lede">
          15,760 residential lots, pre-checked. Filter, map, export CSV. Filters stay in the browser.
        </p>
      </section>
      <Suspense fallback={<p className="sub">Loading…</p>}>
        <LotFinder />
      </Suspense>
    </div>
  );
}
