#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `route-event.py rows <project> --json --pane` on a sandbox board with a held task at the repository root and one in `sub/`: the root
project's pane lists and counts both, each with its worker; the `sub` project's pane lists and counts its own task alone.
Prints `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS pane scope` or `FAIL pane scope`; exit 1 on any failure.

usage: replay-pane-scope.py"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
LISTER = ROOT / "hooks" / "route-event.py"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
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

        def pane(project):
            run = sandbox.python(LISTER, "rows", project, "--json", "--pane", "--width", "88", pane="w1:p1")
            if run.returncode:
                return [run.stderr]
            listed = json.loads(run.stdout)
            return [" ".join("".join(text for text, _ in line).split()) for line in listed["counts"] + [line for row in listed["rows"] for line in row["lines"]]]

        root, folder = (f"● #{number} {title} {worker} working" for number, title, worker in
                        zip(numbers, ("Probe at the root", "Probe in the folder"), ("a-worker", "b-worker")))
        shown = pane("top")
        cases.step("root-lists-all", shown[:1] == ["● 2 held"] and sorted(shown[1:]) == [root, folder], f"rows {shown}")
        shown = pane("sub")
        cases.step("folder-keeps-view", shown == ["● 1 held", folder], f"rows {shown}")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
