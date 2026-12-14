#!/usr/bin/env python3
"""Zip each skill folder into dist/<name>.zip for upload to claude.ai (Settings -> Capabilities -> Skills).

The zip contains the folder itself (<name>/SKILL.md, <name>/references/...). evals/, __pycache__ and
*.pyc are left out. Usage: python scripts/build_dist.py [skills_dir ...]   (default: ./skills)
"""
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
dist.mkdir(exist_ok=True)
for skills_dir in [Path(p) for p in sys.argv[1:]] or [root / "skills"]:
    for sd in sorted(p for p in skills_dir.iterdir() if (p / "SKILL.md").exists()):
        out = dist / f"{sd.name}.zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(sd.rglob("*")):
                rel = f.relative_to(sd)
                if f.is_dir() or rel.parts[0] == "evals" or "__pycache__" in rel.parts or f.suffix == ".pyc":
                    continue
                z.write(f, Path(sd.name) / rel)
        print(f"{out.relative_to(root)}  ({len(zipfile.ZipFile(out).namelist())} files)")
