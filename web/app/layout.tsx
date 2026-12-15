import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "@fontsource/libre-franklin/400.css";
import "@fontsource/libre-franklin/600.css";
import "@fontsource/libre-franklin/700.css";
import "@fontsource/libre-franklin/800.css";
import "@fontsource-variable/source-serif-4/opsz.css";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Lot Check Portland", template: "%s | Lot Check Portland" },
  description:
    "ADU pre-checks for Portland, Maine lots: whether an ADU is allowed, the best use of the lot, cost, rent and permit readiness.",
};

export const viewport: Viewport = { themeColor: "#EEF1F2" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">
          Skip to main content
        </a>
        <header className="site-header">
          <div className="wrap">
            <Link className="mark" href="/">
              Lot Check Portland
            </Link>
            <nav aria-label="Main">
              <ul className="site-nav">
                <li>
                  <Link className="header-link" href="/">
                    Homeowners
                  </Link>
                </li>
                <li>
                  <Link className="header-link" href="/builders">
                    For builders
                  </Link>
                </li>
                <li>
                  <Link className="header-link" href="/builders/find">
                    Find lots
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
              <strong>
                Lot Check reports are estimates. Verify with the City of Portland Permitting &amp; Inspections office
                before you plan, buy or build.
              </strong>{" "}
              The city makes the final decision on every permit.
            </p>
            <p>For ADU builders, modular dealers and homeowners in Portland, Maine.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
