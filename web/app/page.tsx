import AddressSearch from "@/components/AddressSearch";

export default function Home() {
  return (
    <div className="wrap">
      <section className="home-hero" aria-labelledby="home-title">
        <div>
          <h1 id="home-title">Can your lot hold a second home?</h1>
          <p className="lede">
            Enter your Portland address. We’ll show whether an accessory dwelling unit (ADU) is allowed, where it could
            go on your lot, and what it might cost and earn.
          </p>
          <AddressSearch />
        </div>
        <figure style={{ margin: 0 }} aria-hidden="true">
          <SitePlanSketch />
        </figure>
      </section>

      <section className="home-list" aria-labelledby="what-you-get">
        <h2 id="what-you-get">What you’ll see for your lot</h2>
        <ul>
          <li>Whether your zone allows an ADU, and how many units in total</li>
          <li>The area where one could go, drawn on your lot, with a 3D view</li>
          <li>Ledge risk, truck access, and a Maine cost range</li>
          <li>Rent for long-term, mid-term, voucher, and live-in-the-ADU options</li>
        </ul>
        <p>
          Every answer shows how sure we are and which part of the code it comes from. The City of Portland Permitting
          &amp; Inspections office makes the final call.
        </p>
      </section>
    </div>
  );
}

/** The landing page's site-plan drawing: house near the street, ADU in yellow out back. */
function SitePlanSketch() {
  return (
    <svg viewBox="0 0 520 420" width="100%" style={{ display: "block", background: "#fff", border: "1px solid var(--line)", borderRadius: 4 }}>
      <rect x="0" y="372" width="520" height="48" fill="#DDE3E6" />
      <rect x="70" y="40" width="380" height="320" fill="#F6F8F8" stroke="#2B3135" strokeWidth="2" />
      <rect x="88" y="58" width="344" height="284" fill="none" stroke="#5E6E78" strokeWidth="1.5" strokeDasharray="6 5" />
      <rect x="150" y="232" width="200" height="104" fill="#C9D1D5" stroke="#2B3135" strokeWidth="1.5" />
      <text x="250" y="290" fontSize="15" fontWeight="700" fill="#2B3135" textAnchor="middle" fontFamily="Libre Franklin, sans-serif">
        Your house
      </text>
      <rect x="370" y="232" width="44" height="128" fill="#E4E8EA" />
      <rect x="250" y="92" width="150" height="96" fill="#EDB22A" stroke="#2B3135" strokeWidth="1.5" />
      <text x="325" y="146" fontSize="16" fontWeight="800" fill="#2B3135" textAnchor="middle" fontFamily="Libre Franklin, sans-serif">
        ADU
      </text>
    </svg>
  );
}
