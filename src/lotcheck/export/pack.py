"""Pack exported lot reports into compact, sharded files the web app can ship for every lot.

  uv run python -m lotcheck.export.pack --src <dir with lots/*.json> [--out web/lot-data]

A full report is ~66 KB, mostly text repeated on every lot (citations, rules notes, caveats, checklist
items). Packing is lossless for that text and changes geometry only slightly:

1. Dictionary: any string (>= 40 chars) or object (>= 60 chars as JSON) that occurs in at least
   MIN_REPEATS reports is stored once in dict.json.gz and replaced by {"$d": <index>}.
2. Geometry: map coordinates (buildable area, lot outline, buildings) are simplified with
   Douglas-Peucker at ~0.25 m and rounded to 6 decimals (~0.1 m). Areas and lengths are already
   numbers in the report, so they do not change. Plans stay "not a survey".
3. Shards: reports are grouped by assessor map+block (the lot id up to the first letter after the
   dash, e.g. "256-B") into shards/<key>.json.gz, a {lot_id: packed_report} object.

The web app (web/lib/packed.ts) reads a shard, expands the {"$d": i} references and validates the
result like any other report.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import re
import sys
from collections import Counter
from pathlib import Path

from lotcheck.pipeline.config import REPO_ROOT

from .finder import write_finder
from .neighborhood import add_neighborhood
from .permits import benchmarks
from .slope import NOTES as SLOPE_NOTES
from .slope import OUT as SLOPE_FILE

log = logging.getLogger("lotcheck.export.pack")
DEFAULT_OUT = REPO_ROOT / "web" / "lot-data"
MIN_REPEATS = 3
MIN_STR = 40
MIN_OBJ = 60
SIMPLIFY_DEG = 2.5e-6  # ~0.25 m in latitude at Portland
GEOM_KEYS = {"buildable_area", "geometry", "footprint", "proposed_adu"}
FORMAT_VERSION = 1


def shard_key(lot_id: str) -> str:
    m = re.match(r"^([0-9A-Za-z]+-[A-Za-z]*)", lot_id)
    key = m.group(1) if m else lot_id[:3]
    return re.sub(r"[^0-9A-Za-z-]", "_", key)


def _dumps(o) -> str:
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False, sort_keys=True)


# ---------------------------------------------------------------- geometry

def _perp(p, a, b) -> float:
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / (dx * dx + dy * dy) ** 0.5


def _dp(pts: list, tol: float) -> list:
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        best, idx = 0.0, -1
        for k in range(i + 1, j):
            d = _perp(pts[k], pts[i], pts[j])
            if d > best:
                best, idx = d, k
        if best > tol and idx > 0:
            keep[idx] = True
            stack += [(i, idx), (idx, j)]
    return [p for p, k in zip(pts, keep) if k]


def _ring(ring: list) -> list:
    out = [[round(x, 6), round(y, 6)] for x, y, *_ in _dp(ring, SIMPLIFY_DEG)]
    if len(out) < 4:  # keep a valid closed ring; fall back to rounding only
        out = [[round(x, 6), round(y, 6)] for x, y, *_ in ring]
    return out


def simplify_geom(g):
    if not isinstance(g, dict):
        return g
    if g.get("type") == "Feature":
        return {**g, "geometry": simplify_geom(g.get("geometry"))}
    t, c = g.get("type"), g.get("coordinates")
    if c is None:
        return g
    if t == "Polygon":
        return {**g, "coordinates": [_ring(r) for r in c]}
    if t == "MultiPolygon":
        return {**g, "coordinates": [[_ring(r) for r in poly] for poly in c]}
    if t == "LineString":
        return {**g, "coordinates": [[round(x, 6), round(y, 6)] for x, y, *_ in c]}
    return g


def simplify_report(o):
    """Simplify every geometry-valued key, recursively."""
    if isinstance(o, dict):
        return {k: (simplify_geom(v) if k in GEOM_KEYS and isinstance(v, dict) and ("coordinates" in v or v.get("type") == "Feature")
                    else simplify_report(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [simplify_report(v) for v in o]
    return o


# ---------------------------------------------------------------- dictionary

def _candidates(o, seen: set):
    """Yield the JSON text of every string/object in `o` big enough to be worth a dictionary entry."""
    if isinstance(o, str):
        if len(o) >= MIN_STR:
            seen.add(_dumps(o))
    elif isinstance(o, dict):
        s = _dumps(o)
        if len(s) >= MIN_OBJ and "coordinates" not in o:
            seen.add(s)
        for v in o.values():
            _candidates(v, seen)
    elif isinstance(o, list):
        for v in o:
            _candidates(v, seen)


def _replace(o, ids: dict):
    if isinstance(o, str):
        if len(o) >= MIN_STR:
            i = ids.get(_dumps(o))
            if i is not None:
                return {"$d": i}
        return o
    if isinstance(o, dict):
        if "$d" in o:
            raise ValueError("report already contains a '$d' key")
        if "coordinates" not in o:
            i = ids.get(_dumps(o))
            if i is not None:
                return {"$d": i}
        return {k: _replace(v, ids) for k, v in o.items()}
    if isinstance(o, list):
        return [_replace(v, ids) for v in o]
    return o


def expand(o, values: list):
    """Inverse of _replace (used by tests; the web app has its own copy)."""
    if isinstance(o, dict):
        if set(o) == {"$d"}:
            return values[o["$d"]]
        return {k: expand(v, values) for k, v in o.items()}
    if isinstance(o, list):
        return [expand(v, values) for v in o]
    return o


def pack(reports: dict[str, dict]) -> tuple[list, dict[str, dict]]:
    """Return (dictionary values, {lot_id: packed report})."""
    counts: Counter = Counter()
    for r in reports.values():
        seen: set = set()
        _candidates(r, seen)
        counts.update(seen)
    keys = sorted((k for k, n in counts.items() if n >= MIN_REPEATS), key=lambda k: (-counts[k], k))
    ids = {k: i for i, k in enumerate(keys)}
    values = [json.loads(k) for k in keys]
    return values, {lid: _replace(r, ids) for lid, r in reports.items()}


def add_site_context(reports: dict[str, dict], slope_path: Path = SLOPE_FILE) -> None:
    """Add `site.slope` (from lotcheck.export.slope, if it has been run) and citywide `permit_benchmarks`."""
    slope = json.loads(slope_path.read_text()) if slope_path.exists() else {"lots": {}, "source": None}
    if not slope_path.exists():
        log.warning("%s not found: run `uv run --with rasterio python -m lotcheck.export.slope` for slope", slope_path)
    bench = benchmarks()
    for lid, r in reports.items():
        s = slope["lots"].get(lid)
        r["site"] = {"slope": {**s, "note": SLOPE_NOTES[s["risk"]], "source": slope["source"]} if s else None}
        r["permit_benchmarks"] = bench


def write_gz(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(_dumps(obj).encode(), compresslevel=9, mtime=0)  # mtime=0: byte-stable output
    path.write_bytes(data)
    return len(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lotcheck.export.pack", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, required=True, help="directory holding lots/*.json from lotcheck.export")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--index-out", type=Path, default=REPO_ROOT / "web" / "public" / "data" / "address-index.json",
                    help="where to write the (minified) address index; taken from <src>/address-index.json")
    ap.add_argument("--no-neighborhood", action="store_true", help="skip the neighborhood context block")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    files = sorted((args.src / "lots").glob("*.json"))
    reports = {}
    raw = 0
    for f in files:
        r = json.loads(f.read_text())
        if r.get("fixture"):
            continue
        raw += len(_dumps(r))
        reports[r["lot_id"]] = r
    index = json.loads((args.src / "address-index.json").read_text())
    index = [e for e in index if e.get("lot_id") in reports]
    if not args.no_neighborhood:
        add_neighborhood(reports, {e["lot_id"]: (e["lon"], e["lat"]) for e in index})
    add_site_context(reports)
    coords = {e["lot_id"]: (e["lon"], e["lat"]) for e in index}
    gen_at = max((r.get("generated_at") or "" for r in reports.values()), default="")
    n_rows = write_finder(args.index_out.parent / "finder.json", reports, coords, gen_at)
    log.info("lot finder table: %d rows", n_rows)
    reports = {lid: simplify_report(r) for lid, r in reports.items()}
    values, packed = pack(reports)
    args.index_out.write_text(json.dumps(index, separators=(",", ":"), ensure_ascii=False) + "\n")

    shards: dict[str, dict] = {}
    for lid, r in packed.items():
        shards.setdefault(shard_key(lid), {})[lid] = r
    shard_dir = args.out / "shards"
    if shard_dir.exists():
        for old in shard_dir.glob("*.json.gz"):
            old.unlink()
    total = write_gz(args.out / "dict.json.gz", {"format": FORMAT_VERSION, "values": values})
    for key, lots in shards.items():
        total += write_gz(shard_dir / f"{key}.json.gz", lots)
    (args.out / "manifest.json").write_text(json.dumps({
        "format": FORMAT_VERSION, "lots": len(packed), "shards": len(shards), "dictionary_entries": len(values),
        "bytes_gzipped": total, "bytes_unpacked_json": raw,
    }, indent=1) + "\n")
    log.info("packed %d lots into %d shards + %d dictionary entries: %.1f MB gzipped (from %.1f MB JSON)",
             len(packed), len(shards), len(values), total / 1e6, raw / 1e6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
