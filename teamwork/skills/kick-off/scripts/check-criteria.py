#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print each criterion of a task body's Definition of done whose form a judge would send back, or run-criteria.py cannot read, one line per criterion,
`<position>: <defects>`, and exit 1; a body with none prints nothing and exits 0.

usage: check-criteria.py <task> [--repository <folder>]
usage: check-criteria.py [--task <task>] <body-file | -> [--title <title>] [--repository <folder>]
usage: check-criteria.py --title <title>
usage: check-criteria.py --reason <what changed>

`--repository` names the checkout, main or worktree, whose board a task is read from, with no `cd`; a body-file path is read from that folder. A task is its number, `#n` or url; given alone it is read from the board, body and number. A word that names no file and no task
on the board prints one line saying which, exit 1.

It reads the form only, never running a command, since whether a check passes on the base stays the judge's to find.
After the lines it prints, once per defect named, what the defect means and how to fix it.

A body must hold at most 5 criteria, `[task]` parts
not counted, each `[check]` a scenario that prints `PASS`, on base `FAIL`, none running `check-repository.py`, and none only a text scan, such as a grep, an
`awk` or inline code that reads a file and runs nothing, and a check that starts a live session (`claude -p`) must run it as its
first pipe stage and say `watches: <path>...`, so run-criteria.py can replay its transcript.

`--title` and `--reason` print a `write: <defect>` line for each defect `use-board.py file` or `title` would refuse in the title, or `edit` in its `--reason`
line, and exit 1; a text they accept prints nothing and exits 0. `--title` beside a body lints both in one run, as a `file` of the two would.

It also prints a `write: <defect>` line for each defect `use-board.py file` would refuse in the body, its summary line, headings and criterion names
included, and exits 1; `edit` refuses only the defects the stored body did not already hold, so a `write:` line it keeps is no refusal of an edit.
`file` and `edit` also refuse each line this lint prints on the new body, by the same `criteria_check.body_refusals`, but post one whose only defect is `no covers`, with its advice on stderr.

A body that holds a `## Goal` must also have in it a `Path:` line
naming the flow of the changed part, as protocol.md's **Scope the path** defines it; the lint prints it as `goal: <defects>`. A body with no Goal, such as a root, is not checked.

A task numbered at or above `criteria_check.COVERS_CUT_OFF`, or one given with no `--task`, must also name in each `[check]` and `[score]` the parts it checks by a `covers:` clause
of backticked parts, as `run-criteria.py --since` reads it; the lint prints `no covers` for one that names none, a warning that alone exits 0, since
`file` and `edit` post such a body and print the advice on stderr."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import board  # noqa: E402
import board_refs  # noqa: E402
import criteria_check  # noqa: E402
import data_folder  # noqa: E402
import task_state  # noqa: E402
import usage_parser  # noqa: E402

def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    title = None
    at = args.index("--title") if "--title" in args[:-1] else None
    # a title beside a body is linted with it, as `use-board.py file` writes both; beside a second text it is refused, never dropped unread, and a
    # title first takes only a body file after it, since a word there that is none is a stray argument, not a task to read
    rest = args[:at] + args[at + 2:] if at is not None else []
    if at is not None and len(args) > 2 and not {"--title", "--reason"} & set(rest) and (at or rest[-1] == "-" or pathlib.Path(rest[-1]).is_file()):
        title, args = args[at + 1], rest
    if len(args) == 2 and args[0] in ("--title", "--reason"):
        written = task_state.defects("title" if args[0] == "--title" else "reason", args[1])
        for found in written:
            print(f"write: {found}")
        return 1 if written else 0
    task = None
    if len(args) == 3 and args[0] == "--task" and not args[1].startswith("-"):
        try:
            task, args = board_refs.TaskRef.parse(args[1]).number, args[2:]
        except board_refs.Refused as e:
            sys.exit(f"check-criteria: --task wants a task's number or url, and {args[1]} {e}")
    if args[:1] in (["--title"], ["--reason"]):
        usage_parser.refuse_call(__doc__, f"{args[0]}: wants its text" if len(args) == 1 else usage_parser.misfit(args[2:]))
    if len(args) != 1 or args[0].startswith("-") and args[0] != "-":
        usage_parser.refuse_call(__doc__, "--task: takes <task> <body-file>" if args[:1] == ["--task"] and not any(argument.startswith("--") for argument in args[1:]) else usage_parser.misfit(args, "body-file", known=("-", "--task")))
    source = args[0]
    if source == "-":
        body = sys.stdin.read()
    elif len(source) < 1024 and "\n" not in source and pathlib.Path(source).is_file():
        try:
            body = pathlib.Path(source).read_text()
        except (OSError, UnicodeDecodeError) as e:
            sys.exit(f"check-criteria: could not read {source}: {e}")
    elif task is None:
        try:
            task = board_refs.TaskRef.parse(source).number
        except board_refs.Refused as e:
            sys.exit(f"check-criteria: {source} is no file here, and {e}")
        try:
            found = board.fresh(task, comments=False)
        except LookupError as e:
            sys.exit(f"check-criteria: {e}")
        body = found["body"] if found else sys.exit(f"check-criteria: the board holds no task #{task}")
    else:
        sys.exit(f"check-criteria: {source} is no file here")
    flagged = [(position, found) for position, _, found in criteria_check.lint(body, task)]
    # `file` and `edit` refuse a body that breaks the Plain words caps, so a lint that passes it would only move the refusal to the write
    written = task_state.defects("file", body) + (task_state.defects("title", title) if title is not None else [])
    for position, found in flagged:
        print(f"{position}: {', '.join(found)}")
    for name in dict.fromkeys(defect for _, found in flagged for defect in found):
        print(f"- {name}: {criteria_check.FIX[name.split(' by ')[0]]}")
    for found in written:
        print(f"write: {found}")
    if written:
        print("- write: `use-board.py file` would refuse this body or title, and `edit` would refuse each defect the stored body does not already hold; fix the line it names")
    return 1 if written or any(set(found) - criteria_check.WARNINGS for _, found in flagged) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
