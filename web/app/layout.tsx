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
    "For Portland, Maine homeowners: whether an ADU is allowed on your lot, where it could go, what it might cost and earn.",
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
            <Link className="header-link" href="/">
              Check another address
            </Link>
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
            <p>Built for homeowners in Portland, Maine. No account needed.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
