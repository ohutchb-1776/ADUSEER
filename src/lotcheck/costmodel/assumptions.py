"""Load and validate config/cost_assumptions.yaml."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, PrivateAttr, model_validator

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "config" / "cost_assumptions.yaml"

Verification = Literal["primary", "secondary", "estimate"]


class Source(BaseModel):
    title: str
    url: str | None = None


class Range(BaseModel):
    low: float
    likely: float
    high: float

    @model_validator(mode="after")
    def _ordered(self) -> "Range":
        if not (self.low <= self.likely <= self.high):
            raise ValueError(f"range must satisfy low <= likely <= high, got {self}")
        return self


class Assumption(BaseModel):
    id: str
    value: float | Range | None
    unit: str
    source: Source
    as_of: date
    verification: Verification
    notes: str

    @model_validator(mode="after")
    def _sourced(self) -> "Assumption":
        if not self.source.title.strip():
            raise ValueError(f"{self.id}: source.title is required")
        if self.verification != "estimate" and not (self.source.url or "").strip():
            raise ValueError(f"{self.id}: {self.verification} assumptions need source.url")
        if self.verification == "estimate" and len(self.notes.strip()) <= 20:
            raise ValueError(f"{self.id}: estimates must explain their reasoning in notes")
        return self

    def triple(self) -> tuple[float | None, float | None, float | None]:
        """(low, likely, high); a scalar returns the same value three times."""
        if self.value is None:
            return (None, None, None)
        if isinstance(self.value, Range):
            return (self.value.low, self.value.likely, self.value.high)
        v = float(self.value)
        return (v, v, v)


class AssumptionSet(BaseModel):
    meta: dict
    assumptions: list[Assumption]
    _by_id: dict[str, Assumption] = PrivateAttr(default_factory=dict)

    @model_validator(mode="after")
    def _unique(self) -> "AssumptionSet":
        ids = [a.id for a in self.assumptions]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate assumption ids: {sorted(dupes)}")
        self._by_id = {a.id: a for a in self.assumptions}
        return self

    def get(self, aid: str) -> Assumption:
        try:
            return self._by_id[aid]
        except KeyError:
            raise KeyError(f"assumption {aid!r} not found in cost_assumptions.yaml") from None

    def pick(self, aid: str, case: str) -> float:
        """Value for case 'low' | 'likely' | 'high'."""
        lo, li, hi = self.get(aid).triple()
        if li is None:
            raise ValueError(f"assumption {aid!r} has no value")
        return {"low": lo, "likely": li, "high": hi}[case]

    def scalar(self, aid: str) -> float:
        return self.pick(aid, "likely")


def load_assumptions(path: str | Path | None = None) -> AssumptionSet:
    """Load and validate assumptions. Path order: argument, $LOTCHECK_COST_ASSUMPTIONS, repo default."""
    p = Path(path or os.environ.get("LOTCHECK_COST_ASSUMPTIONS") or DEFAULT_PATH)
    raw = yaml.safe_load(p.read_text())
    return AssumptionSet.model_validate(raw)
