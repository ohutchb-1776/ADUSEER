"""CLI: uv run python -m lotcheck.siteplan <lot_report.json> [-o out.pdf]
        uv run python -m lotcheck.siteplan web/public/data/lots/*.json --out-dir web/public/data/plans
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import generate_site_plan

DEFAULT_DIR = Path("web/public/data/plans")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lotcheck.siteplan", description="Preliminary site plan PDF from a lot report JSON")
    ap.add_argument("reports", nargs="+", type=Path, help="lot report JSON file(s)")
    ap.add_argument("-o", "--output", type=Path, help="output PDF (single input only)")
    ap.add_argument("--out-dir", type=Path, default=None, help=f"output directory (default {DEFAULT_DIR})")
    ap.add_argument("--paper", choices=["letter", "tabloid"], default="letter")
    a = ap.parse_args(argv)
    if a.output and len(a.reports) > 1:
        ap.error("-o works with one input; use --out-dir for several")
    failed = 0
    for src in a.reports:
        try:
            report = json.loads(src.read_text())
            out = a.output or (a.out_dir or DEFAULT_DIR) / f"{report.get('lot_id') or src.stem}.pdf"
            generate_site_plan(report, out, paper=a.paper)
            print(out)
        except Exception as e:  # keep going on batch runs
            failed += 1
            print(f"{src}: {type(e).__name__}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
