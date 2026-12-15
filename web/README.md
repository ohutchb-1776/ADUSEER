# Lot Check Portland: web app

Next.js 16 (App Router, TypeScript) + MapLibre GL JS + three.js (react-three-fiber). This is a proof of concept.

## Run

```bash
npm install
npm run dev            # http://localhost:3000 (copies the MapLibre worker first)
npm run build && npm start
```

Try "FIXTURE 1 Example St" (ready to design), "FIXTURE 2 Sample Ave" (no buildable area, likely blocked) or "FIXTURE 3 Placeholder Ln" (historic district, needs a certificate of appropriateness). Builders: open `/builders`, then `/builders/check` and paste addresses, one per line.

## v1.1: builders first

- **Primary customer: ADU builders and modular dealers.** `/builders` explains the offer (pre-check before the site visit, permit-ready packet, share the report with the homeowner) and has the "Start a free trial: 5 pre-checks" signup. `/builders/check` takes up to 25 pasted addresses and returns a table (zone, ADU allowed, best use, permit status, confidence, link to each lot) with an Export CSV button (client-side). Unmatched lines are listed with a hint.
- **Lot page** adds "Best use of this lot" (options compared side by side, recommended one framed) and "Permit readiness" (status, checklist, reviews triggered, permit path, fees, site plan PDF). The site plan button appears only if `public/data/plans/<lot_id>.pdf` exists; otherwise it says "Site plan not generated yet". "Share with homeowner" copies the lot URL.
- **Homeowner CTA** is now "Get matched with a local builder" (kind `builder_match`), with "Get the full report" as the secondary choice.
- Reports without `best_use` / `permit_readiness` still validate; those rows say "not worked out yet".

## Checks

```bash
npm run lint
npm test               # vitest: contract validation, search + bulk matching, lot summary/CSV, request validation
npm run build && npm run test:e2e   # Playwright smoke test on port 3100
npx next start -p 3100 & npm run screenshots   # writes screenshots/ (viewport-height shots + one full-page lot)
```

## Data (see /CONTRACT.md)

- `public/data/lots/<lot_id>.json` and `public/data/address-index.json` come from the engine. The three sample lots (`fixture-00N.json`, `"fixture": true`, addresses start with "FIXTURE") have their own `public/data/fixture-address-index.json`, which the app merges into search unless `HIDE_FIXTURES=1`. Regenerate the samples with `npm run fixtures` (it never touches the engine's index).
- Site plan PDFs: `public/data/plans/<lot_id>.pdf`, made by `src/lotcheck/siteplan/`.
- Files are read from disk on each request, so new engine output shows up without a rebuild. Set `LOT_DATA_DIR` to read them from another folder.
- `lib/lot-report.ts` holds the contract types and the zod schemas. A file that fails validation shows a "couldn't be read" page with the issues, so the app never crashes on bad engine output.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_MAP_STYLE_URL` | `https://tiles.openfreemap.org/styles/positron` | Basemap style. Set to `none` for a plain background. If the style doesn't load within 8 s, the map switches to a plain background and still draws the lot. |
| `LOT_DATA_DIR` | `public/data` | Where lot reports and the address index live |
| `REPORT_REQUESTS_FILE` | `data/report-requests.jsonl` | Where requests are appended (gitignored). Each record has `kind`: `report_request`, `builder_match` or `builder_signup` |
| `REPORT_REQUESTS_WEBHOOK_URL` | unset | Send every request (all kinds) as JSON to this URL instead of the file |
| `HIDE_FIXTURES` | unset | `1` hides the three FIXTURE lots from search and builder checks |

## Layout

- `app/page.tsx`: home page with address search (`components/AddressSearch.tsx`, an ARIA combobox that calls `GET /api/addresses?q=`)
- `app/lot/[lotId]/page.tsx`: lot page: map or 3D view, four answers, overlays, report request form
- `lib/plan.ts` + `lib/geometry.ts`: projects the lot to local feet and places an example ADU rectangle inside the buildable area; the map and the 3D view both use this
- `app/api/report-requests/route.ts`: validates with zod (`lib/report-requests/schema.ts`, a union on `kind`) and saves through `lib/report-requests/store.ts`. To use a database instead of the JSONL file, implement `ReportRequestStore` there.
- `components/builder-answers.tsx`: best use + permit readiness rows. `lib/lot-summary.ts`: one-row summary of a lot and the CSV export.
- `app/builders/page.tsx`, `app/builders/check/` (page + `BulkCheck.tsx` client component), `app/api/builders/check/route.ts` (`POST { addresses: string[] }`), matching in `lib/search.ts` (`matchAddress`: strips ", Portland, ME", unit numbers; returns no match rather than guessing when two lots fit).

## Known gaps

- Building heights aren't in the contract, so the 3D view assumes 24 ft for existing buildings and caps the ADU at 20 ft or the zone's height limit, whichever is lower.
- The example ADU placement is a simple fit-the-rectangle search, not a site plan.
- No rate limiting or email confirmation on requests or builder checks. The "5 free pre-checks" trial is a signup only; nothing counts or limits checks yet.
- The site plan existence check reads `LOT_DATA_DIR`, but the PDF link is served from `public/`, so with a custom `LOT_DATA_DIR` the PDFs must also be in `public/data/plans/`.
- `next build` warns that the dynamic `fs` reads in `lib/data.ts` trace the whole project; harmless locally, worth scoping before deploying to a size-limited host.
- Older v1 screenshots (`desktop-lot-001.png`, `desktop-home.png`, ...) in `screenshots/` are not regenerated by the current script.
- Basemap tiles couldn't be checked here: the sandbox blocks tiles.openfreemap.org, so only the plain-background fallback was verified.
