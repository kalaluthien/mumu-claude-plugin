#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that `use-landing.py remove` never deletes the folder its caller stands in, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-remove-from-inside.py

- `inside`: from inside the worktree it removes nothing, exits 2 and prints the call that would
- `printed-call`: that call, run from the worktree, removes it
- `subfolder`, `linked`: so it is from a folder below, and with `--repository` a symbolic link
- `live`: nor does it remove the worktree of a live session
- `outside`: from the main checkout it removes the worktree and abandons the open change on its branch
- `close-first`: a worker that closes itself with `--remove-worktree` is closed first; its unmerged branch and worktree stay, and its task names it no more
- `close-timeout`: a close whose wait ends exits 1 and leaves the task's holder"""
import pathlib
import shlex
import sys
import time

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = SKILL / "scripts"


def worktree(box, name="probe-worker"):
    return pathlib.Path(box.python(SCRIPTS / "use-landing.py", "add", name, "main").stdout.strip())


def close_timeout(cases, box):
    box.herdr([replay_probe.agent("probe-busy-worker", 2, "working")])
    board = SCRIPTS / "use-board.py"
    task = box.python(board, "file", "--title", "Probe a busy task", "--body", replay_probe.write_text(box.work, "busy.md", replay_probe.BODY)).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
    box.python(board, "hold", task, "--holders", "probe-busy-worker")
    closing = box.python(SCRIPTS / "use-session.py", "close", "probe-busy-worker", check=False, TEAMWORK_CLOSE_SESSION_TIMEOUT="1")
    held = box.python(board, "read", task).stdout
    cases.step("close-timeout", closing.returncode == 1 and "\nholders: probe-busy-worker\n" in held, [closing.returncode, closing.stderr, held[:300]])


def close_first(cases, box):
    box.herdr([replay_probe.agent("probe-closing-worker", 2)])
    tree = worktree(box, "probe-closing-worker")
    replay_probe.write_text(tree, "work.txt", "unmerged\n")
    box.git("add", "work.txt", cwd=tree)
    box.git("commit", "-qm", "unmerged work", cwd=tree)
    board = SCRIPTS / "use-board.py"
    task = box.python(board, "file", "--title", "Probe a held task", "--body", replay_probe.write_text(box.work, "task.md", replay_probe.BODY)).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
    box.python(board, "hold", task, "--holders", "probe-closing-worker")
    closing = box.python(SCRIPTS / "use-session.py", "close", "probe-closing-worker", "--remove-worktree", pane="w1:p2", cwd=tree, TEAMWORK_CLOSE_SESSION_TIMEOUT="20")
    log = box.repository / ".git" / "teamwork" / "close-session" / "closed.log"
    end = time.monotonic() + 120
    while "kept" not in (log.read_text() if log.exists() else "") and time.monotonic() < end:  # the detached close runs on after the call
        time.sleep(0.2)
    text = log.read_text() if log.exists() else ""
    closed, kept = text.find("probe-closing-worker exited"), text.find("branch probe-closing-worker kept")
    live = [each["name"] for each in box.herdr_state()["agents"]]
    held = box.python(board, "read", task).stdout
    cases.step("close-first", closing.returncode == 0 and not live and tree.exists() and 0 <= closed < kept and box.git("branch", "--list", "probe-closing-worker").strip()
               and "\nholders: \n" in held, [closing.returncode, closing.stdout, closing.stderr, live, tree.exists(), text, held])


def main(args):
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    cases = replay_probe.Cases("remove from inside")
    with replay_probe.scratch("remove-from-inside-") as work:
        box = replay_probe.Sandbox(work)
        tree = worktree(box)
        inside = box.python(SCRIPTS / "use-landing.py", "remove", "probe-worker", cwd=tree)
        main_checkout = box.repository.resolve()
        cases.step("inside", inside.returncode == 2 and tree.is_dir() and 'cd ~ && ' in inside.stderr
                   and f"--repository {main_checkout}" in inside.stderr and "use-landing.py --repository" in inside.stderr, [inside.returncode, inside.stderr])
        call = inside.stderr.split("Run: ", 1)[-1].strip()
        # the stand-in shell is at $HOME of the sandbox, which is where the printed call moves to
        ran = replay_probe.sh("sh", "-c", call, cwd=tree, environment={**box.environment}, check=False)
        cases.step("printed-call", ran.returncode == 0 and not tree.exists(), [ran.returncode, ran.stdout, ran.stderr, shlex.quote(call)])
        tree = worktree(box, "probe-sub-worker")
        (tree / "sub").mkdir()
        sub = box.python(SCRIPTS / "use-landing.py", "remove", "probe-sub-worker", cwd=tree / "sub", check=False)
        cases.step("subfolder", sub.returncode == 2 and tree.is_dir(), [sub.returncode, sub.stderr])
        link = work / "linked-checkout"
        link.symlink_to(box.repository)
        linked = box.python(SCRIPTS / "use-landing.py", "remove", "probe-sub-worker", "--repository", link, cwd=tree, check=False)
        cases.step("linked", linked.returncode == 2 and tree.is_dir(), [linked.returncode, linked.stderr])
        box.python(SCRIPTS / "use-landing.py", "remove", "probe-sub-worker", cwd=box.repository)
        tree = worktree(box, "probe-other-worker")
        box.herdr([replay_probe.agent("probe-other-worker", 2)])
        live = box.python(SCRIPTS / "use-landing.py", "remove", "probe-other-worker", cwd=box.repository, check=False)
        cases.step("live", live.returncode == 2 and tree.is_dir(), [live.returncode, live.stderr])
        box.herdr([])
        filed = box.python(SCRIPTS / "use-landing.py", "change", "probe-other-worker", "Probe change", replay_probe.write_text(work, "body.md", "Probe.\n"), cwd=box.repository)
        # a second change, merged at the tip by hand, so remove deletes the branch the first is open on
        box.put_change(2, {**box.change(1), "number": 2, "state": "CLOSED", "mergedAt": "2026-12-11T00:00:00Z", "headRefOid": box.git("rev-parse", "probe-other-worker").strip()})
        outside = box.python(SCRIPTS / "use-landing.py", "remove", "probe-other-worker", cwd=box.repository)
        record = box.change(1)
        cases.step("outside", outside.returncode == 0 and not tree.exists() and record["state"] == "CLOSED", [filed.stderr, outside.returncode, outside.stdout, outside.stderr, record])
        close_timeout(cases, box)
        close_first(cases, box)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
