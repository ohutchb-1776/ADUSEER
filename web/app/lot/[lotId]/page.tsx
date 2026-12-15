import { notFound } from "next/navigation";
import type { Metadata } from "next";
import Link from "next/link";
import { CanIAnswerRow, Citations, CostAnswerRow, EarningsAnswerRow, WhereAnswerRow } from "@/components/answers";
import { BestUseRow, PermitReadinessRow, REVIEW_NAMES } from "@/components/builder-answers";
import LotPlan from "@/components/LotPlan";
import ShareButton from "@/components/ShareButton";
import ReportRequestForm from "@/components/ReportRequestForm";
import { NeighborhoodSection } from "@/components/NeighborhoodSection";
import { PermitTimeline, SlopeNote } from "@/components/SiteContext";
import { PERMIT_STATUS_TEXT } from "@/lib/lot-summary";
import { loadLotReport, publicDataFileExists } from "@/lib/data";
import { sqft } from "@/lib/format";
import { buildPlan } from "@/lib/plan";

// Engine output can change on disk at any time; always read the current file.
export const dynamic = "force-dynamic";

const OVERLAY_NAMES: Record<string, string> = {
  shoreland: "Shoreland zone",
  resource_protection: "Resource protection zone",
  historic: "Historic district",
  flood: "Flood zone",
  island: "Island lot",
};

export async function generateMetadata({ params }: PageProps<"/lot/[lotId]">): Promise<Metadata> {
  const { lotId } = await params;
  const res = await loadLotReport(lotId);
  return { title: res.status === "ok" ? res.report.address : "Lot not found" };
}

export default async function LotPage({ params }: PageProps<"/lot/[lotId]">) {
  const { lotId } = await params;
  const res = await loadLotReport(lotId);

  // Renders ./not-found.tsx with a real 404 status.
  if (res.status === "not_found") notFound();

  if (res.status === "invalid") {
    return (
      <div className="wrap error-state">
        <h1>This lot report couldn’t be read</h1>
        <p>
          The data for this lot is incomplete, so we are not showing an answer rather than risk showing a wrong one.
          Try again later, or contact the City of Portland Permitting &amp; Inspections office directly.
        </p>
        <details>
          <summary>Technical details</summary>
          <pre>{res.issues.join("\n")}</pre>
        </details>
        <p>
          <Link href="/">Check another address</Link>
        </p>
      </div>
    );
  }

  const r = res.report;
  const plan = buildPlan(r);
  const { can_i, where, cost, earnings, best_use, permit_readiness } = r.answers;
  // The site plan PDF is made by another workstream; link it only once the file exists.
  const pdf = permit_readiness?.site_plan_pdf ?? null;
  const sitePlanUrl = pdf && (await publicDataFileExists(pdf)) ? pdf : null;
  const sitePlanInput = {
    plan,
    address: r.address,
    lotId: r.lot_id,
    zone: r.zone.name && r.zone.name !== r.zone.code ? `${r.zone.code}, ${r.zone.name}` : r.zone.code,
    lotSqft: r.lot.area_sqft,
    frontageFt: r.lot.frontage_ft,
    setbacks: where.setbacks_ft,
    buildableSqft: where.buildable_area_sqft,
    maxFootprintSqft: where.max_adu_footprint_sqft,
    maxHeightFt: where.max_height_ft,
    slope: r.site?.slope ?? null,
    permitStatus: permit_readiness ? PERMIT_STATUS_TEXT[permit_readiness.status] : null,
    reviews: (permit_readiness?.reviews_triggered ?? []).map((x) => REVIEW_NAMES[x.type] ?? x.type),
    generatedAt: r.generated_at,
  };

  return (
    <>
      {r.fixture && (
        <div className="fixture-banner" role="note">
          <div className="wrap">
            <p>Sample data. This is a made-up lot used for testing, not a real Portland address or a real result.</p>
          </div>
        </div>
      )}
      <div className="wrap">
        <div className="lot-title">
          <h1>{r.address}</h1>
          <dl className="facts">
            <div>
              <dt>Zone</dt>
              <dd>
                {r.zone.code}
                {r.zone.name && r.zone.name !== r.zone.code ? `, ${r.zone.name}` : ""}
              </dd>
            </div>
            <div>
              <dt>Lot size</dt>
              <dd>{sqft(r.lot.area_sqft)}</dd>
            </div>
            <div>
              <dt>Street frontage</dt>
              <dd>{r.lot.frontage_ft == null ? "Not known" : `${r.lot.frontage_ft} ft`}</dd>
            </div>
            {r.lot.is_corner && (
              <div>
                <dt>Corner lot</dt>
                <dd>Yes</dd>
              </div>
            )}
          </dl>
          <div className="verify" role="note">
            <p>
              <strong>This is an estimate.</strong> Verify every answer with the City of Portland Permitting &amp;
              Inspections office before you plan, buy or build. They make the final decision.
            </p>
          </div>
          <ShareButton />
        </div>

        <LotPlan plan={plan} buildableSqft={where.buildable_area_sqft} maxHeightFt={where.max_height_ft} />
        {r.site?.slope && <SlopeNote s={r.site.slope} />}

        {r.warnings.length > 0 && (
          <div className="caution" style={{ marginTop: "2rem" }} role="note">
            <strong>Notes about this lot’s data</strong>
            <ul>
              {r.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        <section className="answers" aria-labelledby="answers-title">
          <h2 id="answers-title">Your four answers</h2>
          <p>Each answer says how sure we are. Open the code sections to see where it comes from.</p>
          <CanIAnswerRow a={can_i} />
          <WhereAnswerRow a={where} />
          <CostAnswerRow a={cost} />
          <EarningsAnswerRow a={earnings} />
        </section>

        <section className="answers" aria-labelledby="builder-title">
          <h2 id="builder-title">Best use and permit readiness</h2>
          <p>What a builder needs before a site visit: the options for the whole lot, and what stands between it and a permit.</p>
          <BestUseRow a={best_use} />
          <PermitReadinessRow a={permit_readiness} lotId={r.lot_id} sitePlanUrl={sitePlanUrl} sitePlanInput={sitePlanInput} />
        </section>

        {r.permit_benchmarks && <PermitTimeline b={r.permit_benchmarks} />}

        {r.neighborhood && <NeighborhoodSection n={r.neighborhood} />}

        {r.overlays.length > 0 && (
          <section className="section" aria-labelledby="overlays-title">
            <h2 id="overlays-title">Special rules that apply here</h2>
            <ul className="overlays">
              {r.overlays.map((o, i) => (
                <li key={i}>
                  <h3>{o.name || OVERLAY_NAMES[o.type] || o.type}</h3>
                  <p>{o.effect}</p>
                  {o.citation && <Citations citations={[o.citation]} />}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* AC-21 / EC-5: no paid report for condominium parcels (association approval decides first). */}
        <ReportRequestForm
          lotId={r.lot_id}
          address={r.address}
          allowOrder={(can_i as { principal_structure?: unknown }).principal_structure !== "condo"}
        />

        <p className="plan-note" style={{ marginTop: "3rem" }}>
          {r.disclaimer} Report generated {r.generated_at.slice(0, 10)}.
        </p>
      </div>
    </>
  );
}
