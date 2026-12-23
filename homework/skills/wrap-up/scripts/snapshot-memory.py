#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Record a memory folder as a commit of its history, so a lesson a session or a dream changes can be read and put back.

usage: snapshot-memory.py <message> [<folder>]   the folder `autoMemoryDirectory` of the settings names by default

The history is the bare git directory `<folder>.git` beside the folder. Prints `snapshot <commit> <message>`, or `snapshot unchanged <commit>`;
or `snapshot refused: <reason>`, and exits 1."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import memory_history  # noqa: E402
import memory_home  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) not in (1, 2) or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    message, folder = args[0], args[1] if len(args) == 2 else memory_home.home()
    try:
        if not folder:
            raise memory_history.Refused('no folder is named: add {"autoMemoryDirectory": "~/.claude/memory"} to the settings, or name one')
        commit, made = memory_history.snapshot(folder, message)
    except (memory_history.Refused, OSError) as refusal:
        print(f"snapshot refused: {refusal}")
        return 1
    print(f"snapshot {commit[:10]} {message}" if made else f"snapshot unchanged {commit[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
