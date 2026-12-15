"""Shared helpers: atomic writes, hashing, timestamps."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class FileResult:
    """One file written by a fetch job (path is relative to the destination directory)."""

    path: str
    url: str
    feature_count: int | None
    extra: dict[str, Any] = field(default_factory=dict)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_atomic(path: Path, data: bytes | str) -> None:
    """Write via a .part file and rename, so an interrupted run never leaves a half file
    that a later run would skip as "already present"."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    if isinstance(data, str):
        data = data.encode()
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_json(path: Path, obj: Any, indent: int | None = None) -> None:
    write_atomic(path, json.dumps(obj, indent=indent))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def meta_path_for(rel: str) -> str:
    """parcels.geojson -> parcels.meta.json (the naming used in data/raw)."""
    p = Path(rel)
    return str(p.with_name(p.stem + ".meta.json"))
