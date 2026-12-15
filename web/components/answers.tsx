import type { ReactNode } from "react";
import { CONFIDENCE_TEXT, LEDGE_TEXT, feet, kmoney, money, sqft, verificationText, years } from "@/lib/format";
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

export function Citations({ citations, label = "Sources" }: { citations: Citation[]; label?: string }) {
  if (citations.length === 0) return null;
  return (
    <details className="sources">
      <summary>
        {label} ({citations.length})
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

/** Engine notes and assumptions, collapsed. */
export function Notes({ notes, label = "Notes and assumptions" }: { notes: string[]; label?: string }) {
  if (notes.length === 0) return null;
  return (
    <details className="sources notes">
      <summary>
        {label} ({notes.length})
      </summary>
      <ul>
        {notes.map((c, i) => (
          <li key={i}>{c}</li>
        ))}
      </ul>
    </details>
  );
}

export function AnswerRow({
  id,
  question,
  headline,
  label,
  caveats,
  before,
  children,
}: {
  id: string;
  question: string;
  /** One line of figures, built from the data. */
  headline: ReactNode;
  label: ConfidenceLabel;
  caveats: string[];
  /** Shown above the headline (e.g. a status badge). */
  before?: ReactNode;
  children: ReactNode;
}) {
  return (
    <article className="answer" id={id} aria-labelledby={`${id}-q`} data-testid={`answer-${id}`}>
      <div className="answer-q">
        <h3 id={`${id}-q`}>{question}</h3>
        <Confidence label={label} />
      </div>
      <div className="answer-body">
        {before}
        <p className="answer-summary">{headline}</p>
        {children}
        <Notes notes={caveats} />
      </div>
    </article>
  );
}

const allowedText = (v: boolean | null) => (v === true ? "Yes" : v === false ? "No" : "Unclear");

export function CanIAnswerRow({ a }: { a: CanIAnswer }) {
  const headline =
    a.adu_allowed === true
      ? `ADU allowed. Up to ${a.max_adus ?? "?"} ADU${a.max_adus === 1 ? "" : "s"}, ${a.max_total_units ?? "?"} homes total on the lot.`
      : a.adu_allowed === false
        ? "ADU not allowed in this zone."
        : "ADU status unclear for this lot.";
  return (
    <AnswerRow id="allowed" question="ADU allowed" headline={headline} label={a.confidence_label} caveats={a.caveats}>
      <dl className="figures">
        <div>
          <dt>ADU allowed</dt>
          <dd>{allowedText(a.adu_allowed)}</dd>
        </div>
        <div>
          <dt>ADUs</dt>
          <dd>{a.max_adus ?? "Not known"}</dd>
        </div>
        <div>
          <dt>Homes in total</dt>
          <dd>{a.max_total_units ?? "Not known"}</dd>
        </div>
        <div>
          <dt>Homes on record</dt>
          <dd>{(a as { existing_units?: number | null }).existing_units ?? "Not known"}</dd>
        </div>
      </dl>
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}

export function WhereAnswerRow({ a }: { a: WhereAnswer }) {
  const s = a.setbacks_ft;
  const headline = a.buildable_area
    ? `${sqft(a.buildable_area_sqft)} buildable. Largest ADU footprint ${sqft(a.max_adu_footprint_sqft)}.`
    : "No buildable area for a detached ADU.";
  return (
    <AnswerRow id="placement" question="Placement" headline={headline} label={a.confidence_label} caveats={a.caveats}>
      <dl className="figures">
        <div>
          <dt>Buildable area</dt>
          <dd>{a.buildable_area ? sqft(a.buildable_area_sqft) : "None"}</dd>
        </div>
        <div>
          <dt>Max footprint</dt>
          <dd>{sqft(a.max_adu_footprint_sqft)}</dd>
        </div>
        <div>
          <dt>Max floor area</dt>
          <dd>{sqft(a.max_adu_size_sqft)}</dd>
        </div>
        <div>
          <dt>Height limit</dt>
          <dd>{feet(a.max_height_ft)}</dd>
        </div>
        <div>
          <dt>Setbacks F / S / R</dt>
          <dd>
            {feet(s.front)} / {feet(s.side)} / {feet(s.rear)}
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
  const ref = (a as { reference_adu_sqft?: number | null }).reference_adu_sqft;
  const build = a.build_type === "modular" ? "modular" : a.build_type === "site_built" ? "site-built" : a.build_type;
  return (
    <AnswerRow
      id="cost"
      question="Cost"
      headline={`${kmoney(a.likely)} likely, ${kmoney(a.low)} to ${kmoney(a.high)}. ${ref ? `${Math.round(ref)} sq ft` : "Reference"} ${build} detached ADU.`}
      label={a.confidence_label}
      caveats={[...(a.access.note ? [a.access.note] : []), ...a.caveats]}
    >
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
          <dd>{depthFt == null ? "Not known" : `${depthFt.toFixed(1)} ft`}</dd>
        </div>
        <div>
          <dt>Crane or truck access</dt>
          <dd>{a.access.crane_ok === true ? "OK" : a.access.crane_ok === false ? "Tight" : "Not known"}</dd>
        </div>
        <div>
          <dt>Build type</dt>
          <dd>{a.build_type === "modular" ? "Modular" : a.build_type === "site_built" ? "Site-built" : a.build_type}</dd>
        </div>
      </dl>
      {a.line_items.length > 0 && (
        <details className="sources">
          <summary>Line items ({a.line_items.length})</summary>
          <div className="table-scroll">
            <table className="data">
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
        </details>
      )}
      <Citations citations={a.citations} />
    </AnswerRow>
  );
}

const SCENARIO_SHORT: Record<string, string> = {
  long_term: "Long-term lease",
  mid_term: "Furnished mid-term",
  voucher: "Housing voucher",
  owner_swap: "Owner moves into ADU",
};

export function EarningsAnswerRow({ a }: { a: EarningsAnswer }) {
  const lt = a.scenarios.find((s) => s.id === "long_term") ?? a.scenarios[0];
  const notes = [...a.caveats, ...[...new Set(a.scenarios.flatMap((s) => s.rules_notes))]];
  return (
    <AnswerRow
      id="income"
      question="Income"
      headline={lt ? `${money(lt.monthly_income)}/mo long-term rent. Payback ${years(lt.payback_years)}.` : "No rent estimate."}
      label={a.confidence_label}
      caveats={notes}
    >
      <div className="table-scroll">
        <table className="data scenarios-table">
          <thead>
            <tr>
              <th scope="col">Use</th>
              <th scope="col" className="num">Rent / mo</th>
              <th scope="col" className="num">Net / yr</th>
              <th scope="col" className="num">Payback</th>
            </tr>
          </thead>
          <tbody>
            {a.scenarios.map((s) => (
              <tr key={s.id} data-scenario={s.id}>
                <th scope="row" title={s.label}>
                  {SCENARIO_SHORT[s.id] ?? s.label}
                </th>
                <td className="num">{money(s.monthly_income)}</td>
                <td className="num">{money(s.annual_net_cash_flow)}</td>
                <td className="num">{years(s.payback_years)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Citations citations={dedupeCitations([...a.citations, ...a.scenarios.flatMap((s) => s.citations)])} />
    </AnswerRow>
  );
}

function dedupeCitations(list: Citation[]): Citation[] {
  const seen = new Set<string>();
  return list.filter((c) => {
    const k = `${c.rule_id}|${c.code_section}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}
