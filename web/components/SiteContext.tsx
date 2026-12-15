import type { PermitBenchmarks, Slope } from "@/lib/lot-report";

const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const SLOPE_TITLE: Record<Slope["risk"], string> = {
  flat: "Mostly flat",
  gentle: "Gentle slope",
  moderate: "Moderate slope",
  steep: "Steep site",
};
const months = (days: number) => (days < 60 ? `${days} days` : `${(days / 30.4).toFixed(days < 300 ? 1 : 0)} months`);

/** Slope of the buildable area. Shown as a caution box when moderate or steep, a plain line otherwise. */
export function SlopeNote({ s }: { s: Slope }) {
  const area = s.basis === "lot" ? "the lot" : "the buildable area";
  const detail = `Overall grade across ${area} is about ${s.grade_pct ?? s.median_pct}%, with about ${s.relief_ft} ft of fall` +
    (s.share_over_15_pct ? `; ${s.share_over_15_pct}% of it is locally steeper than 15%.` : ".");
  const warn = s.risk === "moderate" || s.risk === "steep";
  return (
    <div className={warn ? "caution slope-note" : "slope-note"} role="note" data-testid="slope-note" data-risk={s.risk}>
      <strong>{SLOPE_TITLE[s.risk]}.</strong> {s.note.replace(/^[^:]{1,20}:\s*/, "").replace(/^./, (c) => c.toUpperCase())} <span className="sub">{detail} From {s.source ?? "USGS lidar"}.</span>
    </div>
  );
}

/** Real ADU permit timelines and values in Portland (citywide, from the city's permit records). */
export function PermitTimeline({ b }: { b: PermitBenchmarks }) {
  const ai = b.apply_to_issue_days;
  const recent = b.apply_to_issue_days_since_2022;
  const ic = b.issue_to_complete_days;
  const maxYear = Math.max(1, ...b.issued_by_year.map((y) => y.count));
  return (
    <section className="section" aria-labelledby="timeline-title">
      <h2 id="timeline-title">How long ADU permits take in Portland</h2>
      <p className="lede-sm">From {int.format(b.permits)} real ADU permits in the city’s records, 2014–2025.</p>
      <div className="timeline">
        {ai && (
          <div className="hood-card">
            <h3>Application to permit</h3>
            <p className="hood-big">
              {months(recent?.median ?? ai.median)} <span>typical</span>
            </p>
            <p>
              Most took {months((recent ?? ai).p25)} to {months((recent ?? ai).p75)}
              {recent ? ` (permits since 2022, ${recent.n} of them).` : "."}
            </p>
          </div>
        )}
        {ic && (
          <div className="hood-card">
            <h3>Permit to finished</h3>
            <p className="hood-big">
              {months(ic.median)} <span>typical</span>
            </p>
            <p>
              Half finished between {months(ic.p25)} and {months(ic.p75)} after the permit was issued.
            </p>
          </div>
        )}
        {b.issued_by_year.length > 0 && (
          <div className="hood-card">
            <h3>ADU permits issued per year</h3>
            <ul className="bars" aria-label="ADU permits issued per year">
              {b.issued_by_year.map((y) => (
                <li key={y.year}>
                  <span className="bar" style={{ height: `${(y.count / maxYear) * 100}%` }} />
                  <span className="bar-label">{String(y.year).slice(2)}</span>
                  <span className="visually-hidden">
                    {y.year}: {y.count}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      {b.by_type.length > 0 && (
        <div className="table-scroll">
          <table className="data">
            <caption>By type of ADU</caption>
            <thead>
              <tr>
                <th scope="col">Type</th>
                <th scope="col">Permits</th>
                <th scope="col">Typical time to permit</th>
                <th scope="col">Typical permit value</th>
              </tr>
            </thead>
            <tbody>
              {b.by_type.map((t) => (
                <tr key={t.type}>
                  <th scope="row">{t.label}</th>
                  <td>{t.count}</td>
                  <td>{t.apply_to_issue_days ? months(t.apply_to_issue_days.median) : "–"}</td>
                  <td>
                    {t.valuation ? (
                      <>
                        {usd.format(t.valuation.median)}{" "}
                        <span className="sub">
                          ({usd.format(t.valuation.p25)}–{usd.format(t.valuation.p75)})
                        </span>
                      </>
                    ) : (
                      "–"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="plan-note">
        {b.note} Source: {b.source}.
      </p>
    </section>
  );
}
