#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Count what one record reads on a scratch git board of 60 tasks, since a count holds under any load. Print `ok <case>` or `fail <case>: <detail>` per case, then
`PASS` or `FAIL`, and exit 1 on any failure:
- `decide`, `hold`, `comment`: each reads the parts of a task it does not touch at most twice, once on the board before its record and once on the board after it;
- `staged`: inside one change, the parent of a part is read right after each staged file: one filed, moved to another task, dropped by an edit, and a new task's own part,
  also when the parents were read just before it;
- `kept`: inside a change that staged nothing, and between two of its files, the parents are derived once however often they are asked;
- `undone`: a change that raises after it staged a body leaves the parents as they were, and the next change does not see its files;
- `after`: once a change landed, its parents are read, in this process and after another process's write.

usage: replay-board-cost.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

USE = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "use-board.py"
TASKS = 60
PARTS = 'text = lambda *parts: "Probe.\\n\\n## Definition of done\\n\\n" + "".join(f"{n}. [task] #{part} a part\\n" for n, part in enumerate(parts, 1))\n'
SEED = "import board, json, shell\n" + PARTS + f"""
def seed():
    for number in range(1, {TASKS + 1}):
        board.STORE.stage(f"{{number}}/body.md", text(2, 3) if number == 1 else text(4) if number == 2 else f"Probe task {{number}}.\\n")
        board.save(number, title=f"Probe {{number}}", labels=[], state="open", createdAt=shell.stamp(), closedAt=None, depends=[])
board.STORE.write(seed)
print("null")"""
# runs the script its arguments name, counting how often the parts of the last task's body are read, and appends the count to the file named first
COUNTED = f"""import atexit, runpy, sys, model
read, count = model.parts, [0]
def parts(text):
    count[0] += text == "Probe task {TASKS}.\\n"
    return read(text)
model.parts = parts
log = sys.argv[1]
atexit.register(lambda: open(log, "w").write(str(count[0])))
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")"""
INSIDE = "import board, json, model\n" + PARTS + """
seen, read, count = {}, model.parts, [0]
def parts(body):
    count[0] += body == "Probe task 60.\\n"
    return read(body)
model.parts = parts
stage = board.STORE.stage
def parents(*numbers):
    return [board.parent_of(number) for number in numbers]
def change():
    seen["before"] = parents(2, 4, 5)
    count[0] = 0
    parents(2, 4, 5)
    seen["idle"] = count[0]
    stage("1/body.md", text(2, 3, 5))
    seen["filed"] = parents(2, 3, 5)
    count[0] = 0
    parents(2, 4, 5)
    seen["between"] = count[0]
    stage("1/body.md", text(2, 3))
    stage("6/body.md", text(5))
    seen["moved"] = parents(3, 5)
    stage("1/body.md", text(2))
    seen["dropped"] = parents(2, 3)
    stage("61/body.md", text(7))
    board.save(61, title="New", labels=[], state="open", createdAt=board.shell.stamp(), closedAt=None, depends=[])
    seen["new"] = parents(7, 5)
def broken():
    parents(8)
    stage("9/body.md", text(8))
    seen["broken"] = parents(8)
    raise ValueError
parents(1)
try:
    board.STORE.write(broken)
except ValueError:
    pass
seen["undone"] = parents(8, 2)
board.STORE.write(lambda: seen.update(next=parents(8, 2)))
board.STORE.write(change)
seen["after"] = parents(2, 3, 4, 5, 7)
print(json.dumps(seen))"""
OUTSIDE = "import board, json, os, subprocess, sys\n" + PARTS + """
if len(sys.argv) > 1:
    board.STORE.write(lambda: board.STORE.stage("10/body.md", text(11)))
    print("null")
else:
    before = board.parent_of(11)
    subprocess.run([sys.executable, "-c", sys.orig_argv[2], "other"], check=True, capture_output=True)
    print(json.dumps([before, board.parent_of(11)]))"""


def main(args):
    if args:
        shell.refuse(__doc__, f"replay-board-cost.py: unexpected argument {args[0]}")
    with replay_probe.scratch("board-cost-") as work:
        return replay(replay_probe.Sandbox(work))


def replay(box):
    cases = replay_probe.Cases()
    box.evaluate(SEED)
    log, library = box.work / "count.txt", pathlib.Path(__file__).resolve().parents[3] / "lib"
    for verb, words in (("decide", ("4", "--decision", "use the first probe", "--holders", "probe-worker")), ("hold", ("4", "--holders", "probe-worker")),
                        ("comment", ("4", "--reported", "the probe ran"))):
        done = box.run([sys.executable, "-c", COUNTED, log, USE, verb, *words], claude=["--name", "probe-manager"], PYTHONPATH=library)
        count = int(log.read_text()) if log.exists() else None
        cases.step(verb, done.returncode == 0 and "#comment-" in done.stdout and count is not None and count <= 2, (count, done.stdout, done.stderr))
        log.unlink(missing_ok=True)
    seen = box.evaluate(INSIDE)
    cases.step("staged", [seen[name] for name in ("before", "filed", "moved", "dropped", "new")] == [[1, 2, None], [1, 1, 1], [1, 6], [1, None], [61, 6]], seen)
    cases.step("kept", (seen["idle"], seen["between"]) == (0, 0), seen)
    cases.step("undone", (seen["broken"], seen["undone"], seen["next"]) == ([9], [None, 1], [None, 1]), seen)
    outside = box.evaluate(OUTSIDE)
    cases.step("after", seen["after"] == [1, None, 2, 6, 61] and outside == [None, 10], (seen["after"], outside))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
