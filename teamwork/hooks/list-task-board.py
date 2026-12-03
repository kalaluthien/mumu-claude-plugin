#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print the project's open tasks, for the root project every folder's, as the task pane draws them: each part under its parent by a guide, a row's title led by its state's mark,
its status (`holder wait-or-blocker n/m parts done`), then what the pane folds under it: open questions, decisions, next step, criteria, closed parts.

usage: list-task-board.py <project> [--json [--pane] [--width <n>] | --width <n> | --check] [--repository <folder>]
       list-task-board.py --nodes <file> [--json [--pane] [--width <n>] | --width <n> | --check]
`--json` prints the rows the pane draws, with `--pane` as `{shape, summary, rows}` behind the summary lines the pane draws above them, laid out for `--width` cells, else for a narrow docked pane; `--width` alone wraps the
text to that many cells; `--check` prints per width 24, 30, 40, 60 and 80 whether the rows fit; `--nodes` reads the board's
task nodes from a file instead of the board; `--repository` names the checkout, main or worktree, whose board is read, else the current folder's."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import board  # noqa: E402
import data_folder  # noqa: E402
import session  # noqa: E402
import board_rows  # noqa: E402
import board_summary  # noqa: E402
import task_board  # noqa: E402
import usage_parser  # noqa: E402

# the pane's row shape: raise it with the pane module's SHAPE when a field the pane reads changes, since a session keeps its pane module until
# /reload-plugins while this script runs fresh from the checkout, and the pane asks for a reload on a shape it does not know
SHAPE = 2


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    width = args[args.index("--width") + 1] if "--width" in args and args.index("--width") + 1 < len(args) else None
    # kept --nodes as a seam: the pane's replays feed task nodes from a file, not the board
    words = [word for word in args if word not in ("--json", "--pane", "--nodes", "--check", "--width", width)]
    if len(words) != 1 or words[0].startswith("-") or "--width" in args and not (width or "").isdigit():
        usage_parser.refuse_call(__doc__, "--width" + ("" if width is None else f" {width or repr(width)}") + ": wants a number" if "--width" in args and not (width or "").isdigit() else "--nodes: missing its file" if "--nodes" in args and not words else usage_parser.misfit(words, "project"))
    read = board.tree(None, json.loads(pathlib.Path(words[0]).read_text())) if "--nodes" in args else board.tree(words[0] if board.scoped(words[0]) else None)  # the root project's pane shows every folder's tasks
    if read is None:
        sys.exit("list-task-board: the git board read failed, so no board is shown")
    tree = task_board.board(read, None if "--nodes" in args else session.live_names())
    if "--json" in args:
        laid = int(width) if width else board_rows.PANE_WIDTH
        rows = [{**row, "lines": board_rows.heading(row, laid)} for row in board_rows.rows(tree, laid)]
        print(json.dumps({"shape": SHAPE, "summary": board_summary.summary(tree, laid), "rows": rows} if "--pane" in args else rows))
    elif "--check" in args:  # kept --check as a seam: the pane look replay prints it at each width
        print("\n".join(board_rows.check(tree)))
    else:
        print("\n".join(board_rows.lines(tree, width and int(width))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
