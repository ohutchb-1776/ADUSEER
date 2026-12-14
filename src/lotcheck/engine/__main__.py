"""`python -m lotcheck.engine export ...` is an alias for `python -m lotcheck.export ...` (spec §3.2)."""

import sys

from lotcheck.export.__main__ import main

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "export":
        args = args[1:]
    sys.exit(main(args))
