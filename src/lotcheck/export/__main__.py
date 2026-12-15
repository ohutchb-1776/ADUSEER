"""CLI: export lot reports for the web app.

  uv run python -m lotcheck.export --addresses data/test_addresses.csv
  uv run python -m lotcheck.export --all [--limit N] [--workers N]

Writes web/public/data/lots/<lot_id>.json (EPSG:4326) and updates web/public/data/address-index.json, plus (v1.1)
a preliminary site plan PDF per lot at web/public/data/plans/<lot_id>.pdf via lotcheck.siteplan (default on for
--addresses, off for --all; see --plans), recorded in answers.permit_readiness.site_plan_pdf. Index notes:
fixture entries (lot_id 'fixture-*') are removed from the index (their files are left in place); entries
for exported lots are replaced. Every report is validated against lot_report.schema.json; the command
exits 1 if any report is invalid or any address could not be matched.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from lotcheck.engine.engine import evaluate, load_context
from lotcheck.engine.facts import find_lot_id, load_lot
from lotcheck.pipeline.config import REPO_ROOT
from lotcheck.pipeline.db import connect

from .validate import validate_report

log = logging.getLogger("lotcheck.export")
WEB_DATA = REPO_ROOT / "web" / "public" / "data"
RESIDENTIAL = ("SINGLE FAMILY", "TWO FAMILY", "THREE FAMILY", "FOUR FAMILY", "SEASONAL", "VACANT LAND")


def display_address(a: str | None) -> str | None:
    if not a:
        return a
    words = []
    for w in a.split():
        words.append(w if any(ch.isdigit() for ch in w) else w.capitalize())
    return " ".join(words)


def _site_plan_fn():
    try:
        from lotcheck.siteplan import generate_site_plan
    except ImportError as exc:  # siteplan workstream not installed: leave site_plan_pdf null
        log.warning("lotcheck.siteplan not available (%s); site_plan_pdf stays null", exc)
        return None
    return generate_site_plan


def attach_site_plan(report: dict, out_dir: Path, gen) -> str | None:
    """Render the site plan PDF for `report` into out_dir/plans/<lot_id>.pdf and record its web path."""
    pr = (report.get("answers") or {}).get("permit_readiness")
    if gen is None or not isinstance(pr, dict):
        return None
    path = out_dir / "plans" / f"{report['lot_id']}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    gen(report, path)
    pr["site_plan_pdf"] = f"/data/plans/{report['lot_id']}.pdf"
    return pr["site_plan_pdf"]


def export_lots(lot_ids: list[str], out_dir: Path, generated_at: str, plans: bool = False) -> tuple[list[dict], list[str]]:
    ctx = load_context()
    gen = _site_plan_fn() if plans else None
    index, problems = [], []
    lots_dir = out_dir / "lots"
    lots_dir.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        for lid in lot_ids:
            lot = load_lot(conn, lid)
            if lot is None:
                problems.append(f"{lid}: not found in lc.lot_facts")
                continue
            try:
                report = evaluate(lot, ctx, generated_at=generated_at).report
            except Exception as exc:  # keep going; report the lot as failed
                problems.append(f"{lid}: engine error {type(exc).__name__}: {exc}")
                continue
            report["address"] = display_address(report["address"])
            if gen is not None:
                try:
                    attach_site_plan(report, out_dir, gen)
                except Exception as exc:
                    problems.append(f"{lid}: site plan error {type(exc).__name__}: {exc}")
            errs = validate_report(report)
            if errs:
                problems += [f"{lid}: {e}" for e in errs]
            (lots_dir / f"{lid}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
            index.append({"address": report["address"] or lid, "lot_id": lid,
                          "lon": round(lot.lon, 6), "lat": round(lot.lat, 6)})
    return index, problems


def _chunk_worker(args):
    ids, out_dir, gen, plans = args
    return export_lots(ids, Path(out_dir), gen, plans)


def update_index(out_dir: Path, new_entries: list[dict]) -> int:
    path = out_dir / "address-index.json"
    old = json.loads(path.read_text()) if path.exists() else []
    new_ids = {e["lot_id"] for e in new_entries}
    kept = [e for e in old if not str(e.get("lot_id", "")).startswith("fixture-") and e.get("lot_id") not in new_ids]
    merged = sorted(kept + new_entries, key=lambda e: (e["address"] or "", e["lot_id"]))
    path.write_text(json.dumps(merged, indent=1) + "\n")
    return len(merged)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lotcheck.export", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--addresses", type=Path, help="CSV with columns address and (optional) parcel_id")
    g.add_argument("--all", action="store_true", help="all residential lots")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", type=Path, default=WEB_DATA)
    ap.add_argument("--plans", choices=["auto", "yes", "no"], default="auto",
                    help="write site plan PDFs (auto = yes for --addresses, no for --all)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("fontTools").setLevel(logging.WARNING)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    problems: list[str] = []
    with connect() as conn:
        if args.addresses:
            lot_ids = []
            for row in csv.DictReader(args.addresses.open()):
                lid = find_lot_id(conn, row.get("address"), row.get("parcel_id"))
                if lid is None:
                    problems.append(f"address not matched: {row.get('address')} / {row.get('parcel_id')}")
                else:
                    lot_ids.append(lid)
        else:
            lot_ids = [r[0] for r in conn.execute(
                "SELECT lot_id FROM lc.lot_facts WHERE land_use = ANY(%s) AND address IS NOT NULL ORDER BY lot_id",
                (list(RESIDENTIAL),))]
    if args.limit:
        lot_ids = lot_ids[: args.limit]
    plans = args.plans == "yes" or (args.plans == "auto" and bool(args.addresses))
    t = time.time()
    if args.workers > 1 and len(lot_ids) > 50:
        chunks = [lot_ids[i::args.workers] for i in range(args.workers)]
        index = []
        with ProcessPoolExecutor(args.workers) as ex:
            for idx, probs in ex.map(_chunk_worker, [(c, str(args.out), generated_at, plans) for c in chunks]):
                index += idx
                problems += probs
    else:
        index, probs = export_lots(lot_ids, args.out, generated_at, plans)
        problems += probs
    n = update_index(args.out, index)
    log.info("exported %d lots in %.1fs; address index now has %d entries", len(index), time.time() - t, n)
    for p in problems[:50]:
        log.error(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
