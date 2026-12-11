#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that `use-landing.py remove` never deletes the folder its caller stands in, in a scratch repository with no remote, and print `ok <case>` or `fail <case>: <what it saw>`
per case, then `PASS remove from inside` or `FAIL remove from inside`; exit 1 on any failure:
- `inside`: called from inside the worktree it removes, it removes nothing, exits 2 and prints a call that starts with `cd ~`, names the main checkout by `--repository`
  and the script by its path;
- `printed-call`: that printed call, run from the worktree, removes the worktree;
- `subfolder`: called from a folder under the worktree, it removes nothing and exits 2;
- `linked`: called from inside the worktree with `--repository` a symbolic link to the main checkout, it removes nothing and exits 2;
- `live`: called while the worktree's session lives, it removes nothing and exits 2;
- `outside`: called from the main checkout, it removes the worktree, and abandons the open change on the branch it deletes;
- `close-first`: a worker closing itself from its worktree by `use-session.py close <name> --remove-worktree`, its branch holding an unmerged commit, is closed,
  then its worktree removed and the branch kept, the close's line before the removal's in the log the detached close writes, and the task it held names it no more;
- `close-timeout`: a close of a session still at work when its wait ends exits 1 and leaves the task it holds naming it.

usage: replay-remove-from-inside.py"""
import json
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
    log = box.repository / ".teamwork" / "close-session" / "closed.log"
    end = time.monotonic() + 40
    while (tree.exists() or "kept" not in (log.read_text() if log.exists() else "")) and time.monotonic() < end:  # the detached close runs on after the call
        time.sleep(0.2)
    text = log.read_text() if log.exists() else ""
    closed, kept = text.find("probe-closing-worker exited"), text.find("branch probe-closing-worker kept")
    live = [each["name"] for each in box.herdr_state()["agents"]]
    held = box.python(board, "read", task).stdout
    cases.step("close-first", closing.returncode == 0 and not live and not tree.exists() and 0 <= closed < kept and box.git("branch", "--list", "probe-closing-worker").strip()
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
        changes = box.repository / ".teamwork" / "changes"  # a second change, merged at the tip by hand, so remove deletes the branch the first is open on
        (changes / "2.json").write_text(json.dumps({**json.loads((changes / "1.json").read_text()), "number": 2, "state": "CLOSED", "mergedAt": "2026-12-11T00:00:00Z",
                                                    "headRefOid": box.git("rev-parse", "probe-other-worker").strip()}))
        outside = box.python(SCRIPTS / "use-landing.py", "remove", "probe-other-worker", cwd=box.repository)
        record = (box.repository / ".teamwork" / "changes" / "1.json").read_text()
        cases.step("outside", outside.returncode == 0 and not tree.exists() and '"CLOSED"' in record, [filed.stderr, outside.returncode, outside.stdout, outside.stderr, record])
        close_timeout(cases, box)
        close_first(cases, box)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
