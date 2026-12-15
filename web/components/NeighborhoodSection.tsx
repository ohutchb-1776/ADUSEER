import type { Neighborhood } from "@/lib/lot-report";
import { sqft } from "@/lib/format";

const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

function distance(ft: number): string {
  return ft < 1000 ? `${int.format(ft)} ft away` : `${(ft / 5280).toFixed(1)} mi away`;
}

function compare(pct: number | null): string | null {
  if (pct == null) return null;
  if (pct >= 90) return "one of the largest on the street";
  if (pct >= 60) return "larger than most on the street";
  if (pct > 40) return "about average for the street";
  if (pct > 10) return "smaller than most on the street";
  return "one of the smallest on the street";
}

/** Street comparison and nearby ADU permits (context only; it never changes the answers). */
export function NeighborhoodSection({ n }: { n: Neighborhood }) {
  const s = n.street;
  const near = n.nearby_adus;
  const area = s ? compare(s.buildable_area_percentile) : null;
  return (
    <section className="section" aria-labelledby="hood-title">
      <h2 id="hood-title">How this lot compares</h2>
      <div className="hood">
        {s && s.residential_lots > 1 && (
          <div className="hood-card">
            <h3>On {s.name}</h3>
            <p className="hood-big">
              {int.format(s.lots_where_detached_adu_fits)} <span>of {int.format(s.residential_lots)} lots</span>
            </p>
            <p>likely fit a detached ADU, by the same check as this report.</p>
            {area && (
              <p>
                This lot’s buildable area is <strong>{area}</strong> (street median {sqft(s.median_buildable_area_sqft)}).
              </p>
            )}
          </div>
        )}
        <div className="hood-card">
          <h3>ADUs permitted nearby</h3>
          <p className="hood-big">
            {int.format(near.count)} <span>within {near.radius_ft === 2640 ? "half a mile" : `${int.format(near.radius_ft)} ft`}</span>
          </p>
          {near.nearest.length > 0 ? (
            <ul className="hood-list">
              {near.nearest.map((p, i) => (
                <li key={i}>
                  <strong>{p.address}</strong>
                  <span>
                    {[
                      p.year ? `${p.year_kind === "approved" ? "approved" : "completed"} ${p.year}` : null,
                      p.sqft ? sqft(p.sqft) : null,
                      p.permit_days != null ? `permit in ${p.permit_days} days` : null,
                      distance(p.distance_ft),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p>None on record nearby. You could be one of the first.</p>
          )}
          <p className="plan-note">
            {near.note} Source: {near.source}.
          </p>
        </div>
      </div>
    </section>
  );
}
