"""Run the fetch jobs for the sources in data/sources.yaml and keep data/raw/manifest.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import yaml

from lotcheck.pipeline.config import RAW_DIR, REPO_ROOT

from .common import FileResult, meta_path_for, now_iso, sha256_file, write_json
from .http import FetchError, HostUnreachable, Http
from .plan import JOBS, Job, jobs_for

SOURCES_YAML = REPO_ROOT / "data" / "sources.yaml"
MANIFEST_NAME = "manifest.json"


def load_sources(path: Path = SOURCES_YAML) -> list[dict]:
    return yaml.safe_load(path.read_text())["sources"]


def load_manifest(dest: Path) -> dict:
    p = dest / MANIFEST_NAME
    if p.exists():
        try:
            doc = json.loads(p.read_text())
            if isinstance(doc.get("files"), dict):
                return doc
        except json.JSONDecodeError:
            pass
    return {"files": {}}


def _entry(source_id: str, rel: str, url: str, fetched_at: str | None, count: int | None, path: Path,
           status: str) -> dict:
    return {"source_id": source_id, "path": rel, "url": url, "fetched_at": fetched_at, "feature_count": count,
            "bytes": path.stat().st_size, "sha256": sha256_file(path), "status": status}


def _existing_entry(job: Job, rel: str, dest: Path, previous: dict | None) -> dict:
    """Manifest entry for a file that is already present and was not re-downloaded."""
    path = dest / rel
    if previous and previous.get("bytes") == path.stat().st_size:
        return {**previous, "status": "present"}
    fetched_at, count, url = None, None, job.url
    meta = dest / meta_path_for(rel)
    if job.source_id == "usda_ssurgo":
        meta = dest / "usda_ssurgo" / "ssurgo.meta.json"
    elif job.source_id == "usgs_3dep_dem":
        meta = dest / "usgs_3dep_dem" / "dem.meta.json"
    if meta.exists():
        m = json.loads(meta.read_text())
        fetched_at = m.get("downloaded_at")
        url = m.get("source_url") or m.get("source") or url
        if rel.endswith(".geojson") and meta.name != "ssurgo.meta.json":
            count = m.get("feature_count")
    if count is None and rel.endswith((".geojson", ".json")):
        doc = json.loads(path.read_text())
        count = len(doc["features"]) if isinstance(doc, dict) and "features" in doc else len(doc)
    return _entry(job.source_id, rel, url, fetched_at, count, path, "present")


def run(only: list[str] | None = None, force: bool = False, dest: Path = RAW_DIR, http: Http | None = None,
        sources_path: Path = SOURCES_YAML, log: Callable[[str], None] = print) -> int:
    """Fetch every source (or only the given ids). Returns a process exit code:
    0 = everything the pipeline needs is present; 1 = at least one job failed."""
    http = http or Http()
    dest = Path(dest)
    sources = load_sources(sources_path)
    known = {s["id"] for s in sources}
    if only:
        unknown = [i for i in only if i not in known]
        if unknown:
            log(f"unknown source id(s): {', '.join(unknown)}. Known: {', '.join(sorted(known))}")
            return 2
    manifest = load_manifest(dest)
    files: dict = manifest["files"]
    failures: list[str] = []
    unreachable: dict[str, str] = {}
    not_fetched: list[str] = []

    for src in sources:
        sid = src["id"]
        if only and sid not in only:
            continue
        jobs = jobs_for(sid)
        if not jobs:
            note = (src.get("notes") or "").strip()
            log(f"- {sid}: not fetched (status '{src.get('status')}', not used by the pipeline). {note}")
            not_fetched.append(sid)
            continue
        for job in jobs:
            label = f"{sid} -> {', '.join(job.outputs)}" if len(job.outputs) == 1 else f"{sid} ({len(job.outputs)} files)"
            if not force and all((dest / o).exists() for o in job.outputs):
                log(f"- {label}: already present, skipped (use --force to re-download)")
                for o in job.outputs:
                    files[o] = _existing_entry(job, o, dest, files.get(o))
                continue
            host = job.url.split("/")[2]
            if host in unreachable:
                log(f"x {label}: skipped, host {host} already failed this run")
                failures.append(label)
                continue
            log(f"> {label}: downloading from {job.url}")
            try:
                results: list[FileResult] = job.run(http, dest)
            except HostUnreachable as e:
                unreachable[e.host] = e.reason
                log(f"x {label}: {e}")
                failures.append(label)
                continue
            except FetchError as e:
                log(f"x {label}: {e}")
                failures.append(label)
                continue
            for r in results:
                files[r.path] = _entry(sid, r.path, r.url, r.extra.get("fetched_at") or now_iso(),
                                       r.feature_count, dest / r.path, "downloaded")
                n = f"{r.feature_count:,} records" if r.feature_count is not None else "raster"
                log(f"  ok {r.path}: {n}")

    manifest["generated_at"] = now_iso()
    manifest["files"] = dict(sorted(files.items()))
    write_json(dest / MANIFEST_NAME, manifest, indent=1)
    log(f"manifest: {dest / MANIFEST_NAME} ({len(files)} files)")
    if unreachable:
        log("Blocked/unreachable hosts:")
        for host, reason in unreachable.items():
            log(f"  {host}: {reason}")
    if failures:
        log(f"FAILED: {len(failures)} job(s): {'; '.join(failures)}")
        return 1
    log("done")
    return 0


def all_outputs() -> list[str]:
    return [o for j in JOBS for o in j.outputs]
