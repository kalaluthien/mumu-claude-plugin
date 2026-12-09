#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print the one check strategy playbook for the change at the head, by the routing table of references/check.md.

usage: pick-check-strategy.py [--ref <base>] [--refactor] [<file>...]

Lists the files the head changes against the merge base with <base> (default `main`), committed or not, with each <file> the task
will change, named before building when nothing has changed yet, and picks the table's first row one of whose patterns matches one of
them, `--refactor` matching when given, `none` when no file is changed or named, and `#!` a file with no suffix that starts with `#!` or has
its executable bit, as a script such as `tools/rmctl/rmctl` is. Prints the playbook's path, the `Strategy:` line
naming it from the references folder, for the change's body and the `judge` brief, and the judge's tier the playbook names, the one it
names for a small change when the change adds and removes fewer lines than the playbook says and no <file> is named, then exits 0;
exits 1 naming the cause when git cannot read the change or the table names no row that fits.
Standard library only, Python 3.14."""

import fnmatch
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import tool_call  # noqa: E402
import usage_parser  # noqa: E402

REFERENCES = pathlib.Path(__file__).resolve().parents[1] / "references"
ROW = re.compile(r"^\| [^|]+ \| (?P<patterns>[^|]+) \| \[[^]]+\]\((?P<playbook>[^)]+)\) \|$")
TIER = re.compile(r"\*\*Judge tier\*\*: (?P<tier>[^;\n]+?)(?:; under (?P<lines>\d+) changed lines, (?P<small>[^\n]+?))?\.?$", re.M)


def changed(base):
    """(the files, the count of lines added and removed) of the head against the merge base with BASE, committed or not, a moved file under both its names; a binary
    or unreadable file counts as too many lines to be small, and an untracked entry that is no file, such as a nested repository or a broken link, as none."""
    merge_base = tool_call.run(["git", "merge-base", base, "HEAD"], capture_output=True, text=True)
    if merge_base.returncode:
        sys.exit(f"pick-check-strategy: git found no merge base of {base} and the head: {merge_base.stderr.strip()}")
    listed = tool_call.run(["git", "-c", "core.quotepath=false", "diff", "--numstat", "--no-renames", merge_base.stdout.strip()], capture_output=True, text=True)
    untracked = tool_call.run(["git", "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True)
    files, lines = [], 0
    for added, removed, file in (line.split("\t", 2) for line in listed.stdout.splitlines()):
        files.append(file)
        lines += math.inf if added == "-" else int(added) + int(removed)
    for file in untracked.stdout.splitlines():
        files.append(file)
        path = pathlib.Path(file)
        try:  # git lists a nested repository as its folder
            lines += len(path.read_bytes().splitlines()) if path.is_file() else 0
        except OSError:
            lines = math.inf
    return files, lines


def script(file):
    """Whether FILE, with no suffix, is a script by its first two bytes or its executable bit; a file not yet written is none."""
    path = pathlib.Path(file)
    try:
        return not path.suffix and path.is_file() and (path.stat().st_mode & 0o111 != 0 or path.open("rb").read(2) == b"#!")
    except OSError:
        return False


def pick(files, refactor):
    for line in (REFERENCES / "check.md").read_text().splitlines():
        match = ROW.match(line)
        if not match:
            continue
        patterns = re.findall(r"`([^`]+)`", match["patterns"])
        fits = (refactor if patterns == ["--refactor"] else not files if match["patterns"].strip() == "none"
                else any(script(file) if pattern == "#!" else fnmatch.fnmatch(file, pattern) for file in files for pattern in patterns))
        if fits:
            return match["playbook"]
    sys.exit("pick-check-strategy: no row of references/check.md fits this change, so the table lacks a case")


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    refactor = "--refactor" in args
    words = [arg for arg in args if arg != "--refactor"]
    base = "main"
    if words[:1] == ["--ref"]:
        base = "".join(words[1:2]) or "-"
        words = words[2:]
    if any(word.startswith("-") for word in [base, *words]):
        usage_parser.refuse_call(__doc__, f"--ref {''.join(args[args.index('--ref') + 1:][:1])}: wants a base" if base.startswith("-") else f"unknown option {next(word for word in words if word.startswith('-'))}")
    files, lines = changed(base)
    playbook = pick(files + words, refactor)
    path = REFERENCES / playbook
    tier = TIER.search(path.read_text())  # every playbook names its judge's tier, as the strategy replay checks
    small = tier["small"] and not words and lines < int(tier["lines"])
    print(f"playbook: {path}\nStrategy: {playbook}.\n"
          f"Open only this playbook; put the `Strategy:` line in the change's body and in the `judge` brief, and start the judge at {tier['small'] if small else tier['tier']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
