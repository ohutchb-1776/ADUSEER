// Captures lot-page screenshots into screenshots/. Needs a running server:
//   npm run build && npx next start -p 3100 &  then  npm run screenshots
import { chromium, devices } from "@playwright/test";
import { mkdirSync } from "node:fs";

const BASE = process.env.BASE_URL ?? "http://localhost:3100";
mkdirSync("screenshots", { recursive: true });
const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });

const shots = [
  { name: "desktop-lot-001", ctx: { viewport: { width: 1280, height: 900 } }, path: "/lot/fixture-001" },
  { name: "desktop-lot-001-3d", ctx: { viewport: { width: 1280, height: 900 } }, path: "/lot/fixture-001", threeD: true, viewportOnly: true },
  { name: "desktop-lot-002-no-buildable", ctx: { viewport: { width: 1280, height: 900 } }, path: "/lot/fixture-002" },
  { name: "mobile-lot-001", ctx: devices["iPhone 13"], path: "/lot/fixture-001" },
  { name: "desktop-home", ctx: { viewport: { width: 1280, height: 900 } }, path: "/", viewportOnly: true },
];

for (const s of shots) {
  const context = await browser.newContext(s.ctx);
  const page = await context.newPage();
  await page.goto(BASE + s.path, { waitUntil: "networkidle" }).catch(() => {});
  if (s.path !== "/") {
    if (s.threeD) {
      await page.getByRole("button", { name: "3D view" }).click();
      await page.locator("canvas").waitFor();
      await page.locator(".plan").scrollIntoViewIfNeeded();
    }
    // Give the basemap time to load, or the fallback (8 s) to kick in.
    await page.waitForTimeout(9500);
  }
  await page.screenshot({ path: `screenshots/${s.name}.png`, fullPage: !s.viewportOnly });
  console.log("saved", s.name);
  await context.close();
}
await browser.close();
