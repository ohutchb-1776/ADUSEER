"""CLI: uv run python -m lotcheck.costmodel --sqft 600 --bedrooms 1 --depth-to-bedrock-in 30"""

from __future__ import annotations

import argparse
import json
import sys

from .assumptions import load_assumptions
from .model import CostInputs, run


def _yesno(v: str) -> bool:
    if v.lower() in {"yes", "y", "true", "1"}:
        return True
    if v.lower() in {"no", "n", "false", "0"}:
        return False
    raise argparse.ArgumentTypeError("expected yes/no")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lotcheck.costmodel", description="ADU cost + rent estimate for Portland, Maine (JSON).")
    ap.add_argument("--sqft", type=float, required=True, help="ADU floor area, sq ft")
    ap.add_argument("--bedrooms", type=int, default=1, choices=[0, 1, 2], help="0 = studio")
    ap.add_argument("--build-type", default="site_built", choices=["site_built", "modular"])
    ap.add_argument("--foundation", default="frost_wall", choices=["frost_wall", "slab"])
    ap.add_argument("--depth-to-bedrock-in", type=float, default=None, help="SSURGO depth to bedrock (in); omit if unknown")
    ap.add_argument("--crane-ok", type=_yesno, default=None, help="yes/no; omit if unknown")
    ap.add_argument("--side-yard-clearance-ft", type=float, default=None)
    ap.add_argument("--stories", type=int, default=1, choices=[1, 2])
    ap.add_argument("--sprinkler-required", type=_yesno, default=None, help="yes/no; omit if unknown")
    ap.add_argument("--financing", default="cash", choices=["cash", "heloc", "renovation_loan"])
    ap.add_argument("--main-house-bedrooms", type=int, default=3, choices=[2, 3, 4])
    ap.add_argument("--main-house-rent", type=float, default=None, help="override main-house monthly rent (owner swap)")
    ap.add_argument("--project-type", default="detached_adu",
                    choices=["detached_adu", "interior_conversion", "attached_addition", "duplex_conversion", "new_principal"])
    ap.add_argument("--units", type=int, default=1, help="units in a new building (new_principal only)")
    ap.add_argument("--utility-run-ft", type=float, default=None, help="house-to-ADU utility run, ft")
    ap.add_argument("--island", action="store_true")
    ap.add_argument("--island-septic", action="store_true")
    ap.add_argument("--island-well", action="store_true")
    ap.add_argument("--historic", action="store_true")
    ap.add_argument("--flood-zone-build", action="store_true")
    ap.add_argument("--rules-note", action="append", default=[], help="rule note to attach to every scenario (repeatable)")
    ap.add_argument("--assumptions", default=None, help="path to cost_assumptions.yaml")
    a = ap.parse_args(argv)

    inp = CostInputs(
        adu_sqft=a.sqft, bedrooms=a.bedrooms, build_type=a.build_type, foundation=a.foundation,
        depth_to_bedrock_in=a.depth_to_bedrock_in, crane_ok=a.crane_ok,
        side_yard_clearance_ft=a.side_yard_clearance_ft, stories=a.stories,
        sprinkler_required=a.sprinkler_required, financing=a.financing,
        main_house_bedrooms=a.main_house_bedrooms, main_house_rent=a.main_house_rent,
        project_type=a.project_type, units=a.units, utility_run_ft=a.utility_run_ft, island=a.island,
        island_septic=a.island_septic, island_well=a.island_well, historic=a.historic,
        flood_zone_build=a.flood_zone_build,
    )
    out = run(inp, assumptions=load_assumptions(a.assumptions), rules_notes=a.rules_note)
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
