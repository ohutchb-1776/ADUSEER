"""CLI: re-download the raw data (data/raw/, gitignored) from the sources in data/sources.yaml.

  uv run python -m lotcheck.fetch                       # everything missing from data/raw
  uv run python -m lotcheck.fetch --only portland_parcels,usda_ssurgo
  uv run python -m lotcheck.fetch --force               # re-download even if files exist
  uv run python -m lotcheck.fetch --dest /tmp/raw       # write somewhere else (e.g. to compare)
  uv run --with rasterio python -m lotcheck.fetch --only usgs_3dep_dem   # DEM clip needs rasterio

Writes data/raw/<source_id>/<file> (same names the pipeline reads) plus a .meta.json per layer,
and data/raw/manifest.json (source id, url, fetched_at, feature count, sha256 per file).
Existing files are kept unless --force. Exit code 1 if any download failed (e.g. a blocked host).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lotcheck.pipeline.config import RAW_DIR

from .http import Http
from .run import load_sources, run
from .plan import jobs_for


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lotcheck.fetch", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated source ids from data/sources.yaml")
    ap.add_argument("--force", action="store_true", help="re-download files that already exist")
    ap.add_argument("--dest", type=Path, default=RAW_DIR, help=f"output directory (default {RAW_DIR})")
    ap.add_argument("--delay", type=float, default=0.5, help="minimum seconds between requests to one host")
    ap.add_argument("--retries", type=int, default=4, help="attempts per request")
    ap.add_argument("--list", action="store_true", help="list source ids and their output files, then exit")
    args = ap.parse_args(argv)
    if args.list:
        for s in load_sources():
            outs = [o for j in jobs_for(s["id"]) for o in j.outputs]
            print(f"{s['id']:30s} {s.get('status', ''):14s} {', '.join(outs) or '(not fetched)'}")
        return 0
    only = [x.strip() for x in args.only.split(",") if x.strip()] if args.only else None
    return run(only=only, force=args.force, dest=args.dest, http=Http(delay=args.delay, retries=args.retries))


if __name__ == "__main__":
    sys.exit(main())
