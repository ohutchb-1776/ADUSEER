/**
 * v1.1 answers for builders: "Best use of this lot" and "Permit readiness".
 * Same ruled-row layout (question on the left, confidence under it) as the four answers.
 */
import { AnswerRow, Citations } from "@/components/answers";
import SitePlanButton from "@/components/SitePlanButton";
import type { SitePlanInput } from "@/lib/site-plan-pdf";
import { money, sqft, years } from "@/lib/format";
import type { BestUseAnswer, BestUseOption, ChecklistStatus, Citation, PermitReadiness } from "@/lib/lot-report";
import { PERMIT_STATUS_TEXT } from "@/lib/lot-summary";

type Range = { low: number | null; likely: number | null; high: number | null } | null;

const rangeText = (r: Range) =>
  r == null || r.likely == null ? "Not known" : r.low != null && r.high != null ? `${money(r.low)} to ${money(r.high)}` : money(r.likely);

const allowedText = (v: boolean | null) => (v === true ? "Allowed" : v === false ? "Not allowed" : "Unclear");

export function BestUseRow({ a }: { a: BestUseAnswer | null }) {
  if (!a) {
    return (
      <NotAssessed id="best-use" question="Best use of this lot" text="Best-use options for this lot haven’t been worked out yet." />
    );
  }
  const citations = [...a.citations, ...a.options.flatMap((o) => o.citations)];
  return (
    <AnswerRow id="best-use" question="Best use of this lot" summary={a.summary} label={a.confidence_label} caveats={a.caveats}>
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
      <p className="option-tag">{recommended ? "Recommended" : siteVisit ? "Worth checking on the site visit" : ""}</p>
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
          <dt>Footprint that fits</dt>
          <dd>{sqft(o.buildable_footprint_sqft)}</dd>
        </div>
        <div>
          <dt>Build cost</dt>
          <dd>{off ? "n/a" : rangeText(o.est_cost)}</dd>
        </div>
        <div>
          <dt>Monthly rent</dt>
          <dd>{off ? "n/a" : money(o.est_monthly_income)}</dd>
        </div>
        <div>
          <dt>Pays back in</dt>
          <dd>{off ? "n/a" : years(o.payback_years)}</dd>
        </div>
        <div>
          <dt>Value added</dt>
          <dd>{off ? "n/a" : rangeText(o.value_added_estimate)}</dd>
        </div>
      </dl>
      {o.blockers.length + o.reviews_triggered.length === 0 ? (
        <p className="option-notes none">No blockers found</p>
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
    return <NotAssessed id="permit" question="Permit readiness" text="Permit readiness for this lot hasn’t been worked out yet." />;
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
      summary={a.summary}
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
          <h4>What’s in hand and what’s missing</h4>
          <ul className="checklist">
            {a.checklist.map((c) => (
              <li key={c.id} data-status={c.status}>
                <span className="check-mark" aria-hidden="true" />
                <div>
                  <strong>{c.item}</strong>
                  <span className="check-state">
                    {CHECK_TEXT[c.status]}
                    {c.source ? `, from ${c.source === "data" ? "public data" : c.source === "rule" ? "the code" : `the ${c.source}`}` : ""}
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
          <h4>Reviews this project triggers</h4>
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
          <dt>City fees, likely</dt>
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
            No printable PDF for this lot yet. <a href="#get-report">Request the full packet</a> for one.
          </p>
        )}
        <p className="plan-note">Preliminary, not for construction. Verify with a survey and Portland Permitting &amp; Inspections.</p>
      </div>

      <Citations citations={citations} />
    </AnswerRow>
  );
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
