#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `list-task-board.py <project> --json --pane` on a sandbox board with a held task at the repository root and one in `sub/`: the root
project's pane lists both, the second titled with its folder, and counts and names both holders; the `sub` project's pane lists its own task
alone with no folder after its title. A part three deep in a nested folder, drawn narrow, names its whole folder before the parent it names. Prints `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS pane scope` or `FAIL pane scope`; exit 1 on any failure.

usage: replay-pane-scope.py"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
LISTER = ROOT / "hooks" / "list-task-board.py"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    cases = replay_probe.Cases("pane scope")
    with replay_probe.scratch("pane-scope-") as work:
        agents = [replay_probe.agent("top-manager", 1, "working"), replay_probe.agent("a-worker", 2, "working"), replay_probe.agent("b-worker", 3, "working")]
        sandbox = replay_probe.Sandbox(work, agents)
        (sandbox.repository / "sub").mkdir()
        body = replay_probe.write_text(work, "body.md", "Probe the pane.\n")
        numbers = []
        for title, folder, holder in (("Probe at the root", "", "a-worker"), ("Probe in the folder", "sub", "b-worker")):
            filed = sandbox.python(USE_BOARD, "file", "--title", title, "--body", body, "--scope", folder, pane="w1:p1")
            numbers.append(filed.stdout.strip().rsplit("/", 1)[-1])
            sandbox.python(USE_BOARD, "hold", numbers[-1], "--holders", holder, pane="w1:p1")

        def pane(project, width=88):
            run = sandbox.python(LISTER, project, "--json", "--pane", "--width", str(width), pane="w1:p1")
            if run.returncode:
                return [], [], run.stderr
            listed = json.loads(run.stdout)
            return [" ".join(row["lines"]["title"]) for row in listed["rows"]], [line["line"] for line in listed["summary"]], ""

        def named(titles):
            return sorted(title.split(" ", 1)[1] for title in titles)

        titles, summary, error = pane("top")
        said = "\n".join(summary)
        cases.step("root-lists-all", named(titles) == [f"#{numbers[0]} Probe at the root", f"#{numbers[1]} Probe in the folder · sub"], f"rows {titles} {error}")
        cases.step("root-counts-all", summary[:1] == ["2 open · 0 wait on the owner · 0 blocked"] and "a-worker" in said and "b-worker" in said, f"summary {summary} {error}")
        titles, summary, error = pane("sub")
        cases.step("folder-keeps-view", named(titles) == [f"#{numbers[1]} Probe in the folder"] and summary[:1] == ["1 open · 0 wait on the owner · 0 blocked"],
                   f"rows {titles} summary {summary} {error}")
        (sandbox.repository / "sub" / "deep").mkdir()
        deep = []
        for title in ("Top", "Middle", "Leaf"):
            parent = ["--parent", deep[-1]] if deep else ["--scope", "sub/deep"]
            deep.append(sandbox.python(USE_BOARD, "file", "--title", title, "--body", body, *parent, pane="w1:p1").stdout.strip().rsplit("/", 1)[-1])
        titles, _, error = pane("top", 24)
        cases.step("deep-folder-whole", f"#{deep[2]} Leaf · sub/deep (in #{deep[1]})" in named(titles), f"rows {titles} {error}")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
