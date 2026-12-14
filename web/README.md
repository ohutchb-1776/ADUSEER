# Lot Check Portland: web app

Next.js 16 (App Router, TypeScript) + MapLibre GL JS + three.js (react-three-fiber). This is a proof of concept.

## Run

```bash
npm install
npm run dev            # http://localhost:3000 (copies the MapLibre worker first)
npm run build && npm start
```

Try "FIXTURE 1 Example St", "FIXTURE 2 Sample Ave" (no buildable area) or "FIXTURE 3 Placeholder Ln" (low confidence).

## Checks

```bash
npm run lint
npm test               # vitest: contract validation, search, report-request validation
npm run build && npm run test:e2e   # Playwright smoke test on port 3100
npx next start -p 3100 & npm run screenshots   # writes screenshots/
```

## Data (see /CONTRACT.md)

- `public/data/lots/<lot_id>.json` and `public/data/address-index.json` are **fixtures** (`"fixture": true`, addresses start with "FIXTURE"). Regenerate them with `npm run fixtures`. The engine will overwrite them with real files.
- Files are read from disk on each request, so new engine output shows up without a rebuild. Set `LOT_DATA_DIR` to read them from another folder.
- `lib/lot-report.ts` holds the contract types and the zod schemas. A file that fails validation shows a "couldn't be read" page with the issues, so the app never crashes on bad engine output.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_MAP_STYLE_URL` | `https://tiles.openfreemap.org/styles/positron` | Basemap style. Set to `none` for a plain background. If the style doesn't load within 8 s, the map switches to a plain background and still draws the lot. |
| `LOT_DATA_DIR` | `public/data` | Where lot reports and the address index live |
| `REPORT_REQUESTS_FILE` | `data/report-requests.jsonl` | Where "Get the full report" requests are appended (gitignored) |

## Layout

- `app/page.tsx`: home page with address search (`components/AddressSearch.tsx`, an ARIA combobox that calls `GET /api/addresses?q=`)
- `app/lot/[lotId]/page.tsx`: lot page: map or 3D view, four answers, overlays, report request form
- `lib/plan.ts` + `lib/geometry.ts`: projects the lot to local feet and places an example ADU rectangle inside the buildable area; the map and the 3D view both use this
- `app/api/report-requests/route.ts`: validates with zod and saves through `lib/report-requests/store.ts`. To use a database instead of the JSONL file, implement `ReportRequestStore` there.

## Known gaps

- Building heights aren't in the contract, so the 3D view assumes 24 ft for existing buildings and caps the ADU at 20 ft or the zone's height limit, whichever is lower.
- The example ADU placement is a simple fit-the-rectangle search, not a site plan.
- No rate limiting or email confirmation on report requests.
- Basemap tiles couldn't be checked here: the sandbox blocks tiles.openfreemap.org, so only the plain-background fallback was verified.
