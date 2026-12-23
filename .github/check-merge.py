#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the repository's whole check on a merged tree, which a landing onto a base that moved since a judge first read the change asks for before it pushes.

usage: check-merge.py <base-rev> <merge-rev> [<runner>...]

Runs `.github/check-repository.py` on the worktree of the merge that holds this script, and passes on what it prints and its exit code: 0 when the merged
tree passes, else 1 with one failure per line. With runners, each as a `fixture` line of that check names it, it runs only these, as `check-repository.py --only`
does, so a landing learns whether a runner that failed on a merge fails on the base too. Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) < 2 or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    # the revisions name what the landing merged; the worktree it runs in already holds the merge, so the check reads the files
    return subprocess.run([sys.executable, str(HERE / "check-repository.py"), *(["--only", *args[2:]] if args[2:] else []), str(HERE.parent)]).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
