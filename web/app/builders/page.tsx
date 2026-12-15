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
        <h1 id="builders-title">Know what a Portland lot allows before you drive out.</h1>
        <p className="lede">
          Paste the addresses from this week’s leads. For each lot you get the zone, whether an ADU is allowed, the best
          use of the whole lot, and what stands between it and a permit.
        </p>
        <div className="cta-row">
          <Link className="btn" href="/builders/check">
            Pre-check addresses
          </Link>
          <Link className="btn secondary" href="/builders/find">
            Find lots citywide
          </Link>
          <a className="btn secondary" href="#trial">
            Start a free trial
          </a>
        </div>
        {sample.length > 0 && (
          <figure className="sample-table">
            <PrecheckTable rows={sample} caption={fixtures ? "What a pre-check looks like (three sample lots, not real addresses)"
              : "What a pre-check looks like (three Portland test lots)"} />
          </figure>
        )}
      </section>

      <section className="answers" aria-labelledby="offer-title">
        <h2 id="offer-title">What you get</h2>
        <article className="answer">
          <div className="answer-q">
            <h3>A pre-check before the site visit</h3>
          </div>
          <div>
            <p className="answer-summary">Skip the drive to lots that can’t take an ADU.</p>
            <p>
              Setbacks, buildable area, ledge risk, crane access and overlays such as shoreland or historic districts,
              checked from city and state data before anyone gets in the truck.
            </p>
          </div>
        </article>
        <article className="answer">
          <div className="answer-q">
            <h3>Permit-ready packet (preliminary)</h3>
          </div>
          <div>
            <p className="answer-summary">Start the permit with the checklist already sorted.</p>
            <p>
              Each lot shows the permit path, the reviews it triggers, what you already have and what is still needed, an
              estimate of city fees, and a preliminary site plan PDF to mark up.
            </p>
          </div>
        </article>
        <article className="answer">
          <div className="answer-q">
            <h3>A report to share with the homeowner</h3>
          </div>
          <div>
            <p className="answer-summary">Send one link instead of explaining zoning on the phone.</p>
            <p>
              Every lot page has a share button. Homeowners see the options for their lot, cost and rent ranges, and how
              sure we are about each answer.
            </p>
          </div>
        </article>
      </section>

      <section className="report-cta" id="trial" aria-labelledby="trial-title">
        <div>
          <h2 id="trial-title">Start a free trial: 5 pre-checks</h2>
        </div>
        <div>
          <p>No card needed. After the trial you can pay per pre-check or subscribe; we’ll walk you through the options.</p>
          <BuilderSignupForm />
        </div>
      </section>

      <div className="verify" role="note" style={{ marginTop: "3rem" }}>
        <p>
          <strong>Pre-checks are estimates.</strong> Verify every answer with the City of Portland Permitting &amp;
          Inspections office before you quote, design or build. They make the final decision.
        </p>
      </div>
    </div>
  );
}
