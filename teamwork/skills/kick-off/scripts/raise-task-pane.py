#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask this manager session's Tasks pane to open or come forward: the pane module watches its own session's Bash calls for this script's name.

usage: raise-task-pane.py

Prints what the call asks and exits 0; the pane opens, or closes and opens again to come forward, as the call ends. Standard library only, Python 3.14."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    print("raise-task-pane: the Tasks pane opens or comes forward as this call ends, in a manager session whose plugins are loaded")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
