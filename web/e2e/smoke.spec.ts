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
