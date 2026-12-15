import Link from "next/link";
import AddressSearch from "@/components/AddressSearch";

const TOOLS = [
  {
    href: "/builders/find",
    tone: "pine",
    title: "Find lots",
    text: "Filter every residential lot by zone, size, slope and permit status. Map and CSV.",
  },
  {
    href: "/builders/check",
    tone: "harbor",
    title: "Address list",
    text: "Paste up to 25 addresses. One row each: allowed, buildable area, cost, status.",
  },
  {
    href: "/builders",
    tone: "signal",
    title: "Builders",
    text: "Site plan PDFs, permit readiness and lead requests for Portland ADU builders.",
  },
] as const;

export default function Home() {
  return (
    <>
      <section className="home-hero" aria-labelledby="home-title">
        <div className="wrap home-hero-inner">
          <div>
            <h1 id="home-title">ADU lot check, Portland, Maine</h1>
            <p className="lede">Zoning, buildable area, 3D fit, cost, rent and permit path for any residential lot.</p>
            <AddressSearch />
          </div>
          <figure aria-hidden="true">
            <SitePlanSketch />
          </figure>
        </div>
      </section>

      <div className="wrap">
        <dl className="coverage">
          <div>
            <dt>Residential lots</dt>
            <dd>15,760</dd>
          </div>
          <div>
            <dt>ADU allowed</dt>
            <dd>13,998</dd>
          </div>
          <div>
            <dt>Detached ADU fits</dt>
            <dd>12,603</dd>
          </div>
          <div>
            <dt>Median time to permit</dt>
            <dd>87 days</dd>
          </div>
        </dl>

        <ul className="tool-tiles" aria-label="Tools">
          {TOOLS.map((t) => (
            <li key={t.href} className={`tile ${t.tone}`}>
              <Link href={t.href}>
                <strong>{t.title}</strong>
                <span>{t.text}</span>
              </Link>
            </li>
          ))}
        </ul>

        <section className="home-list" aria-labelledby="per-lot">
          <h2 id="per-lot">Per lot</h2>
          <dl className="per-lot">
            <div>
              <dt>Allowed</dt>
              <dd>ADU count and total homes by zone</dd>
            </div>
            <div>
              <dt>Placement</dt>
              <dd>Buildable area after setbacks, plan and 3D view</dd>
            </div>
            <div>
              <dt>Site</dt>
              <dd>Slope from lidar, ledge depth, truck access</dd>
            </div>
            <div>
              <dt>Cost</dt>
              <dd>Low, likely and high, with line items</dd>
            </div>
            <div>
              <dt>Income</dt>
              <dd>Long-term, mid-term, voucher and owner-occupied rent</dd>
            </div>
            <div>
              <dt>Permit</dt>
              <dd>Checklist, reviews triggered, fees, site plan PDF</dd>
            </div>
          </dl>
          <p className="sources-line">
            Sources: Portland Land Use Code ch. 14, Maine LD 2003, city parcel and permit data, USGS 3DEP lidar, NRCS
            SSURGO, FEMA flood maps, HUD fair market rents.
          </p>
        </section>
      </div>
    </>
  );
}

/** Site-plan sketch: house near the street, ADU in amber out back. */
function SitePlanSketch() {
  return (
    <svg viewBox="0 0 520 420" width="100%" className="hero-sketch">
      <rect x="0" y="372" width="520" height="48" fill="#cfd9db" />
      <rect x="70" y="40" width="380" height="320" fill="#e7efe9" stroke="#13262d" strokeWidth="2" />
      <rect x="88" y="58" width="344" height="284" fill="none" stroke="#a8670a" strokeWidth="1.5" strokeDasharray="6 5" />
      <rect x="150" y="232" width="200" height="104" fill="#c8d2d5" stroke="#13262d" strokeWidth="1.5" />
      <text x="250" y="290" fontSize="15" fontWeight="600" fill="#13262d" textAnchor="middle" fontFamily="var(--sans)">
        House
      </text>
      <rect x="370" y="232" width="44" height="128" fill="#d9e1e3" />
      <rect x="250" y="92" width="150" height="96" fill="#f2b227" stroke="#13262d" strokeWidth="1.5" />
      <text x="325" y="146" fontSize="16" fontWeight="700" fill="#13262d" textAnchor="middle" fontFamily="var(--sans)">
        ADU
      </text>
    </svg>
  );
}
