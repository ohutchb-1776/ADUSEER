import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "@fontsource-variable/montserrat/wght.css";
import "@fontsource-variable/source-sans-3/wght.css";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Lot Check Portland", template: "%s | Lot Check Portland" },
  description: "ADU lot check for Portland, Maine: zoning, buildable area, cost, rent, slope and permit readiness for every residential lot.",
};

export const viewport: Viewport = { themeColor: "#0F3D4C" };

function Mark() {
  // A lot outline with the ADU footprint: the tool's one idea.
  return (
    <svg className="mark-icon" viewBox="0 0 28 28" aria-hidden="true">
      <rect x="2" y="2" width="24" height="24" rx="2" fill="none" stroke="currentColor" strokeWidth="2" />
      <rect x="5.5" y="15" width="11" height="7.5" fill="currentColor" opacity="0.55" />
      <rect x="15" y="5.5" width="7.5" height="6.5" fill="#F2B227" />
    </svg>
  );
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <header className="site-header">
          <div className="wrap">
            <Link className="mark" href="/">
              <Mark />
              Lot Check Portland
            </Link>
            <nav aria-label="Main">
              <ul className="site-nav">
                <li>
                  <Link className="header-link" href="/">
                    Lot lookup
                  </Link>
                </li>
                <li>
                  <Link className="header-link" href="/builders/find">
                    Find lots
                  </Link>
                </li>
                <li>
                  <Link className="header-link" href="/builders/check">
                    Address list
                  </Link>
                </li>
                <li>
                  <Link className="header-link" href="/builders">
                    Builders
                  </Link>
                </li>
              </ul>
            </nav>
          </div>
        </header>
        <main id="main">{children}</main>
        <footer className="site-footer">
          <div className="wrap">
            <p>
              Estimates from public city, state and federal data. Not a survey or a zoning determination. Portland
              Permitting &amp; Inspections makes the final decision.
            </p>
            <p>Portland, Maine. Residential lots only.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
