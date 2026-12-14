"""Validate a lot report against lot_report.schema.json plus the semantic checks of spec AC-01."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).with_name("lot_report.schema.json")


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))


def _label(c: float) -> str:
    return "high" if c >= 0.75 else "medium" if c >= 0.5 else "low"


def validate_report(report: dict) -> list[str]:
    """Return a list of problems (empty = valid)."""
    errors = [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
              for e in sorted(_validator().iter_errors(report), key=lambda e: list(map(str, e.absolute_path)))]
    answers = report.get("answers") or {}
    for name in ("can_i", "where", "cost", "earnings"):
        a = answers.get(name)
        if not isinstance(a, dict) or "confidence" not in a:
            continue
        c = a["confidence"]
        if a.get("confidence_label") != _label(c):
            errors.append(f"answers/{name}: confidence_label {a.get('confidence_label')!r} does not match {c}")
        if name != "earnings" and not a.get("citations") and not (c <= 0.25 and a.get("caveats")):
            errors.append(f"answers/{name}: no citations and not flagged as unknown (AC-01)")
    cost = answers.get("cost") or {}
    if cost and not (cost.get("low", 0) <= cost.get("likely", 0) <= cost.get("high", 0)):
        errors.append("answers/cost: low <= likely <= high violated")
    return errors
