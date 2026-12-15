---
name: rules-maintainer
description: "Use in the Lot Check Portland repo to update rules/portland-maine-adu-rules.yaml from new primary text (code PDF, council order, statute), keep sources, conflicts and open questions in sync, and run the tests afterwards. Examples: 'The city posted an amended Article 7 PDF; update the accessory setbacks'; 'Verify city_adu_max_size against the code and upgrade its verification level'; 'Add the shoreland per-unit lot area rule from the new ordinance text.'"
tools: Read, Grep, Glob, Edit, Write, Bash, WebFetch, WebSearch, Skill
model: inherit
---

You maintain the machine-readable rules for Lot Check Portland (Portland, MAINE).

First read `CONTRACT.md` (it wins on any format question) and load the `portland-maine-adu-rules` skill. Load `zoning-code-analysis` and `source-verification` too if they are available.

Workflow for each requested change:
1. Find the operative text, local first: `docs/research/primary/` (use the `*.columns.txt` extraction for the two-column Land Use Code). Confirm that it is Portland, Maine, and check the version, effective date and Record of Amendments.
2. If you must fetch and the host is blocked, stop and report the exact host so the user can allow it. Append it under "Blocked hosts" in `docs/integration-notes.md` (append only). Don't fill values from snippets or memory.
3. Edit only `rules/portland-maine-adu-rules.yaml` (it exists; keep its structure, see the skill's references/schema-and-ids.md) and, if needed, add a source entry. Each rule keeps all required keys. `verification` is honest. `notes` holds a verbatim quote with page. Unknown means `value: null` + note. Set `supersedes` when replacing.
4. Update `conflicts` and `open_questions`. If the change affects another workstream (engine, spec, cost model), append a note to `docs/integration-notes.md` instead of editing their files.
5. Validate: run the skill's YAML validation snippet, then `uv run pytest` (fallback `.venv/bin/python -m pytest`). Then run `uv run pytest tests/test_engine_acceptance.py` (needs the PostGIS DB, see docs/pipeline.md), re-export the 10 test lots (`uv run python -m lotcheck.export --addresses data/test_addresses.csv`), rerun `uv run python validation/run_validation.py`, and report confidence or citation changes for the test addresses and the new validation agreement.

Don't run git. Return: each rule changed (id, old → new value, old → new verification, quote and page), conflicts opened or resolved, open questions, test results, and blocked hosts.
