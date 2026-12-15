import type { Metadata } from "next";
import { Suspense } from "react";
import LotFinder from "./LotFinder";

export const metadata: Metadata = { title: "Find lots" };

export default function FindPage() {
  return (
    <div className="wrap">
      <section className="lot-title" aria-labelledby="find-title">
        <h1 id="find-title">Find lots across Portland</h1>
        <p className="lede">
          Every residential lot in the city, pre-checked. Filter by zone, buildable area, cost and permit status, then
          open a lot or export the list. Your filters stay in your browser.
        </p>
      </section>
      <Suspense fallback={<p className="sub">Loading the lot finder…</p>}>
        <LotFinder />
      </Suspense>
    </div>
  );
}
