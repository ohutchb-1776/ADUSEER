import { notFound } from "next/navigation";
import type { Metadata } from "next";
import Link from "next/link";
import { CanIAnswerRow, Citations, Notes, CostAnswerRow, EarningsAnswerRow, WhereAnswerRow } from "@/components/answers";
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
        <h1>Report unreadable</h1>
        <p>Data for this lot is incomplete. No answer shown.</p>
        <details>
          <summary>Technical details</summary>
          <pre>{res.issues.join("\n")}</pre>
        </details>
        <p>
          <Link href="/">Look up another address</Link>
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

  const slope = r.site?.slope ?? null;
  const SLOPE_WORD: Record<string, string> = { flat: "Flat", gentle: "Gentle", moderate: "Moderate", steep: "Steep" };
  const sections: [string, string][] = [
    ["plan", "Plan"],
    ["allowed", "Allowed"],
    ["placement", "Placement"],
    ["cost", "Cost"],
    ["income", "Income"],
    ["best-use", "Best use"],
    ["permit", "Permit"],
    ...(r.permit_benchmarks ? ([["timeline", "Timeline"]] as [string, string][]) : []),
    ...(r.neighborhood ? ([["area", "Nearby"]] as [string, string][]) : []),
    ["get-report", "Request"],
  ];

  return (
    <>
      {r.fixture && (
        <div className="fixture-banner" role="note">
          <div className="wrap">
            <p>Sample data. Test lot, not a real Portland address.</p>
          </div>
        </div>
      )}
      <div className="lot-head">
        <div className="wrap">
          <div className="lot-head-row">
            <h1>{r.address}</h1>
            <ShareButton />
          </div>
          <dl className="stat-strip">
            <div>
              <dt>Zone</dt>
              <dd title={r.zone.name ?? undefined}>{r.zone.code}</dd>
            </div>
            <div>
              <dt>Lot</dt>
              <dd>{sqft(r.lot.area_sqft)}</dd>
            </div>
            <div>
              <dt>Frontage</dt>
              <dd>{r.lot.frontage_ft == null ? "Not known" : `${r.lot.frontage_ft} ft`}</dd>
            </div>
            <div>
              <dt>Buildable</dt>
              <dd>{sqft(where.buildable_area_sqft)}</dd>
            </div>
            {slope && (
              <div>
                <dt>Slope</dt>
                <dd>
                  {SLOPE_WORD[slope.risk] ?? slope.risk}
                  {slope.grade_pct != null ? `, ${Math.round(slope.grade_pct)}%` : ""}
                </dd>
              </div>
            )}
            {r.lot.is_corner && (
              <div>
                <dt>Corner</dt>
                <dd>Yes</dd>
              </div>
            )}
            {permit_readiness && (
              <div>
                <dt>Permit</dt>
                <dd>
                  <span className={`status-dot ${permit_readiness.status}`} aria-hidden="true" />
                  {PERMIT_STATUS_TEXT[permit_readiness.status]}
                </dd>
              </div>
            )}
          </dl>
          {r.zone.name && r.zone.name !== r.zone.code && <p className="lot-head-sub">{r.zone.name}</p>}
        </div>
      </div>
      <nav className="section-bar" aria-label="Report sections">
        <div className="wrap">
          {sections.map(([id, label]) => (
            <a key={id} href={`#${id}`}>
              {label}
            </a>
          ))}
        </div>
      </nav>
      <div className="wrap lot-body">
        <p className="estimate-line" role="note">
          Estimate from public data. Confirm with Portland Permitting &amp; Inspections.
        </p>

        <section id="plan" className="plan-section" aria-label="Lot plan">
          <LotPlan plan={plan} buildableSqft={where.buildable_area_sqft} maxHeightFt={where.max_height_ft} />
          {slope && <SlopeNote s={slope} />}
          {r.warnings.length > 0 && <Notes notes={r.warnings} label="Data notes" />}
        </section>

        <section className="answers" aria-labelledby="answers-title">
          <h2 id="answers-title">ADU</h2>
          <CanIAnswerRow a={can_i} />
          <WhereAnswerRow a={where} />
          <CostAnswerRow a={cost} />
          <EarningsAnswerRow a={earnings} />
        </section>

        <section className="answers" aria-labelledby="builder-title">
          <h2 id="builder-title">Whole lot and permit</h2>
          <BestUseRow a={best_use} />
          <PermitReadinessRow a={permit_readiness} lotId={r.lot_id} sitePlanUrl={sitePlanUrl} sitePlanInput={sitePlanInput} />
        </section>

        {r.permit_benchmarks && <PermitTimeline b={r.permit_benchmarks} />}

        {r.neighborhood && <NeighborhoodSection n={r.neighborhood} />}

        {r.overlays.length > 0 && (
          <section className="section" aria-labelledby="overlays-title">
            <h2 id="overlays-title">Overlays</h2>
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
          {r.disclaimer} Generated {r.generated_at.slice(0, 10)}.
        </p>
      </div>
    </>
  );
}
