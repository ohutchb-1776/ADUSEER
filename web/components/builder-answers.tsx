/** Builder answers: best use and permit readiness. */
import { AnswerRow, Citations } from "@/components/answers";
import SitePlanButton from "@/components/SitePlanButton";
import type { SitePlanInput } from "@/lib/site-plan-pdf";
import { kmoney, money, sqft, years } from "@/lib/format";
import type { BestUseAnswer, BestUseOption, ChecklistStatus, Citation, PermitReadiness } from "@/lib/lot-report";
import { PERMIT_STATUS_TEXT } from "@/lib/lot-summary";

type Range = { low: number | null; likely: number | null; high: number | null } | null;

const rangeText = (r: Range) =>
  r == null || r.likely == null ? "Not known" : r.low != null && r.high != null ? `${money(r.low)} to ${money(r.high)}` : money(r.likely);

const allowedText = (v: boolean | null) => (v === true ? "Allowed" : v === false ? "Not allowed" : "Unclear");

export function BestUseRow({ a }: { a: BestUseAnswer | null }) {
  if (!a) {
    return (
      <NotAssessed id="best-use" question="Best use" text="Not assessed." />
    );
  }
  const citations = [...a.citations, ...a.options.flatMap((o) => o.citations)];
  return (
    <AnswerRow id="best-use" question="Best use" headline={bestUseHeadline(a)} label={a.confidence_label} caveats={a.caveats}>
      <ul className="options-compare" aria-label="Options compared">
        {a.options.map((o) => (
          <OptionColumn key={o.id} o={o} recommended={o.id === a.recommended_option_id} siteVisit={o.id === a.site_visit_option_id} />
        ))}
      </ul>
      <Citations citations={dedupe(citations)} />
    </AnswerRow>
  );
}

function OptionColumn({ o, recommended, siteVisit = false }: { o: BestUseOption; recommended: boolean; siteVisit?: boolean }) {
  const off = o.allowed === false;
  return (
    <li className={`option${recommended ? " recommended" : ""}${off ? " off" : ""}`} data-option={o.id}>
      {/* Six fixed children so the columns line up row by row (CSS subgrid). */}
      <p className="option-tag">{recommended ? "Recommended" : siteVisit ? "Check on site" : ""}</p>
      <h4>{o.label}</h4>
      <p className={`option-allowed ${o.allowed === true ? "yes" : o.allowed === false ? "no" : "unclear"}`}>
        {allowedText(o.allowed)}
      </p>
      <dl>
        <div>
          <dt>Homes added</dt>
          <dd>{o.units_added ?? "Not known"}</dd>
        </div>
        <div>
          <dt>Footprint</dt>
          <dd>{sqft(o.buildable_footprint_sqft)}</dd>
        </div>
        <div>
          <dt>Build cost</dt>
          <dd>{off ? "n/a" : rangeText(o.est_cost)}</dd>
        </div>
        <div>
          <dt>Rent / mo</dt>
          <dd>{off ? "n/a" : money(o.est_monthly_income)}</dd>
        </div>
        <div>
          <dt>Payback</dt>
          <dd>{off ? "n/a" : years(o.payback_years)}</dd>
        </div>
        <div>
          <dt>Value added</dt>
          <dd>{off ? "n/a" : rangeText(o.value_added_estimate)}</dd>
        </div>
      </dl>
      {o.blockers.length + o.reviews_triggered.length === 0 ? (
        <p className="option-notes none">No blockers</p>
      ) : (
        <ul className="option-notes">
          {o.blockers.map((b, i) => (
            <li key={`b${i}`} className="blocker">
              {b}
            </li>
          ))}
          {o.reviews_triggered.map((r, i) => (
            <li key={`r${i}`}>Review: {r}</li>
          ))}
        </ul>
      )}
      <p className="option-confidence">{o.confidence_label[0].toUpperCase() + o.confidence_label.slice(1)} confidence</p>
    </li>
  );
}

export const REVIEW_NAMES: Record<string, string> = {
  historic_coa: "Historic preservation: certificate of appropriateness",
  shoreland: "Shoreland zoning permit",
  flood: "Flood zone development permit",
  site_plan: "Site plan review",
  sewer_connection: "Sewer connection permit",
  sprinkler: "Fire sprinkler review",
  planning_board: "Planning Board review",
};

const CHECK_TEXT: Record<ChecklistStatus, string> = {
  have: "Have it",
  needed: "Needed",
  unknown: "Unknown",
  blocker: "Blocker",
};

export function PermitReadinessRow({ a, lotId, sitePlanUrl, sitePlanInput }: {
  a: PermitReadiness | null;
  lotId: string;
  sitePlanUrl: string | null;
  /** Lets the browser draw a PDF for lots without a pre-rendered one. */
  sitePlanInput?: Omit<SitePlanInput, "url">;
}) {
  if (!a) {
    return <NotAssessed id="permit" question="Permit readiness" text="Not assessed." />;
  }
  const citations = dedupe([
    ...a.citations,
    ...a.permit_path.map((s) => s.citation),
    ...a.reviews_triggered.map((r) => r.citation),
    ...a.checklist.map((c) => c.citation),
  ]);
  return (
    <AnswerRow
      id="permit"
      question="Permit readiness"
      headline={permitHeadline(a)}
      label={a.confidence_label}
      caveats={a.caveats}
      before={
        <p className={`permit-status ${a.status}`} data-testid="permit-status">
          {PERMIT_STATUS_TEXT[a.status]}
        </p>
      }
    >
      {a.checklist.length > 0 && (
        <div className="block">
          <h4>Checklist</h4>
          <ul className="checklist">
            {a.checklist.map((c) => (
              <li key={c.id} data-status={c.status}>
                <span className="check-mark" aria-hidden="true" />
                <div>
                  <strong>{c.item}</strong>
                  <span className="check-state">
                    {CHECK_TEXT[c.status]}
                    {c.source ? ` (${c.source === "data" ? "public data" : c.source === "rule" ? "code" : c.source})` : ""}
                  </span>
                  {c.note && <p>{c.note}</p>}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {a.reviews_triggered.length > 0 && (
        <div className="block">
          <h4>Reviews triggered</h4>
          <ul className="reviews">
            {a.reviews_triggered.map((r, i) => (
              <li key={i}>
                <strong>{REVIEW_NAMES[r.type] ?? r.type}</strong>
                <p>{r.why}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {a.permit_path.length > 0 && (
        <div className="block">
          <h4>Permit path</h4>
          <ol className="permit-path">
            {a.permit_path.map((s, i) => (
              <li key={i}>
                <strong>{s.step}</strong>
                <span>{[s.who, s.typical_duration].filter(Boolean).join(", ")}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      <dl className="figures">
        <div>
          <dt>City fees</dt>
          <dd>{money(a.fees_estimate?.likely)}</dd>
        </div>
        <div>
          <dt>Fee range</dt>
          <dd>{a.fees_estimate ? rangeText(a.fees_estimate) : "Not known"}</dd>
        </div>
      </dl>

      <div className="site-plan">
        {sitePlanUrl ? (
          <a className="btn" href={sitePlanUrl} download={`site-plan-${lotId}.pdf`}>
            Download site plan PDF
          </a>
        ) : sitePlanInput ? (
          <SitePlanButton input={sitePlanInput} />
        ) : (
          <p className="plan-note" data-testid="site-plan-missing">
            No PDF for this lot. <a href="#get-report">Request the packet</a>.
          </p>
        )}
        <p className="plan-note">Preliminary. Not for construction.</p>
      </div>

      <Citations citations={citations} />
    </AnswerRow>
  );
}

function bestUseHeadline(a: BestUseAnswer): string {
  const rec = a.options.find((o) => o.id === a.recommended_option_id);
  if (!rec) return `${a.options.length} options compared.`;
  const parts = [`${rec.label}.`];
  if (rec.est_cost?.likely != null) parts.push(`${kmoney(rec.est_cost.likely)} build`);
  if (rec.est_monthly_income != null) parts.push(`${money(rec.est_monthly_income)}/mo rent`);
  return parts.length > 1 ? `${parts[0]} ${parts.slice(1).join(", ")}.` : parts[0];
}

function permitHeadline(a: PermitReadiness): string {
  const need = a.checklist.filter((c) => c.status === "needed" || c.status === "unknown").length;
  const block = a.checklist.filter((c) => c.status === "blocker").length;
  const bits = [
    `${a.reviews_triggered.length} review${a.reviews_triggered.length === 1 ? "" : "s"} triggered`,
    `${need} item${need === 1 ? "" : "s"} to gather`,
  ];
  if (block) bits.push(`${block} blocker${block === 1 ? "" : "s"}`);
  if (a.fees_estimate?.likely != null) bits.push(`about ${money(a.fees_estimate.likely)} in city fees`);
  return `${bits.join(", ")}.`.replace(/^./, (c) => c.toUpperCase());
}

function NotAssessed({ id, question, text }: { id: string; question: string; text: string }) {
  return (
    <article className="answer" aria-labelledby={`${id}-q`} data-testid={`answer-${id}`}>
      <div className="answer-q">
        <h3 id={`${id}-q`}>{question}</h3>
      </div>
      <div>
        <p className="answer-summary">{text}</p>
      </div>
    </article>
  );
}

function dedupe(list: (Citation | null)[]): Citation[] {
  const seen = new Set<string>();
  return list.filter((c): c is Citation => {
    if (!c) return false;
    const key = `${c.rule_id}|${c.code_section}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
