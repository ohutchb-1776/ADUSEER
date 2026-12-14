"""Read rules/portland-maine-adu-rules.yaml and turn rules into values, citations and confidence.

The engine never hard-codes a rule value: everything numeric comes through RuleBook.zone_number()
or RuleBook.value(). A missing rule or a null value comes back as None, and callers must report
"can't tell yet" for anything that depends on it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
RULES_PATH = REPO_ROOT / "rules" / "portland-maine-adu-rules.yaml"

# CONTRACT.md verification -> confidence mapping.
VERIFICATION_CONF = {
    "primary_text": 0.9,
    "statute_extract": 0.8,
    "primary_snippet": 0.65,
    "secondary": 0.5,
    "conflicting": 0.35,
    "unverified": 0.25,
}
VERIFICATION_PLAIN = {
    "primary_text": "read in the code text",
    "statute_extract": "from the state statute",
    "primary_snippet": "from an official excerpt or guidance",
    "secondary": "from a secondary source",
    "conflicting": "sources disagree",
    "unverified": "not yet verified",
}

# Keys tried, in order, when a per-zone value is a mapping and no variant was asked for.
DEFAULT_KEYS = ("base", "each", "default", "standard", "default_ft")


def confidence_label(c: float) -> str:
    return "high" if c >= 0.75 else "medium" if c >= 0.5 else "low"


@dataclass
class Rule:
    id: str
    raw: dict

    @property
    def value(self) -> Any:
        return self.raw.get("value")

    @property
    def verification(self) -> str:
        return self.raw.get("verification") or "unverified"

    @property
    def conf(self) -> float:
        """Rule confidence; a null value counts as 0 (spec 4.1)."""
        if self.value is None:
            return 0.0
        return VERIFICATION_CONF.get(self.verification, 0.25)

    @property
    def description(self) -> str:
        return self.raw.get("description") or ""

    @property
    def code_section(self) -> str:
        return self.raw.get("code_section") or ""


@dataclass
class RuleBook:
    meta: dict
    rules: dict[str, Rule]
    sources: dict[str, dict]
    conflicts: list[dict]
    open_questions: list[dict]
    path: Path = field(default=RULES_PATH)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, path: Path | str = RULES_PATH) -> "RuleBook":
        path = Path(path)
        data = yaml.safe_load(path.read_text())
        return cls.from_dict(data, path)

    @classmethod
    def from_dict(cls, data: dict, path: Path = RULES_PATH) -> "RuleBook":
        rules = {r["id"]: Rule(r["id"], r) for r in data.get("rules") or []}
        sources = {s["id"]: s for s in data.get("sources") or []}
        return cls(meta=data.get("meta") or {}, rules=rules, sources=sources,
                   conflicts=data.get("conflicts") or [], open_questions=data.get("open_questions") or [],
                   path=path)

    # ------------------------------------------------------------------ access
    def get(self, rule_id: str) -> Rule | None:
        return self.rules.get(rule_id)

    def value(self, rule_id: str) -> Any:
        r = self.get(rule_id)
        return None if r is None else r.value

    def conf(self, rule_id: str) -> float:
        r = self.get(rule_id)
        return 0.0 if r is None else r.conf

    def verification(self, rule_id: str) -> str:
        r = self.get(rule_id)
        return "unverified" if r is None else r.verification

    def zone_raw(self, rule_id: str, zone: str | None) -> Any:
        """The per-zone entry of a `city_zone_*` style mapping, or None."""
        v = self.value(rule_id)
        if not isinstance(v, dict) or zone is None:
            return None
        return v.get(zone)

    def zone_number(self, rule_id: str, zone: str | None, variant: str | None = None) -> float | None:
        """Numeric per-zone value. Mapping entries are resolved by `variant` first (e.g.
        'small_island_lot', 'small_island_lot_each'), then DEFAULT_KEYS. Anything non-numeric -> None."""
        entry = self.zone_raw(rule_id, zone)
        return _number(entry, variant)

    def applies_to_zone(self, rule_id: str, zone: str | None) -> bool:
        r = self.get(rule_id)
        if r is None:
            return False
        zones = (r.raw.get("applies_to") or {}).get("zones")
        if zones is None or isinstance(zones, str):
            return True  # 'all', 'all_residential_allowed', ... (caller checks residential use)
        return zone in zones

    def conflicts_for(self, rule_ids) -> list[dict]:
        """Unresolved conflicts that touch any of rule_ids. A conflict counts as unresolved when its
        resolution text says 'unresolved' or asks to confirm/check (the YAML has no status field)."""
        ids = set(rule_ids)

        def unresolved(c: dict) -> bool:
            res = " ".join(str(c.get("resolution", "")).split()).lower()
            return (not res) or "unresolved" in res or "confirm" in res or "check " in res

        return [c for c in self.conflicts if ids & set(c.get("rule_ids") or []) and unresolved(c)]

    def open_questions_for(self, rule_id: str) -> list[dict]:
        return [q for q in self.open_questions if rule_id in (q.get("rule_ids") or [])]

    # ------------------------------------------------------------------ citations
    def source_url(self, rule_id: str) -> str:
        r = self.get(rule_id)
        if r is None:
            return ""
        for sid in r.raw.get("source_ids") or []:
            url = (self.sources.get(sid) or {}).get("url")
            if url:
                return url
        return ""

    def citation(self, rule_id: str) -> dict:
        r = self.get(rule_id)
        if r is None:
            return {"rule_id": rule_id, "code_section": "", "source_url": "", "verification": "unverified"}
        return {"rule_id": rule_id, "code_section": r.code_section, "source_url": self.source_url(rule_id),
                "verification": r.verification}

    def note(self, rule_id: str, text: str | None = None) -> str:
        """Plain-language note with its citation and verification label (for rules_notes/caveats)."""
        r = self.get(rule_id)
        if r is None:
            return f"{text or rule_id} [rule {rule_id} missing from rules file]"
        v = r.verification
        return f"{text or r.description} ({r.code_section}; {VERIFICATION_PLAIN.get(v, v)})"


def _number(entry: Any, variant: str | None = None) -> float | None:
    if isinstance(entry, bool):
        return None
    if isinstance(entry, (int, float)):
        return float(entry)
    if isinstance(entry, dict):
        keys = ((variant,) if variant else ()) + DEFAULT_KEYS
        for k in keys:
            if k in entry:
                n = _number(entry[k])
                if n is not None:
                    return n
                if k == variant:
                    continue
                return None  # e.g. {base: null}: an explicit null wins over later keys
    return None


@dataclass
class Tracker:
    """Collects the rules an answer used, which of them were limiting, caveats and caps."""

    book: RuleBook
    used: list[str] = field(default_factory=list)
    limiting: list[str] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)
    caps: list[tuple[float, str]] = field(default_factory=list)
    unknown: bool = False
    planning: set = field(default_factory=set)  # null rules replaced by a planning default (conf 0.25)

    def use(self, rule_id: str, limiting: bool = False, planning_default: bool = False) -> None:
        if planning_default:
            self.planning.add(rule_id)
        if rule_id not in self.used:
            self.used.append(rule_id)
        if limiting and rule_id not in self.limiting:
            self.limiting.append(rule_id)

    def promote(self, rule_id: str) -> None:
        """Make rule_id the first limiting rule (it decided the answer)."""
        self.use(rule_id, True)
        self.limiting.remove(rule_id)
        self.limiting.insert(0, rule_id)

    def caveat(self, text: str) -> None:
        if text and text not in self.caveats:
            self.caveats.append(text)

    def cap(self, max_conf: float, reason: str) -> None:
        self.caps.append((max_conf, reason))

    def citations(self) -> list[dict]:
        order = self.limiting + [r for r in self.used if r not in self.limiting]
        out = []
        for r in order:
            c = self.book.citation(r)
            if r in self.planning:
                c["note"] = "rule value unknown; a planning assumption was used (not a code rule)"
            out.append(c)
        return out

    def confidence(self, dq: float = 1.0) -> float:
        lim = self.limiting or self.used
        base = min((VERIFICATION_CONF["unverified"] if r in self.planning else self.book.conf(r) for r in lim),
                   default=0.25)
        c = base * dq
        if self.unknown:
            c = min(c, 0.25)
        for cap, _ in self.caps:
            c = min(c, cap)
        # conflicts touching a limiting rule cap the label at low (spec 4.3)
        for conf in self.book.conflicts_for(lim):
            c = min(c, 0.49)
            self.caveat(f"Sources disagree ({conf['id']}): {' '.join(str(conf.get('description', '')).split())}")
        return round(max(0.0, min(1.0, c)), 2)
