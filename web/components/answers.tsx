import type { ReactNode } from "react";
import { CONFIDENCE_TEXT, LEDGE_TEXT, feet, money, sqft, verificationText, years } from "@/lib/format";
import type {
  CanIAnswer,
  Citation,
  ConfidenceLabel,
  CostAnswer,
  EarningsAnswer,
  WhereAnswer,
} from "@/lib/lot-report";

export function Confidence({ label }: { label: ConfidenceLabel }) {
  const { title, meaning } = CONFIDENCE_TEXT[label];
  const filled = { high: 3, medium: 2, low: 1 }[label];
  return (
    <div className="confidence" data-confidence={label}>
      <div className="confidence-meter" aria-hidden="true">
        {[1, 2, 3].map((n) => (
          <span key={n} className={n <= filled ? "on" : undefined} />
        ))}
      </div>
      <strong>{title}</strong>
      <p>{meaning}</p>
    </div>
  );
}

const WEAK = new Set(["secondary", "conflicting", "unverified"]);

export function Citations({ citations, label = "code sections" }: { citations: Citation[]; label?: string }) {
  if (citations.length === 0) return null;
  return (
    <details className="sources">
      <summary>
        Show {citations.length} {citations.length === 1 ? label.replace(/s$/, "") : label}
      </summary>
      <ul>
        {citations.map((c, i) => (
          <li key={`${c.rule_id}-${i}`}>
            {c.source_url ? (
              <a href={c.source_url} target="_blank" rel="noopener noreferrer">
                {c.code_section || c.rule_id}
                <span className="visually-hidden"> (opens in a new tab)</span>
              </a>
            ) : (
              <span>{c.code_section || c.rule_id}</span>
            )}
            <span className={`verification${WEAK.has(c.verification) ? " weak" : ""}`}>
              {verificationText(c.verification)}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

export function Caveats({ caveats, label }: { caveats: string[]; label: ConfidenceLabel }) {
  if (label !== "low" && caveats.length === 0) return null;
  return (
    <div className={`caution ${label}`}>
      <strong>{label === "low" ? "Check this with the city before relying on it" : "Keep in mind"}</strong>
      {caveats.length > 0 ? (
        <ul>
          {caveats.map((c, i) => (
            <li key={i}>{c}</li>
          ))}
        </ul>
      ) : (
        <p style={{ margin: 0 }}>Our sources for this answer are thin or disagree.</p>
      )}
    </div>
  );
}

export function AnswerRow({
  id,
  question,
  summary,
  label,
  caveats,
  before,
  children,
}: {
  id: string;
  question: string;
  summary: string;
  label: ConfidenceLabel;
  caveats: string[];
  /** Shown above the summary (e.g. a status badge). */
  before?: ReactNode;
  children: ReactNode;
}) {
  return (
    <article className="answer" aria-labelledby={`${id}-q`} data-testid={`answer-${id}`}>
      <div className="answer-q">
        <h3 id={`${id}-q`}>{question}</h3>
        <Confidence label={label} />
      </div>
      <div>
        {before}
        <p className="answer-summary">{summary}</p>
        <Caveats caveats={caveats} label={label} />
        {children}
      </div>
    </article>
  );
}

const allowedText = (v: boolean | null) => (v === true ? "Yes" : v === false ? "No" : "Unclear");

export function CanIAnswerRow({ a }: { a: CanIAnswer }) {
  return (
    <AnswerRow id="can-i" question="Can I build an ADU?" summary={a.summary} label={a.confidence_label} caveats={a.caveats}>
      <dl className="figures">
        <div>
          <dt>ADU allowed</dt>
          <dd>{allowedText(a.adu_allowed)}</dd>
        </div>
        <div>
          <dt>ADUs on this lot</dt>
          <dd>{a.max_adus ?? "Not known"}</dd>
        </div>
        <div>
          <dt>Homes on the lot in total</dt>
          <dd>{a.max_total_units ?? "Not known"}</dd>
        </div>
      </dl>
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}

export function WhereAnswerRow({ a }: { a: WhereAnswer }) {
  const s = a.setbacks_ft;
  return (
    <AnswerRow id="where" question="Where would it go?" summary={a.summary} label={a.confidence_label} caveats={a.caveats}>
      <dl className="figures">
        <div>
          <dt>Buildable area</dt>
          <dd>{a.buildable_area ? sqft(a.buildable_area_sqft) : "None found"}</dd>
        </div>
        <div>
          <dt>Largest ADU footprint</dt>
          <dd>{sqft(a.max_adu_footprint_sqft)}</dd>
        </div>
        <div>
          <dt>Largest ADU floor area</dt>
          <dd>{sqft(a.max_adu_size_sqft)}</dd>
        </div>
        <div>
          <dt>Height limit</dt>
          <dd>{feet(a.max_height_ft)}</dd>
        </div>
        <div>
          <dt>Setbacks (front, side, rear)</dt>
          <dd>
            {feet(s.front)}, {feet(s.side)}, {feet(s.rear)}
          </dd>
        </div>
        <div>
          <dt>Lot coverage limit</dt>
          <dd>{a.max_lot_coverage_pct == null ? "Not known" : `${a.max_lot_coverage_pct}%`}</dd>
        </div>
      </dl>
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}

export function CostAnswerRow({ a }: { a: CostAnswer }) {
  const hasRange = a.low != null && a.likely != null && a.high != null && a.high > a.low;
  const pos = hasRange ? ((a.likely! - a.low!) / (a.high! - a.low!)) * 100 : 50;
  const depthFt = a.ledge.depth_to_bedrock_in == null ? null : a.ledge.depth_to_bedrock_in / 12;
  return (
    <AnswerRow id="cost" question="What would it cost?" summary={a.summary} label={a.confidence_label} caveats={a.caveats}>
      <dl className="cost-range">
        <div className="numbers">
          <div>
            <dt>Low</dt>
            <dd>{money(a.low)}</dd>
          </div>
          <div className="likely">
            <dt>Likely</dt>
            <dd>{money(a.likely)}</dd>
          </div>
          <div>
            <dt>High</dt>
            <dd>{money(a.high)}</dd>
          </div>
        </div>
        {hasRange && (
          <div className="range-bar" aria-hidden="true">
            <span style={{ left: `${pos}%` }} />
          </div>
        )}
      </dl>
      <dl className="figures">
        <div>
          <dt>Ledge risk</dt>
          <dd>{LEDGE_TEXT[a.ledge.risk]}</dd>
        </div>
        <div>
          <dt>Depth to bedrock</dt>
          <dd>{depthFt == null ? "Not known" : `About ${depthFt.toFixed(1)} ft`}</dd>
        </div>
        <div>
          <dt>Crane or truck access</dt>
          <dd>{a.access.crane_ok === true ? "Looks OK" : a.access.crane_ok === false ? "Tight" : "Not known"}</dd>
        </div>
        <div>
          <dt>Build type assumed</dt>
          <dd>{a.build_type === "modular" ? "Modular" : a.build_type === "site_built" ? "Built on site" : a.build_type}</dd>
        </div>
      </dl>
      {a.access.note && <p>{a.access.note}</p>}
      {a.ledge.source && (
        <p className="plan-note" style={{ marginTop: "-0.5rem", marginBottom: "1.25rem" }}>
          Ledge estimate from {a.ledge.source} soil survey data.
        </p>
      )}
      {a.line_items.length > 0 && (
        <div className="table-scroll">
          <table className="data">
            <caption>What goes into the cost</caption>
            <thead>
              <tr>
                <th scope="col">Item</th>
                <th scope="col" className="num">Low</th>
                <th scope="col" className="num">Likely</th>
                <th scope="col" className="num">High</th>
              </tr>
            </thead>
            <tbody>
              {a.line_items.map((li) => (
                <tr key={li.name}>
                  <th scope="row" style={{ fontWeight: 400 }}>{li.name}</th>
                  <td className="num">{money(li.low)}</td>
                  <td className="num">{money(li.likely)}</td>
                  <td className="num">{money(li.high)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}

export function EarningsAnswerRow({ a }: { a: EarningsAnswer }) {
  return (
    <AnswerRow id="earnings" question="What could it earn?" summary={a.summary} label={a.confidence_label} caveats={a.caveats}>
      <ul className="scenarios">
        {a.scenarios.map((s) => (
          <li key={s.id} data-scenario={s.id}>
            <h4>{s.label}</h4>
            <dl>
              <div>
                <dt>{s.id === "owner_swap" ? "Rent from the main house" : "Monthly rent"}</dt>
                <dd>{money(s.monthly_income)}</dd>
              </div>
              <div>
                <dt>Yearly cash flow after costs</dt>
                <dd>{money(s.annual_net_cash_flow)}</dd>
              </div>
              <div>
                <dt>Time to pay back the build</dt>
                <dd>{years(s.payback_years)}</dd>
              </div>
            </dl>
            {s.rules_notes.length > 0 && (
              <ul>
                {s.rules_notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            )}
            <Citations citations={s.citations} label="rule sources" />
          </li>
        ))}
      </ul>
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}
