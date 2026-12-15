import type { Metadata } from "next";
import Link from "next/link";
import BuilderSignupForm from "@/components/BuilderSignupForm";
import PrecheckTable from "@/components/PrecheckTable";
import { loadLotReport, showFixtures } from "@/lib/data";
import { summarizeLot } from "@/lib/lot-summary";

export const metadata: Metadata = { title: "For ADU builders" };
export const dynamic = "force-dynamic";

const SAMPLE_LOTS = ["fixture-001", "fixture-003", "fixture-002"];
// Real test lots (data/test_addresses.csv) used when fixtures are hidden (production default).
const REAL_SAMPLE_LOTS = ["272-O006001", "069-C012001", "017-G040001"];

export default async function BuildersPage() {
  const fixtures = showFixtures();
  const sample = (await Promise.all((fixtures ? SAMPLE_LOTS : REAL_SAMPLE_LOTS).map(loadLotReport)))
    .flatMap((r) => (r.status === "ok" ? [{ summary: summarizeLot(r.report) }] : []));

  return (
    <div className="wrap">
      <section className="builder-hero" aria-labelledby="builders-title">
        <h1 id="builders-title">Builder tools</h1>
        <p className="lede">Zone, ADU allowance, best use and permit gaps for each lead address, before the site visit.</p>
        <div className="cta-row">
          <Link className="btn" href="/builders/check">
            Pre-check addresses
          </Link>
          <Link className="btn secondary" href="/builders/find">
            Find lots
          </Link>
          <a className="btn secondary" href="#trial">
            Free trial
          </a>
        </div>
        {sample.length > 0 && (
          <figure className="sample-table">
            <PrecheckTable rows={sample} caption={fixtures ? "Sample pre-check (test lots, not real addresses)"
              : "Sample pre-check, three Portland lots"} />
          </figure>
        )}
      </section>

      <section className="answers" aria-labelledby="offer-title">
        <h2 id="offer-title">Included</h2>
        <article className="answer">
          <div className="answer-q">
            <h3>Pre-check</h3>
          </div>
          <div>
            <p className="answer-summary">Setbacks, buildable area, slope, ledge, crane access, overlays.</p>
          </div>
        </article>
        <article className="answer">
          <div className="answer-q">
            <h3>Permit packet</h3>
          </div>
          <div>
            <p className="answer-summary">Permit path, reviews triggered, checklist, fee estimate, site plan PDF.</p>
          </div>
        </article>
        <article className="answer">
          <div className="answer-q">
            <h3>Shareable report</h3>
          </div>
          <div>
            <p className="answer-summary">One link per lot: options, cost and rent ranges, confidence per answer.</p>
          </div>
        </article>
      </section>

      <section className="report-cta" id="trial" aria-labelledby="trial-title">
        <div>
          <h2 id="trial-title">Free trial: 5 pre-checks</h2>
        </div>
        <div>
          <p>No card. Pay per pre-check or subscribe after.</p>
          <BuilderSignupForm />
        </div>
      </section>

      <div className="verify" role="note" style={{ marginTop: "3rem" }}>
        <p>
          Estimates. Confirm with Portland Permitting &amp; Inspections before quoting or building.
        </p>
      </div>
    </div>
  );
}
