# Claude toolkit: policy, housing, real estate and startup validation

These are reusable **Claude Skills** and **Claude Code subagents** for policy and political research, economics, housing markets, real-estate feasibility, zoning and land-use law, and early-stage startup validation. They were built from the lessons of the Lot Check Portland project, an ADU lot-feasibility tool for Portland, Maine.

All of them follow the same rules:
- **Primary sources first.** Every claim gets a verification level (`primary_text`, `statute_extract`, `primary_snippet`, `secondary`, `unverified`, `conflicting`) and a source URL or path.
- **Never guess.** Unknown values are `null` plus a note.
- **Watch for same-name places and laws** (Portland, Maine vs. Portland, Oregon), conflicting statute versions, and effective dates that differ by municipality type.
- **Blocked network hosts get reported by exact name.** The assistant asks you to allow the host instead of quietly falling back to weaker sources.
- **Model assumptions are named, sourced, editable, ranged and flagged.**

## Skills (`skills/`)
| Skill | What it does | Use it when |
|---|---|---|
| `policy-research` | Bill → chaptered law → codified section → local implementation; legislative history, fiscal notes, roll calls, stakeholders, ballot measures, council orders. Produces a sourced brief. Includes a federal, state and municipal source directory and a Maine worked example | "What did bill X change, when does it apply, who backed it?" |
| `zoning-code-analysis` | Extracts per-zone dimensional and ADU rules plus overlays from a code and state preemption laws into cited rules YAML (template schema included), with conflicts and permitting-office questions | Reading a zoning code, building a rules engine, "what can I build here?" |
| `housing-market-analysis` | Rents, prices, AMI and cost burden, FMR/SAFMR, vouchers, ACS tables, vacancy, permits, demographics. Produces a market memo | Rent or price questions, affordability, inputs for a pro forma or pitch |
| `development-pro-forma` | Small-project feasibility: cost stack, site risks, financing, cash flow, NPV, IRR, payback, sensitivity, assumption register. Includes `scripts/proforma.py` (standard library only) | "Does this ADU or duplex pencil out?" |
| `economic-policy-analysis` | Incidence, cost-benefit, supply and demand, evidence hierarchy, and honest literature summaries for housing policies (rent control, zoning reform, STR caps, inclusionary zoning, ...). Keeps evidence separate from values | "Does policy X work? Who wins and who loses?" |
| `customer-discovery` | Mom Test scripts, recruiting, commitment-based offer tests, go/no-go criteria, trackers, synthesis | Validating a startup idea, pricing tests, making sense of interview notes |
| `source-verification` | Claim extraction → primary-source tracing → disambiguation → version and date checks → verification table | Fact-checking anything before you rely on it |

Each skill has a `SKILL.md` (with trigger description), `references/` for detail, and `evals/` with 2–3 example prompts and graders in the `claude plugin eval` layout.

## Subagents (`agents/`)
| Agent | Role | Tools |
|---|---|---|
| `policy-researcher` | Sourced legislative and political briefs | Read, Grep, Glob, Write, WebSearch, WebFetch, Skill |
| `zoning-analyst` | Code → cited rules YAML + open questions | + Edit, Bash (PDF extraction) |
| `housing-economist` | Market memos and policy evidence | Read, Grep, Glob, Write, Bash, Web, Skill |
| `pro-forma-analyst` | Builds and reviews feasibility models using the pro forma script | + Edit, Bash |
| `fact-checker` | Adversarial: tries to disprove each claim and returns a verification table (read-only) | Read, Grep, Glob, Web, Skill |
| `devils-advocate-investor` | Stress-tests a business: bottom-up market size, unit economics, competition, regulatory risk; demands evidence (read-only) | Read, Grep, Glob, Web, Skill |

Project-specific skills and agents live in the Lot Check Portland repo under `.claude/`: the skills `portland-maine-adu-rules` and `lot-feasibility-gis`, and the agents `rules-maintainer` and `lot-report-auditor`. Claude Code loads them automatically when you work in that repo.

## Install

### (a) claude.ai
1. Go to Settings → Capabilities → Skills and upload `dist/<name>.zip`, one per skill. Each zip contains the `<name>/` folder with `SKILL.md`, `references/` and `scripts/`; `evals/` is left out.
2. To rebuild the zips after you edit a skill, run `python scripts/build_dist.py`.
3. Subagents are a Claude Code feature. On claude.ai, the skills do the work directly.

### (b) Claude Code
```bash
mkdir -p ~/.claude/skills ~/.claude/agents
cp -r skills/* ~/.claude/skills/
cp agents/*.md ~/.claude/agents/
```
Or keep the toolkit as its own git repo and symlink it, so that edits stay versioned:
```bash
git clone <your-toolkit-repo> ~/code/claude-toolkit
for d in ~/code/claude-toolkit/skills/*/; do ln -sfn "$d" ~/.claude/skills/$(basename "$d"); done
for f in ~/code/claude-toolkit/agents/*.md; do ln -sfn "$f" ~/.claude/agents/; done
```
Per project instead: copy into `<repo>/.claude/skills/` and `<repo>/.claude/agents/`.

**Persistence warning:** a cloud Claude session's home directory is temporary. This toolkit was created at `/home/user/claude-toolkit` and copied into the Lot Check Portland repo at `toolkit/` so it gets pushed with that repo. To keep it long-term, move it to its own git repo or download the `dist/` zips.

## Validate and test
```bash
python scripts/validate.py                       # this toolkit
python scripts/validate.py /path/to/repo/.claude  # project skills and agents
python skills/development-pro-forma/scripts/proforma.py --example > /tmp/deal.json && \
  python skills/development-pro-forma/scripts/proforma.py /tmp/deal.json --grid monthly_rent,total_cost
claude plugin eval skills/<name> --allow-tools Write,Edit,Bash   # optional; real billed model runs
```
The validator checks the skill frontmatter (lowercase-hyphen name matching the folder, description under 1024 characters that says when to trigger, allowed keys only), that referenced files exist, the eval layout, and the agent frontmatter (name, description, known tools, model). It needs PyYAML.

## Layout
```
claude-toolkit/
  README.md
  skills/<name>/SKILL.md, references/, scripts/, evals/
  agents/<name>.md
  scripts/validate.py, scripts/build_dist.py
  dist/<name>.zip
```
