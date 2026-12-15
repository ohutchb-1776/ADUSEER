import { expect, test } from "@playwright/test";

test("search, open a lot, see the answers, request the full report", async ({ page }) => {
  await page.goto("/");
  const input = page.getByRole("combobox", { name: "Your Portland street address" });
  await input.fill("46 birchvale");
  await page.getByRole("option", { name: /46 Birchvale Dr/ }).click();

  await expect(page).toHaveURL(/\/lot\/272-O006001$/);
  await expect(page.getByRole("heading", { level: 1, name: /46 Birchvale Dr/ })).toBeVisible();
  await expect(page.getByText(/Verify every answer with the City of Portland Permitting/)).toBeVisible();
  for (const q of ["Can I build an ADU?", "Where would it go?", "What would it cost?", "What could it earn?"]) {
    await expect(page.getByRole("heading", { name: q })).toBeVisible();
  }

  // v1.1 builder sections
  await expect(page.getByRole("heading", { name: "Best use of this lot" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Permit readiness", exact: true })).toBeVisible();
  await expect(page.getByTestId("permit-status")).toHaveText("Ready to design");
  await expect(page.locator(".option.recommended")).toContainText("Recommended");
  await expect(page.locator('.option[data-option="adu_detached"]')).toHaveClass(/recommended/);
  await expect(page.locator('.option[data-option="adu_attached_or_internal"]')).toContainText("Worth checking on the site visit");
  await expect(page.locator('.option[data-option="adu_attached_or_internal"]')).toContainText("Interior layout unknown");
  await expect(page.getByRole("button", { name: "Share with homeowner" })).toBeVisible();
  // Real lot: the site plan PDF exists and downloads.
  const plan = page.getByRole("link", { name: "Download site plan PDF" });
  await expect(plan).toBeVisible();
  const res = await page.request.get((await plan.getAttribute("href")) as string);
  expect(res.status()).toBe(200);
  expect(res.headers()["content-type"]).toContain("pdf");

  await expect(page.getByRole("button", { name: "Get matched with a local builder" })).toBeVisible();
  await page.getByRole("button", { name: "Get the full report" }).click();
  await page.getByLabel("Email", { exact: true }).fill("smoke-test@example.com");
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

test("historic real lot shows needs-info status and the CoA review", async ({ page }) => {
  await page.goto("/lot/069-C012001"); // 29 Bowdoin St, West End historic district
  await expect(page.getByTestId("permit-status")).toHaveText("Needs information");
  await expect(page.getByText("Historic preservation: certificate of appropriateness").first()).toBeVisible();
});

test("fixture lots are hidden in production by default", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("combobox").fill("FIXTURE 1");
  await expect(page.getByText("No matching addresses.")).toBeAttached();
  await page.goto("/lot/fixture-001");
  await expect(page.getByRole("heading", { level: 1, name: "We don’t have a report for that lot" })).toBeVisible();
});

const TEST_LOTS = ["272-O006001", "181-F004001", "425-G009001", "069-C012001", "433-D001001", "017-G040001",
  "256-B005001", "342-A031001", "263-D001001", "087-Z024001"];

test("every residential lot is indexed; test lots are searchable, with no address text on the network", async ({ page, request }) => {
  const all = (await (await request.get("/data/address-index.json")).json()) as { address: string; lot_id: string }[];
  expect(all.length).toBeGreaterThan(15000);
  const served = (await (await request.get("/api/address-index")).json()) as { entries: { lot_id: string }[] };
  expect(served.entries.length).toBe(all.length); // no fixtures in prod
  const index = all.filter((e) => TEST_LOTS.includes(e.lot_id));
  expect(index.length).toBe(10);
  const urls: string[] = [];
  page.on("request", (r) => urls.push(decodeURIComponent(r.url()) + " " + (r.postData() ?? "")));
  await page.goto("/");
  const input = page.getByRole("combobox", { name: "Your Portland street address" });
  for (const e of index) {
    await input.fill(e.address);
    await expect(page.getByRole("option", { name: e.address }).first()).toBeVisible();
    const pdf = await request.get(`/data/plans/${e.lot_id}.pdf`);
    expect(pdf.status()).toBe(200);
  }
  // AC-26 / NFR-4: no request carries the typed address text
  for (const e of index) expect(urls.filter((u) => u.toLowerCase().includes(e.address.toLowerCase()))).toEqual([]);
  await page.goto(`/lot/${index[0].lot_id}`);
  await expect(page.getByRole("heading", { name: "Best use of this lot" })).toBeVisible();
});

test("a lot outside the test set opens with neighborhood context", async ({ page, request }) => {
  const all = (await (await request.get("/data/address-index.json")).json()) as { address: string; lot_id: string }[];
  const other = all.filter((e) => !TEST_LOTS.includes(e.lot_id))[Math.floor(all.length / 3)];
  const api = await request.get(`/api/lot/${other.lot_id}`);
  expect(api.status()).toBe(200);
  expect(((await api.json()) as { lot_id: string }).lot_id).toBe(other.lot_id);
  expect((await request.get("/api/lot/999-Z999999")).status()).toBe(404);
  await page.goto(`/lot/${other.lot_id}`);
  await expect(page.getByRole("heading", { level: 1, name: other.address })).toBeVisible();
  await expect(page.getByRole("heading", { name: "How this lot compares" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "ADUs permitted nearby" })).toBeVisible();
  await expect(page.getByTestId("slope-note")).toBeVisible();
  await expect(page.getByRole("heading", { name: "How long ADU permits take in Portland" })).toBeVisible();
  // Lots without a pre-rendered PDF get one drawn in the browser.
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download site plan PDF" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe(`site-plan-${other.lot_id}.pdf`);
  const fs = await import("node:fs/promises");
  const bytes = await fs.readFile((await file.path())!);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
});

test("homeowner can ask to be matched with a builder", async ({ page }) => {
  await page.goto("/lot/272-O006001");
  await page.getByRole("button", { name: "Get matched with a local builder" }).click();
  const consent = page.getByRole("checkbox", { name: /send my email/ });
  await expect(consent).not.toBeChecked(); // FR-X5 / AC-48
  await consent.check();
  await page.getByLabel("Email", { exact: true }).fill("smoke-test@example.com");
  await page.getByRole("button", { name: "Send to builders" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Sent to builders" })).toBeVisible();
});

test("builder pre-check: paste addresses, get rows, export CSV", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "For builders" }).click();
  await expect(page).toHaveURL(/\/builders$/);
  await page.getByRole("link", { name: "Pre-check addresses" }).click();

  const urls: string[] = [];
  page.on("request", (r) => urls.push(decodeURIComponent(r.url()) + " " + (r.postData() ?? "")));
  await page.getByLabel("Addresses, one per line").fill("46 Birchvale Dr\n29 Bowdoin Street, Portland, ME\n999 Nowhere Rd");
  await page.getByRole("button", { name: "Check addresses" }).click();
  await expect(page.getByTestId("precheck-row")).toHaveCount(2);
  await expect(page.getByRole("heading", { name: "2 of 3 addresses matched" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "999 Nowhere Rd" })).toBeVisible();
  await expect(page.getByText(/Verify every answer with the City of Portland Permitting/)).toBeVisible();

  // AC-46 / NFR-4: the pasted addresses never appear in any request
  expect(urls.filter((u) => /birchvale|bowdoin|nowhere/i.test(u))).toEqual([]);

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

test("lot finder filters the whole city in the browser and links to lots", async ({ page }) => {
  const urls: string[] = [];
  page.on("request", (r) => urls.push(decodeURIComponent(r.url())));
  await page.goto("/builders/find?zones=RN-3&minBuildable=1500&status=ready_to_design");
  const count = page.getByRole("heading", { name: /of [\d,]+ lots match/ });
  await expect(count).toBeVisible();
  const before = Number((await count.textContent())!.split(" of ")[0].replace(/,/g, ""));
  expect(before).toBeGreaterThan(100);
  await expect(page.getByTestId("finder-row")).toHaveCount(50);
  await page.getByLabel("Street").fill("stevens");
  await expect(page).toHaveURL(/street=stevens/);
  const after = Number((await count.textContent())!.split(" of ")[0].replace(/,/g, ""));
  expect(after).toBeLessThan(before);
  // NFR-4: filtering happens locally; the street text is never requested from the server.
  expect(urls.filter((u) => /stevens/i.test(u) && !u.includes("/builders/find"))).toEqual([]);
  const first = page.getByTestId("finder-row").first().getByRole("link");
  const name = await first.textContent();
  await first.click();
  await expect(page.getByRole("heading", { level: 1, name: name! })).toBeVisible();
});
