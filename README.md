# Lot Check Portland (ADUSEER)

A proof-of-concept tool that tells **ADU builders** (first) and **homeowners** (second) what a lot in **Portland,
Maine** can hold before anyone drives out. For each lot it reports:

- whether an ADU or extra units are allowed;
- the buildable area, drawn on the lot;
- the best use of the whole lot (6 options compared);
- permit readiness: status, checklist, reviews triggered, fees and a preliminary site plan PDF;
- ledge risk and crane/truck access;
- a Maine cost range;
- rent scenarios with Portland's STR and rent-control rules.

Every answer carries **code citations** and an **honest confidence** label. Reports are estimates. The City of
Portland Permitting & Inspections office decides.

**Status: POC skeleton (2026-12-15).** It runs end to end on 10 real test lots, and all tests pass. Rule values are
mostly read from primary code text; several key ones still need the city (see [docs/audit.md](docs/audit.md)).

## Key results (runs on 2026-12-15)

| Check | Result |
|---|---|
| Engine vs. 38 issued ADU permits (2022–2025) | **37/38 = 97%** say "ADU allowed" (95% CI 87–100%); 0 "no"; 1 "can't tell" (shoreland conflict) |
| New detached ADU footprints ≥95% inside the drawn buildable area | 6/10 (median 100%); 9/10 ≥80% |
| Acceptance criteria AC-01…AC-49 | 42 pass · 5 partial · 1 fail · 1 deferred ([docs/audit.md](docs/audit.md)) |
| Python tests (`uv run pytest`) | 343 tests: 301 pass without PostGIS, 42 need it |
| Web tests | vitest 29 passed · Playwright 8 passed · `next build` and lint clean |
| Rules | 94 rules; 83 `primary_text`; 10 conflicts tracked; 18 open questions for the city |
| Detached ADU likely cost (10 lots) | ~$200k–$286k (inside the ~$150k–$400k Maine range; assumptions are still estimates) |

Validation measures only the "yes" side: the permit layer has approvals but no denials. Details:
[docs/validation.md](docs/validation.md), [validation/accuracy.md](validation/accuracy.md).

## Architecture

```
 data/raw/<source>/*.geojson  (city AGOL, PWD, FEMA via city, SSURGO, permits)      rules/portland-maine-adu-rules.yaml
            │                                                                        config/cost_assumptions.yaml
            ▼                                                                                  │
 src/lotcheck/pipeline  ──►  PostGIS (docker, EPSG:26856 ft)  ──►  lc.lot_facts ...            │
                                                                       │                       │
                                                                       ▼                       ▼
                               src/lotcheck/engine  (can_i · where · cost/earnings via costmodel · best_use · permit_readiness)
                                                                       │
                               src/lotcheck/export  ──► every residential lot (~15,760) as full JSON (scratch dir)
                               src/lotcheck/export/pack ──► web/lot-data/ (shared dictionary + gzipped shards, ~20 MB)
                                                            + neighborhood context + address-index.json + finder.json (lot finder)
                               src/lotcheck/siteplan ──► web/public/data/plans/<lot_id>.pdf
                                                                       │
                                                                       ▼
                               web/ (Next.js 16 + MapLibre + three.js): reads the JSON at request time; address
                               matching runs in the browser; builder batch pre-check; homeowner "get matched" form
                                                                       │
                               validation/run_validation.py ◄──────────┘  engine vs. city ADU permit records
```

## Repo map

| Path | What |
|---|---|
| [CONTRACT.md](CONTRACT.md) | Shared formats: rules YAML schema, lot report JSON, CRS, v1.1 keys |
| [docs/spec.md](docs/spec.md) | Product spec v1.1 and acceptance criteria AC-01…AC-49 |
| [docs/audit.md](docs/audit.md) | AC-by-AC audit, founder-goal alignment, top 10 next steps |
| `rules/` | Machine-readable Portland/Maine ADU rules with citations and verification levels |
| `docs/research/` | Rules report, open questions for the city, primary source copies |
| `data/` | `sources.yaml`, `test_addresses.csv` (10 lots), raw layers (gitignored) |
| `config/cost_assumptions.yaml` | Named, sourced, ranged cost and rent assumptions |
| `src/lotcheck/` | `fetch` (raw data download), `pipeline`, `engine`, `costmodel`, `export`, `siteplan` (Python, uv) |
| `tests/` | pytest (synthetic geometry, rules, best use, permit readiness, site plan, acceptance on 10 lots) |
| `validation/` | Permit-record accuracy check |
| `web/` | Next.js app ([web/README.md](web/README.md), including Vercel deploy notes) |
| `discovery-kit/` | Builder-first interview scripts, landing pages, go/no-go tracker |
| `toolkit/`, `.claude/` | Reusable Claude skills and agents (rules maintenance, report audit, GIS) |

## Quickstart

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
# 0. Download the raw data into data/raw/ (gitignored); writes data/raw/manifest.json
uv sync
uv run python -m lotcheck.fetch            # a few minutes; skips files already present (--force to refresh)
uv run --with rasterio python -m lotcheck.fetch --only usgs_3dep_dem   # optional DEM clip

# 1. Database + pipeline
docker compose up -d                       # PostGIS on localhost:5433 (start dockerd first if needed)
uv run python -m lotcheck.pipeline load    # ~3 min: raw -> layers -> lot facts -> QA

# 2. Engine export: every residential lot, then the 10 test lots again with site plan PDFs, then pack
uv run python -m lotcheck.export --all --workers 8 --plans no --out /tmp/lots
uv run python -m lotcheck.export --addresses data/test_addresses.csv --out /tmp/lots
cp /tmp/lots/plans/*.pdf web/public/data/plans/
uv run --with rasterio python -m lotcheck.export.slope --src /tmp/lots   # optional, ~1 min: slope from USGS lidar
uv run python -m lotcheck.export.pack --src /tmp/lots   # -> web/lot-data/ + web/public/data/address-index.json

# 3. Web app
cd web && npm install && npm run dev       # http://localhost:3000, try "46 Birchvale Dr" or /builders
```

Without Docker, see [docs/pipeline.md](docs/pipeline.md) (apt PostGIS + `LOTCHECK_DB_URL`). The web app runs without
the database, from the committed packed data in `web/lot-data/` (see CONTRACT.md, v1.2).

## Tests

```bash
uv run pytest                                   # all Python tests; DB tests skip if PostGIS isn't loaded
uv run python validation/run_validation.py      # ~2 min; rewrites validation/accuracy.md
cd web && npm run lint && npx vitest run
cd web && npm run build && npx playwright test  # e2e on port 3100 (production mode: fixtures hidden)
```

## Known limitations

- **The drawn buildable area is low-confidence on every lot.** The ADU-to-building separation rule is unknown (a 6 ft
  planning default is used), and front-setback averaging is unresolved. Both are questions for the city.
- **Shoreland per-unit lot area** uses secondary DEP values and an open conflict. Small shoreland lots get
  "can't tell".
- **Floor area is estimated** (footprint × stories), so the 2/3 ADU size cap is an estimate.
- **Interior layout is unknown.** Attached/internal ADUs and duplex conversions are never recommended; they are shown
  as "worth checking on the site visit".
- **Costs are estimates** from search summaries and guides, not builder quotes. Value added on long-term rent alone
  is near zero or negative for detached ADUs at these costs.
- **Validation has approvals only** (no denials), so it can't measure false "yes" answers.
- **Raw data is not in git.** `uv run python -m lotcheck.fetch` re-downloads it from the live endpoints in
  `data/sources.yaml`, so layers the city has edited since 2026-12-14 will differ (compare the sha256 values in
  `data/raw/manifest.json`).
- **Only the 10 test lots ship.** All 15,760 residential lots export in about 90 s but total 812 MB; slim or shard them
  first.
- **Not built:** packet download, builder branding (AC-47), usage counting, "ADUs on your street", print stylesheet,
  axe/Lighthouse audits.

## Docs

[Spec](docs/spec.md) · [Audit](docs/audit.md) · [Engine](docs/engine.md) · [Pipeline](docs/pipeline.md) ·
[Cost model](docs/cost-model.md) · [Site plan](docs/siteplan.md) · [Validation](docs/validation.md) ·
[Data sources](docs/data-sources.md) · [Rules report](docs/research/rules-report.md) ·
[Open questions](docs/research/open-questions.md) · [Integration notes](docs/integration-notes.md) ·
[Web](web/README.md) · [Discovery kit](discovery-kit/README.md)
