// Captures screenshots into screenshots/. Needs a running server:
//   npm run build && npx next start -p 3100 &  then  npm run screenshots
// Viewport-height shots (what a person sees at once), plus one full-page desktop lot page.
import { chromium, devices } from "@playwright/test";
import { mkdirSync } from "node:fs";

const BASE = process.env.BASE_URL ?? "http://localhost:3100";
mkdirSync("screenshots", { recursive: true });
const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });

const desktop = { viewport: { width: 1280, height: 900 } };
const mobile = devices["iPhone 13"];
const PASTE = "FIXTURE 1 Example St\nFIXTURE 3 Placeholder Ln\nFIXTURE 2 Sample Ave\n999 Nowhere Rd";

const shots = [
  { name: "desktop-lot-001-full", ctx: desktop, path: "/lot/fixture-001", fullPage: true, waitMap: true },
  { name: "desktop-lot-001-top", ctx: desktop, path: "/lot/fixture-001", waitMap: true },
  { name: "desktop-lot-001-best-use", ctx: desktop, path: "/lot/fixture-001", scrollTo: "#best-use-q" },
  { name: "desktop-lot-001-permit", ctx: desktop, path: "/lot/fixture-001", scrollTo: "#permit-q" },
  { name: "desktop-lot-003-permit-historic", ctx: desktop, path: "/lot/fixture-003", scrollTo: "#permit-q" },
  { name: "desktop-lot-002-best-use-blocked", ctx: desktop, path: "/lot/fixture-002", scrollTo: "#best-use-q" },
  { name: "desktop-builders", ctx: desktop, path: "/builders" },
  { name: "desktop-builders-check", ctx: desktop, path: "/builders/check", paste: true },
  { name: "mobile-lot-001-best-use", ctx: mobile, path: "/lot/fixture-001", scrollTo: "#best-use-q" },
  { name: "mobile-lot-001-permit", ctx: mobile, path: "/lot/fixture-001", scrollTo: "#permit-q" },
  { name: "mobile-builders", ctx: mobile, path: "/builders" },
  { name: "mobile-builders-check", ctx: mobile, path: "/builders/check", paste: true },
];

for (const s of shots) {
  const context = await browser.newContext(s.ctx);
  const page = await context.newPage();
  await page.goto(BASE + s.path, { waitUntil: "networkidle" }).catch(() => {});
  // Give the basemap time to load, or the fallback (8 s) to kick in.
  if (s.waitMap) await page.waitForTimeout(9500);
  if (s.paste) {
    // Refill until React has hydrated and counted the lines.
    for (let i = 0; i < 10 && !(await page.getByText("4 of 25").isVisible()); i++) {
      await page.getByLabel("Addresses, one per line").fill(PASTE);
      await page.waitForTimeout(300);
    }
    await page.getByRole("button", { name: "Check addresses" }).click();
    await page.getByTestId("precheck-row").first().waitFor();
    await page.locator(".results-head").scrollIntoViewIfNeeded();
    await page.evaluate(() => window.scrollBy(0, -80));
  }
  if (s.scrollTo) {
    await page.locator(s.scrollTo).evaluate((el) => el.scrollIntoView({ block: "start" }));
    await page.evaluate(() => window.scrollBy(0, -24));
  }
  await page.screenshot({ path: `screenshots/${s.name}.png`, fullPage: Boolean(s.fullPage) });
  console.log("saved", s.name);
  await context.close();
}
await browser.close();
