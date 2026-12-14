"""CLI: uv run python -m lotcheck.pipeline <command>

Commands
  load      full run: raw -> layers -> lot facts -> QA (default)
  raw       stage 1 only (copy data/raw into schema raw)
  layers    stage 2 only (clean/repair/reproject into schema lc)
  facts     stage 3 only (per-lot joins)
  qa        data-quality report only
Exit code 1 if QA finds a critical issue.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time

from .config import SQL_DIR, db_url
from .db import connect
from .load_raw import load_raw
from .qa import run_qa

log = logging.getLogger("lotcheck.pipeline")


def run_sql_file(conn, name: str) -> None:
    t = time.time()
    conn.execute((SQL_DIR / name).read_text())
    conn.commit()
    log.info("%s done in %.1fs", name, time.time() - t)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lotcheck.pipeline", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="load", choices=["load", "raw", "layers", "facts", "qa"])
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log.info("database: %s", db_url().split("@")[-1])
    with connect() as conn:
        conn.execute("SET client_min_messages = warning")
        load_report = None
        if args.command in ("load", "raw"):
            load_report = load_raw(conn)
        if args.command in ("load", "layers"):
            run_sql_file(conn, "10_layers.sql")
        if args.command in ("load", "facts"):
            run_sql_file(conn, "20_lot_facts.sql")
        if args.command in ("load", "qa"):
            report = run_qa(conn, load_report=load_report)
            for c in report["critical"]:
                log.error("CRITICAL: %s", c)
            for w in report["warnings"]:
                log.warning("%s", w)
            if report["critical"]:
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
