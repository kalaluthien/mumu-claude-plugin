#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Say when a landing onto a base that moved needs the repository's whole check, and run that check on the merged tree.

usage: check-merge.py --when <fork-rev> <base-rev> <merge-rev>   (the landing asks this first)
usage: check-merge.py <base-rev> <merge-rev> [<runner>...]

With `--when` it prints `first`, to check before the landing, when the merge and the base's move since `<fork-rev>`, the base a judge first read, change one
file, by its old name too after a rename, and else `behind`, to land and check after it; a manifest whose `version` alone moved counts as unchanged.

Runs `.github/check-repository.py` on the worktree of the merge that holds this script, and passes on what it prints and its exit code: 0 when the merged
tree passes, else 1 with one failure per line. With runners, each as a `fixture` line of that check names it, it runs only these, as `check-repository.py --only`
does, so a landing learns whether a runner that failed on a merge fails on the base too. Standard library only, Python 3.14."""

import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def git(*argv):
    # a file name is any bytes; a git that fails ends this by an error, which has the landing checked first
    return subprocess.run(["git", *argv], capture_output=True, text=True, errors="surrogateescape", check=True).stdout


def changed(before, after):
    """The files that differ between two revisions, but a manifest whose `version` alone does."""
    def bare(rev, file):
        return {**json.loads(git("show", f"{rev}:{file}")), "version": None}

    def version_only(file):
        try:
            return file.endswith(".claude-plugin/plugin.json") and bare(before, file) == bare(after, file)
        except (subprocess.CalledProcessError, ValueError, TypeError):  # one side holds none, or no manifest
            return False
    return {file for file in git("diff", "--name-only", "--no-renames", "-z", before, after).split("\0") if file and not version_only(file)}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args[:1] == ["--when"] and len(args) == 4:
        fork, base, merge = args[1:]
        print("first" if changed(fork, base) & changed(base, merge) else "behind")
        return 0
    if len(args) < 2 or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    # the revisions name what the landing merged; the worktree it runs in already holds the merge, so the check reads the files
    return subprocess.run([sys.executable, str(HERE / "check-repository.py"), *(["--only", *args[2:]] if args[2:] else []), str(HERE.parent)]).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
