#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Close a change through use-landing.py in a scratch repository, as a worker named by the session that runs the close, and print `PASS` as the last line when every case holds, else `FAIL: <what differed>` per case and exit 1.

usage: replay-branch-owner.py
- plain: `fixes-worker` closes a change on its branch `fixes-worker`, unmerged, so the change is closed
- suffix-other: `fixes-worker` tries to close a change on `replay-fixes-worker`, a branch of another worker whose name ends in its name, so the change is refused and stays open
- unrelated: `fixes-worker` tries to close a change on `refactor-lead-worker`'s branch, so the change is refused and stays open
In each case a second change on the branch is refused while the first is open, a merge by a worker not owning the branch is refused before its verdict is read,
and `add` refuses a branch its name does not own, `w1-fixes-worker` for `fixes-worker`.
- handoff: a change citing `(task 1)` on `fixes-worker`'s branch passes the merge gate for `heir-worker`, which holds #1, and reaches the approval check,
  while `other-worker`, `stray-worker`, which holds only #2, which the change does not cite, and `teamwork-manager` are refused by the gate, and `teamwork-manager` files no change
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
LANDING = SCRIPTS / "use-landing.py"

# case name: (branch, the worker that closes, whether the close is allowed)
CASES = {
    "plain": ("fixes-worker", "fixes-worker", True),
    "suffix-other": ("replay-fixes-worker", "fixes-worker", False),
    "unrelated": ("refactor-lead-worker", "fixes-worker", False),
}


def script(sandbox, path, *argv, cwd=None, check=False, claude=None):
    done = sandbox.python(path, *argv, cwd=cwd, claude=claude)
    if check and done.returncode:
        raise RuntimeError(f"{pathlib.Path(path).name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
    return done


def change_state(sandbox):
    path = sandbox.repository / ".teamwork" / "changes" / "1.json"
    if not path.exists():
        return "missing"
    return "CLOSED" if '"state": "CLOSED"' in path.read_text() else "OPEN"


def run_case(work, branch, closer, allowed):
    sandbox = replay_probe.Sandbox(work, commit=False)
    replay_probe.write_text(sandbox.repository, "a.txt", "base\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "base")
    tree = pathlib.Path(script(sandbox, LANDING, "add", branch.rsplit("/", 1)[-1], "main", check=True).stdout.strip())
    if "/" in branch:
        sandbox.git("branch", "-m", branch, cwd=tree)
    replay_probe.write_text(tree, "b.txt", "work\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "work", cwd=tree)
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", branch, "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    second = script(sandbox, LANDING, "change", branch, "Probe change", sandbox.work / "body.md", cwd=tree)
    if second.returncode != 1 or "holds one open change" not in second.stderr:
        return f"a second change on {branch} exited {second.returncode}: {second.stderr}"
    merged = script(sandbox, LANDING, "merge", "1", "HEAD", cwd=tree, claude=["--name", closer])
    if allowed == ("may not write a merge" in merged.stderr) or not merged.returncode:
        return f"{closer} merging {branch} exited {merged.returncode}: {merged.stderr}"
    foreign = script(sandbox, LANDING, "add", "fixes-worker", "main", "w1-fixes-worker")
    if foreign.returncode != 1 or "is not fixes-worker's" not in foreign.stderr:
        return f"add of w1-fixes-worker exited {foreign.returncode}: {foreign.stderr}"
    done = script(sandbox, LANDING, "abandon", "1", "taken over by another task", cwd=tree, claude=["--name", closer])
    state = change_state(sandbox)
    if allowed and (done.returncode or state != "CLOSED"):
        return f"{closer} closing {branch} exited {done.returncode}: {done.stdout}{done.stderr}; the change is {state}"
    if not allowed and (done.returncode != 1 or state != "OPEN"):
        return f"{closer} closing {branch} exited {done.returncode}: {done.stdout}{done.stderr}; the change is {state}"
    return None


def handoff(work):
    sandbox = replay_probe.Sandbox(work)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "fixes-worker", "main", check=True).stdout.strip())
    replay_probe.write_text(tree, "b.txt", "work\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "work", cwd=tree)
    board = SCRIPTS / "use-board.py"
    script(sandbox, board, "file", "--title", "Probe a handoff", "--body", replay_probe.write_text(sandbox.work, "task.md", replay_probe.BODY), check=True)
    script(sandbox, board, "hold", "1", "--holders", "heir-worker", check=True)
    script(sandbox, board, "file", "--title", "Probe an unrelated task", "--body", replay_probe.write_text(sandbox.work, "task2.md", replay_probe.BODY), check=True)
    script(sandbox, board, "hold", "2", "--holders", "stray-worker", check=True)
    body = replay_probe.write_text(sandbox.work, "body.md", "Probe change.\n")
    script(sandbox, LANDING, "change", "fixes-worker", "Probe change (task 1)", body, cwd=tree, check=True)
    said = {who: script(sandbox, LANDING, "merge", "1", "HEAD", cwd=tree, claude=["--name", who]).stderr for who in ("heir-worker", "other-worker", "stray-worker", "teamwork-manager")}
    filed = script(sandbox, LANDING, "change", "teamwork-manager", "Probe change", body, claude=["--name", "teamwork-manager"])
    if "may not write a merge" in said["heir-worker"] or not all("may not write a merge" in said[who] for who in ("other-worker", "stray-worker", "teamwork-manager")) \
            or "may not write a change" not in filed.stderr:
        return f"merges said {said}; a manager's change said {filed.stderr}"
    return None


def main(args):
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    failures = []
    for name, (branch, closer, allowed) in CASES.items():
        with replay_probe.scratch("branch-owner-") as work:
            try:
                found = run_case(work, branch, closer, allowed)
            except RuntimeError as e:
                found = str(e)[-400:]
        if found:
            failures.append(f"{name}: {found}")
    with replay_probe.scratch("branch-owner-") as work:
        try:
            found = handoff(work)
        except RuntimeError as e:
            found = str(e)[-400:]
    if found:
        failures.append(f"handoff: {found}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
