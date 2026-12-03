#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print whether Remote Control is active in this session, and so whether a push (`notify`) reaches the owner away.

usage: print-remote-control.py"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[6] / "lib"))
import remote_control  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    if remote_control.active(os.environ.get("CLAUDE_CODE_SESSION_ID")):
        print("active: Remote Control is on in this session; send a `notify` push where a step says to.")
    else:
        print("inactive: Remote Control is off in this session; send no push, and keep the step in your tab.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
