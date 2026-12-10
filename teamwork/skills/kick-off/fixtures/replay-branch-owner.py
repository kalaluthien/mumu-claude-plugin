#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Close a change through use-landing.py in a scratch repository, as a worker named by the session that runs the close, and print `PASS` as the last line when every case holds, else `FAIL: <what differed>` per case and exit 1.

usage: replay-branch-owner.py
- plain: `fixes-worker` closes a change on its branch `fixes-worker`, unmerged, so the change is closed
- suffix-other: `fixes-worker` tries to close a change on `replay-fixes-worker`, a branch of another worker whose name ends in its name, so the change is refused and stays open
- unrelated: `fixes-worker` tries to close a change on `refactor-lead-worker`'s branch, so the change is refused and stays open
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
LANDING = SCRIPTS.parent / "references" / "adapters" / "landing-git" / "scripts" / "use-landing.py"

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
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", branch.rsplit("/", 1)[-1], "main", check=True).stdout.strip())
    if "/" in branch:
        sandbox.git("branch", "-m", branch, cwd=tree)
    replay_probe.write_text(tree, "b.txt", "work\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "work", cwd=tree)
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", branch, "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    done = script(sandbox, LANDING, "abandon", "1", "taken over by another task", cwd=tree, claude=["--name", closer])
    state = change_state(sandbox)
    if allowed and (done.returncode or state != "CLOSED"):
        return f"{closer} closing {branch} exited {done.returncode}: {done.stdout}{done.stderr}; the change is {state}"
    if not allowed and (done.returncode != 1 or state != "OPEN"):
        return f"{closer} closing {branch} exited {done.returncode}: {done.stdout}{done.stderr}; the change is {state}"
    return None


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    failures = []
    for name, (branch, closer, allowed) in CASES.items():
        with replay_probe.scratch("branch-owner-") as work:
            try:
                found = run_case(work, branch, closer, allowed)
            except RuntimeError as e:
                found = str(e)[-400:]
        if found:
            failures.append(f"{name}: {found}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
