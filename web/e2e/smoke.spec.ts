import { expect, test } from "@playwright/test";

test("search, open a lot, see the answers, request the full report", async ({ page }) => {
  await page.goto("/");
  const input = page.getByRole("combobox", { name: "Your Portland street address" });
  await input.fill("1 example");
  await page.getByRole("option", { name: "FIXTURE 1 Example St" }).click();

  await expect(page).toHaveURL(/\/lot\/fixture-001$/);
  await expect(page.getByRole("heading", { level: 1, name: "FIXTURE 1 Example St" })).toBeVisible();
  await expect(page.getByText(/Verify every answer with the City of Portland Permitting/)).toBeVisible();
  for (const q of ["Can I build an ADU?", "Where would it go?", "What would it cost?", "What could it earn?"]) {
    await expect(page.getByRole("heading", { name: q })).toBeVisible();
  }

  // v1.1 builder sections
  await expect(page.getByRole("heading", { name: "Best use of this lot" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Permit readiness", exact: true })).toBeVisible();
  await expect(page.getByTestId("permit-status")).toHaveText("Ready to design");
  await expect(page.locator(".option.recommended")).toContainText("Recommended");
  await expect(page.getByRole("button", { name: "Share with homeowner" })).toBeVisible();
  // The site plan PDF comes from another workstream: a link if the file exists, otherwise a note.
  await expect(page.getByRole("link", { name: "Download site plan PDF" }).or(page.getByTestId("site-plan-missing"))).toBeVisible();

  await expect(page.getByRole("button", { name: "Get matched with a local builder" })).toBeVisible();
  await page.getByRole("button", { name: "Get the full report" }).click();
  await page.getByLabel("Email").fill("smoke-test@example.com");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Request sent" })).toBeVisible();
});

test("unknown address shows a helpful empty state", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("combobox").fill("999 Nowhere Rd");
  await expect(page.getByText("No matching addresses.")).toBeAttached();
  await page.getByRole("button", { name: "Check lot" }).click();
  await expect(page.getByText(/No Portland address matches/)).toBeVisible();
});

test("historic and blocked fixtures show their permit status", async ({ page }) => {
  await page.goto("/lot/fixture-003");
  await expect(page.getByTestId("permit-status")).toHaveText("Needs information");
  await expect(page.getByText("Historic preservation: certificate of appropriateness")).toBeVisible();
  await page.goto("/lot/fixture-002");
  await expect(page.getByTestId("permit-status")).toHaveText("Likely blocked");
  await expect(page.getByTestId("site-plan-missing")).toBeVisible();
});

test("homeowner can ask to be matched with a builder", async ({ page }) => {
  await page.goto("/lot/fixture-001");
  await page.getByRole("button", { name: "Get matched with a local builder" }).click();
  await page.getByLabel("Email").fill("smoke-test@example.com");
  await page.getByRole("button", { name: "Send to builders" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Sent to builders" })).toBeVisible();
});

test("builder pre-check: paste addresses, get rows, export CSV", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "For builders" }).click();
  await expect(page).toHaveURL(/\/builders$/);
  await page.getByRole("link", { name: "Pre-check addresses" }).click();

  await page.getByLabel("Addresses, one per line").fill("FIXTURE 1 Example St\nFIXTURE 3 Placeholder Lane, Portland, ME\n999 Nowhere Rd");
  await page.getByRole("button", { name: "Check addresses" }).click();
  await expect(page.getByTestId("precheck-row")).toHaveCount(2);
  await expect(page.getByRole("heading", { name: "2 of 3 addresses matched" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "999 Nowhere Rd" })).toBeVisible();
  await expect(page.getByText(/Verify every answer with the City of Portland Permitting/)).toBeVisible();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  expect((await download).suggestedFilename()).toMatch(/^lot-precheck-.*\.csv$/);
});

test("builder signup saves a trial request", async ({ page }) => {
  await page.goto("/builders");
  await page.getByLabel("Your name").fill("Smoke Test");
  await page.getByLabel("Company").fill("Example Modular");
  await page.getByLabel("Work email").fill("smoke-test@example.com");
  await page.getByRole("button", { name: "Start my free trial" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Trial started" })).toBeVisible();
});
