#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print the folder a manager's root tasks are filed in, `--scope`'s value: the top-level folder named like the project in the manager's name, else an empty line for the repository root.
A name that is no `<project>-manager` name, or whose project is not lowercase words joined by `-` and at most 22 characters, gets exit 2, so a wrong folder is never printed.

usage: print-scope-folder.py <manager-name> [--repository <folder>]
       print-scope-folder.py --me [--repository <folder>]"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[5] / "lib"))
import board_scope  # noqa: E402
import data_folder  # noqa: E402
import session  # noqa: E402
import team_names  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    if len(args) != 1:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "manager-name", known=("--me",)))
    name = session.own_name() or "" if args == ["--me"] else args[0]
    project = team_names.project(name)
    if team_names.role(name) != "manager" or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", project) or len(project) > 22:
        usage_parser.refuse_call(__doc__, "--me: this session has no manager name" if args == ["--me"] else f"<manager-name> {name or repr(name)}: is no manager name")
    try:
        print(board_scope.folder_of(project))
    except LookupError as e:
        print(f"print-scope-folder: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
