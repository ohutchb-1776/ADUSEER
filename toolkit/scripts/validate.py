#!/usr/bin/env python3
"""Validate Claude Skills and Claude Code subagent files in this toolkit.

Usage:
    python scripts/validate.py                 # validate this toolkit (skills/ and agents/)
    python scripts/validate.py PATH [PATH...]  # any toolkit root or .claude/ directory

Checks
  Skills (<root>/skills/<name>/SKILL.md):
    - YAML frontmatter parses; only allowed keys (name, description, license, allowed-tools, metadata, compatibility)
    - name is lowercase-hyphen, <= 64 chars, and equals the folder name
    - description non-empty, < 1024 chars, and says when to trigger ("use ... when/whenever/for/to")
    - body non-empty and < 500 lines; every `references/...` or `scripts/...` path it mentions exists
    - evals/<case>/ folders have prompt.md, case.yaml (schema_version, name == folder) and >= 1 grader
  Agents (<root>/agents/*.md):
    - YAML frontmatter parses; name lowercase-hyphen and equals the file stem
    - description non-empty; tools (if present) is a comma-separated list of known tool names
    - model (if present) in {inherit, sonnet, opus, haiku}; body non-empty
Exit code 1 if any error. Requires PyYAML.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install pyyaml")

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
AGENT_KEYS = {"name", "description", "tools", "model", "color", "skills", "permissionMode"}
KNOWN_TOOLS = {"Read", "Write", "Edit", "MultiEdit", "Glob", "Grep", "Bash", "WebSearch", "WebFetch",
               "Skill", "NotebookEdit", "TodoWrite", "Task", "Agent", "BashOutput", "KillShell"}
MODELS = {"inherit", "sonnet", "opus", "haiku"}
TRIGGER_RE = re.compile(r"\buse (it|this|this skill)?\s*(when|whenever|for|to|in|before)\b|\bwhenever\b|\bwhen the user\b",
                        re.IGNORECASE)


def split_frontmatter(text: str):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.DOTALL)
    if not m:
        return None, text
    return yaml.safe_load(m.group(1)), m.group(2)


def check_skill(skill_dir: Path) -> list[str]:
    errs = []
    f = skill_dir / "SKILL.md"
    if not f.exists():
        return [f"{skill_dir}: missing SKILL.md"]
    try:
        fm, body = split_frontmatter(f.read_text())
    except yaml.YAMLError as e:
        return [f"{f}: invalid YAML frontmatter: {e}"]
    if not isinstance(fm, dict):
        return [f"{f}: missing or non-mapping frontmatter"]
    extra = set(fm) - SKILL_KEYS
    if extra:
        errs.append(f"{f}: unexpected frontmatter keys {sorted(extra)}")
    name, desc = fm.get("name"), fm.get("description")
    if not isinstance(name, str) or not NAME_RE.match(name) or len(name) > 64:
        errs.append(f"{f}: name {name!r} must be lowercase-hyphen, <= 64 chars")
    elif name != skill_dir.name:
        errs.append(f"{f}: name {name!r} != folder {skill_dir.name!r}")
    if not isinstance(desc, str) or not desc.strip():
        errs.append(f"{f}: description missing")
    else:
        if len(desc) >= 1024:
            errs.append(f"{f}: description is {len(desc)} chars (must be < 1024)")
        if not TRIGGER_RE.search(desc):
            errs.append(f"{f}: description does not say when to trigger (e.g. 'Use it whenever ...')")
        if "<" in desc or ">" in desc:
            errs.append(f"{f}: description should not contain angle brackets")
    if not body.strip():
        errs.append(f"{f}: empty body")
    if body.count("\n") > 500:
        errs.append(f"{f}: body over 500 lines; move detail to references/")
    for ref in sorted(set(re.findall(r"`((?:references|scripts)/[\w./-]+)`", body))):
        if not (skill_dir / ref).exists():
            errs.append(f"{f}: referenced file {ref} not found")
    nested = [p for p in skill_dir.rglob("SKILL.md") if p != f and "evals" not in p.relative_to(skill_dir).parts]
    if nested:
        errs.append(f"{f}: nested SKILL.md files {nested}")
    evals = skill_dir / "evals"
    if evals.is_dir():
        cases = [d for d in evals.iterdir() if d.is_dir() and d.name not in ("results", "files")]
        if not cases:
            errs.append(f"{evals}: no eval cases")
        for d in cases:
            for req in ("prompt.md", "case.yaml"):
                if not (d / req).exists():
                    errs.append(f"{d}: missing {req}")
            if (d / "case.yaml").exists():
                c = yaml.safe_load((d / "case.yaml").read_text())
                if not isinstance(c, dict) or c.get("name") != d.name or not isinstance(c.get("schema_version"), str):
                    errs.append(f"{d}/case.yaml: needs schema_version (quoted) and name == folder")
            if not list((d / "graders").glob("*.md")) if (d / "graders").is_dir() else True:
                errs.append(f"{d}: needs at least one graders/*.md")
    return errs


def check_agent(f: Path) -> list[str]:
    errs = []
    try:
        fm, body = split_frontmatter(f.read_text())
    except yaml.YAMLError as e:
        return [f"{f}: invalid YAML frontmatter: {e}"]
    if not isinstance(fm, dict):
        return [f"{f}: missing or non-mapping frontmatter"]
    extra = set(fm) - AGENT_KEYS
    if extra:
        errs.append(f"{f}: unexpected frontmatter keys {sorted(extra)}")
    name = fm.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        errs.append(f"{f}: name {name!r} must be lowercase-hyphen")
    elif name != f.stem:
        errs.append(f"{f}: name {name!r} != file stem {f.stem!r}")
    desc = fm.get("description")
    if not isinstance(desc, str) or len(desc.strip()) < 20:
        errs.append(f"{f}: description missing or too short")
    tools = fm.get("tools")
    if tools is not None:
        items = [t.strip() for t in (tools.split(",") if isinstance(tools, str) else tools)]
        unknown = [t for t in items if t not in KNOWN_TOOLS and not t.startswith("mcp__")]
        if unknown:
            errs.append(f"{f}: unknown tools {unknown}")
    if fm.get("model") is not None and fm["model"] not in MODELS:
        errs.append(f"{f}: model {fm['model']!r} not in {sorted(MODELS)}")
    if not body.strip():
        errs.append(f"{f}: empty system prompt body")
    return errs


def main(argv: list[str]) -> int:
    roots = [Path(p) for p in argv] or [Path(__file__).resolve().parents[1]]
    errors, n_skills, n_agents = [], 0, 0
    for root in roots:
        for sd in sorted((root / "skills").glob("*/")) if (root / "skills").is_dir() else []:
            n_skills += 1
            e = check_skill(sd)
            errors += e
            print(("FAIL " if e else "ok   ") + f"skill  {sd}")
        for af in sorted((root / "agents").glob("*.md")) if (root / "agents").is_dir() else []:
            n_agents += 1
            e = check_agent(af)
            errors += e
            print(("FAIL " if e else "ok   ") + f"agent  {af}")
    print(f"\n{n_skills} skills, {n_agents} agents, {len(errors)} errors")
    for e in errors:
        print("  - " + e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
