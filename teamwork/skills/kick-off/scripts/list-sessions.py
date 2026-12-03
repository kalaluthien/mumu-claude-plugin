#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print one line per named live agent: name, pane id, workspace id, status; an unnamed session has no name key, so it is skipped.
`--me` prints only this session's name, or nothing outside a named session and for a name that ends in no role.

usage: list-sessions.py
       list-sessions.py --me"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import session  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args not in ([], ["--me"]):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args[1:] if args[0] == "--me" else [argument for argument in args if argument != "--me"]))
    listed, me = session.own()
    if args == ["--me"]:
        return print(me.get("name", "")) if me.get("name") else None
    for agent in listed:
        if agent.get("name"):
            print(agent["name"], agent.get("pane_id", "-"), agent.get("workspace_id", "-"), agent.get("agent_status", "-"))
    if not listed:
        print(f"list-sessions.py: {session.EMPTY}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
