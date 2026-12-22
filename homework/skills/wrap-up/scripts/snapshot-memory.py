#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Record the auto-memory home as a commit of its history, so a lesson a session or a dream changes can be read and put back.

usage: snapshot-memory.py <config> <message> [<folder>]

The history is the bare git directory beside the home, `<home>.git`, where <home> is <folder>, else the `autoMemoryDirectory` of <config>'s `settings.json`.
It prints `snapshot <commit> <message>` for a changed home and `snapshot unchanged <commit>` for one that matches the last commit, and exits 0.
It prints `snapshot refused: <reason>` and exits 1 for an empty home, a repository inside the home, a surrounding repository that does not ignore `<home>.git`, or a failed git command or file write;
an unset `autoMemoryDirectory` exits 1 with the setting's name on stderr."""
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import memory_history  # noqa: E402
import memory_home  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) not in (2, 3) or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    config, message = args[:2]
    try:
        home = args[2] if len(args) == 3 else memory_home.require(config)
        commit, made = memory_history.snapshot(home, message)
        print(f"snapshot {commit[:10]} {message}" if made else f"snapshot unchanged {commit[:10]}")
    except (memory_history.Refused, OSError, subprocess.SubprocessError) as refusal:
        print(f"snapshot refused: {refusal}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
