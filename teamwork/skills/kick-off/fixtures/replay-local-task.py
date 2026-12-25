#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run a team's whole path on the git board with a bare `origin`, and print `PASS` or `FAIL: <what differed>`.

usage: replay-local-task.py [--case <name>]   (no argument: every one in turn)

- whole: file, hold, branch, change, judge, merge, push and resolve, with no call of `gh`, and a leftover TEAMWORK_BOARD or TEAMWORK_LANDING changes nothing
- layout: a task sits in its scope's folder, and a pane reads its own folder and below
- cloud-refused: a comment holding a `teamwork` fence is refused
- atomic: each write is one commit, whatever it cascades to, and a refused one none, such as an edit with no `--base`
- advised-log: the `git log` that `add` advises lists only the branch's unlanded commit
- join: one `edit` makes a task a part of the task it waits on, in one commit, the wait on that task gone and its other wait kept; a task made a part of its own part is still refused, and so is a part filed as waiting on its parent"""
import json
import pathlib
import re
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = HERE.parent / "scripts"
HOOKS = HERE.parents[2] / "hooks"
MONITORS = HERE.parents[2] / "monitors"
REF = "refs/teamwork-blackboard"
PART = "Probe the part.\n"
ROOT = "Probe the root.\n\n## Definition of done\n\n1. [task] #1 Probe the part\n"
TEAM = (replay_probe.agent("probe-manager", 1, "working"), replay_probe.agent("probe-worker", 2, "working"))


def setup(work):
    sandbox = replay_probe.Sandbox(work, TEAM, commit=False)
    sandbox.origin = work / "origin.git"
    replay_probe.write_text(sandbox.repository, "a.txt", "base\n")
    (sandbox.repository / "probe").mkdir()
    replay_probe.write_text(sandbox.repository / "probe", "a.txt", "base\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "base")
    sandbox.git("init", "-q", "--bare", sandbox.origin, cwd=work)
    sandbox.git("remote", "add", "origin", sandbox.origin)
    sandbox.git("push", "-q", "-u", "origin", "main")
    return sandbox


def use(sandbox, script, *argv, cwd=None, check=True):
    return replay_probe.sh(*replay_probe.as_claude([sys.executable, SCRIPTS / script, *argv], [], sandbox.work / "stand-in"), cwd=cwd or sandbox.repository,
                           environment=sandbox.environment, check=check)


def commits(sandbox):
    return int(sandbox.store("rev-list", "--count", REF, check=False).strip() or 0)


def filed(sandbox, title, body, *place):
    """The url of the new task TITLE."""
    return use(sandbox, "use-board.py", "file", "--title", title, "--body", replay_probe.write_text(sandbox.work, "filed.md", body), *place).stdout.strip()


def add_faults(sandbox, *rows):
    """What differs where `use-landing.py add` must refuse each of ROWS: (what it tells apart, branch, base, a word of the refusal)."""
    done = [(why, use(sandbox, "use-landing.py", "add", name, base, check=False), word) for why, name, base, word in rows]
    return [f"{why}: exit {run.returncode}, {run.stderr.strip()}" for why, run, word in done if run.returncode != 1 or word not in run.stderr]


def state(sandbox, number):
    return [line.split(",")[0] for line in use(sandbox, "use-board.py", "read", number, check=False).stdout.splitlines()[1:2]]


def case_whole(sandbox):
    (sandbox.repository / ".claude").mkdir(exist_ok=True)
    (sandbox.repository / ".claude" / "settings.local.json").write_text(json.dumps({"env": {"TEAMWORK_BOARD": "github", "TEAMWORK_LANDING": "github"}}))
    sandbox.environment.update({"TEAMWORK_BOARD": "files", "TEAMWORK_LANDING": "github"})
    for title, body in (("Probe the part", PART), ("Probe the root", ROOT), ("Probe the late task", "Unrouted.\n")):
        filed(sandbox, title, body, "--scope", "probe")
    use(sandbox, "use-board.py", "hold", "1", "--holders", "probe-worker")
    beat = sandbox.python(MONITORS / "print-team-gaps.py", "--polls", "1", pane="w1:p1", timeout=60, TEAMWORK_MONITOR_POLL=0)
    if "route #3" not in beat.stdout:
        return replay_probe.fail(f"the heartbeat routed no unrouted task on the git board: exit {beat.returncode}, {(beat.stdout + beat.stderr)[-300:]}")
    sandbox.git("branch", "spare-worker", "main")
    spare = use(sandbox, "use-landing.py", "add", "spare-worker", "main", check=False)
    if spare.returncode or not pathlib.Path(spare.stdout.strip()).is_dir():
        return replay_probe.fail(f"use-landing.py add refused a branch with no commit of its own: exit {spare.returncode}, {spare.stderr.strip()}")
    sandbox.git("worktree", "remove", spare.stdout.strip())
    wrong = add_faults(sandbox, ("an unknown base", "spare-worker", "no-such-base", "no-such-base' names no commit"))
    sandbox.git("branch", "-f", "spare-worker", sandbox.git("commit-tree", "main^{tree}", "-p", "main", "-m", "unlanded").strip())
    wrong += add_faults(sandbox, ("an unlanded commit", "spare-worker", "main", "holds commits"), ("an empty base", "spare-worker", "", "base '' names no commit"), ("a tree as base", "spare-worker", "main^{tree}", "names no commit"))
    sandbox.git("tag", "spare-worker", "main")
    wrong += add_faults(sandbox, ("a tag of the branch's name", "spare-worker", "main", "holds commits"))
    if wrong:
        return replay_probe.fail(f"use-landing.py add misread {'; '.join(wrong)}")
    sandbox.git("tag", "-d", "spare-worker")
    sandbox.git("branch", "-D", "spare-worker")
    tree = pathlib.Path(use(sandbox, "use-landing.py", "add", "probe-worker", "main").stdout.strip())
    (tree / "b.txt").write_text("work\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "work", cwd=tree)
    head = sandbox.git("rev-parse", "HEAD", cwd=tree).strip()
    use(sandbox, "use-landing.py", "change", "probe-worker", "Probe change", replay_probe.write_text(sandbox.work, "change.md", "Probe change. Closes #1.\n"), cwd=tree)
    use(sandbox, "use-landing.py", "verdict", "--change", "1", "--head", head, "--base", sandbox.git("rev-parse", "main").strip(), cwd=tree)
    merged = use(sandbox, "use-landing.py", "merge", "1", head, cwd=tree).stdout.strip()
    if sandbox.git("rev-parse", "refs/heads/main", cwd=sandbox.origin).strip() != merged:
        return replay_probe.fail("the merge did not reach origin's main")
    sandbox.git("worktree", "remove", str(tree))
    other = "other-sonnet-worker"
    sandbox.git("branch", other, head)
    taken = sandbox.repository / ".claude" / "worktrees" / other
    taken.mkdir(parents=True)
    (taken / "kept").write_text("kept\n")
    blocked = use(sandbox, "use-landing.py", "add", other, "main", check=False)
    if blocked.returncode != 1 or sandbox.git("rev-parse", other).strip() != head:
        return replay_probe.fail(f"use-landing.py add moved a branch it could not add: exit {blocked.returncode}, {blocked.stderr.strip()}")
    (taken / "kept").unlink()
    renamed = use(sandbox, "use-landing.py", "add", other, "main", check=False)
    if renamed.returncode:
        return replay_probe.fail(f"use-landing.py add refused a branch landed under another name: exit {renamed.returncode}, {renamed.stderr.strip()}")
    sandbox.git("worktree", "remove", renamed.stdout.strip())
    sandbox.git("branch", other + "-stacked", sandbox.git("commit-tree", "main^{tree}", "-p", head, "-m", "stacked").strip())
    if wrong := add_faults(sandbox, ("a commit stacked on a merged head", other + "-stacked", "main", "holds commits")):
        return replay_probe.fail(f"use-landing.py add dropped {wrong[0]}")
    landed = use(sandbox, "use-landing.py", "add", "probe-worker", "main", check=False)
    if landed.returncode:
        return replay_probe.fail(f"use-landing.py add refused a squash-landed branch: exit {landed.returncode}, {landed.stderr.strip()}")
    tree = pathlib.Path(landed.stdout.strip())
    (tree / "c.txt").write_text("dropped\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "dropped", cwd=tree)
    use(sandbox, "use-landing.py", "change", "probe-worker", "Probe dropped change", replay_probe.write_text(sandbox.work, "dropped.md", "Probe dropped change. Closes #1.\n"), cwd=tree)
    sandbox.put_change(2, {**sandbox.change(2), "state": "CLOSED"})
    sandbox.git("worktree", "remove", str(tree))
    if wrong := add_faults(sandbox, ("a branch whose change was abandoned", "probe-worker", "main", "holds commits")):
        return replay_probe.fail(f"use-landing.py add took {wrong[0]}")
    if sandbox.gh_calls():
        return replay_probe.fail(f"gh was called: {sandbox.gh_calls()[:300]}")
    pulled = sandbox.git("commit-tree", "main^{tree}", "-p", "main", "-m", "pulled").strip()
    sandbox.git("branch", "pulled-worker", pulled)
    # merged so long ago that only the search by its branch lists it
    found = json.dumps([{"number": 9, "headRefName": "pulled-worker", "headRefOid": pulled, "mergedAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-01T00:00:00Z"}])
    replay_probe.write_text(sandbox.bin, "gh", f"#!/bin/sh\ncase \"$*\" in *'--head pulled-worker'*) echo '{found}';; *) echo '[]';; esac\n").chmod(0o755)
    sandbox.environment["GH_REPO"] = "probe/probe"
    request = use(sandbox, "use-landing.py", "add", "pulled-worker", "main", check=False)
    gone = sandbox.git("commit-tree", "main^{tree}", "-p", "main", "-m", "gone").strip()
    sandbox.git("branch", "gone-worker", gone)
    replay_probe.write_text(sandbox.bin, "gh", (sandbox.bin / "gh").read_text().replace("pulled-worker", "gone-worker").replace(pulled, gone))
    removed = use(sandbox, "use-landing.py", "remove", "gone-worker", check=False)
    del sandbox.environment["GH_REPO"]
    sandbox.gh()
    if removed.returncode or sandbox.git("branch", "--list", "gone-worker").strip():
        return replay_probe.fail(f"use-landing.py remove kept a branch landed by a pull request: exit {removed.returncode}, {removed.stdout.strip()} {removed.stderr.strip()}")
    if request.returncode:
        return replay_probe.fail(f"use-landing.py add refused a branch landed by a pull request: exit {request.returncode}, {request.stderr.strip()}")
    sandbox.git("worktree", "remove", request.stdout.strip())
    use(sandbox, "use-board.py", "resolve", "1", "--summary", "Probe part done.")
    if state(sandbox, "2") != ["state: completed"]:
        return replay_probe.fail(f"the root did not close with its last part: {state(sandbox, '2')}")
    pane = sandbox.python(HOOKS / "route-event.py", "rows", "probe", "--json")
    if pane.returncode or "Probe the late task" not in pane.stdout:
        return replay_probe.fail(f"the pane: exit {pane.returncode} {pane.stdout[:200]} {pane.stderr[-200:]}")
    if sandbox.gh_calls():
        return replay_probe.fail(f"gh was called: {sandbox.gh_calls()[:300]}")
    return 0


def case_layout(sandbox):
    part, root = filed(sandbox, "Probe the part", PART, "--scope", "probe"), filed(sandbox, "Probe the root", ROOT)
    held = set(sandbox.store("ls-tree", "-r", "--name-only", REF).split())
    if not {"probe/1/task.json", "probe/1/body.md", "2/task.json", "2/body.md"} <= held:
        return replay_probe.fail(f"the ref holds {sorted(held)}")
    if replay_probe.sh("git", "rev-parse", "--verify", "-q", "refs/teamwork/board", cwd=sandbox.repository, environment=sandbox.environment, check=False).returncode == 0:
        return replay_probe.fail("the old ref refs/teamwork/board was written")
    if not part.endswith(f"/{REF}/probe/1") or not root.endswith(f"/{REF}/2"):
        return replay_probe.fail(f"the urls are {part} and {root}")
    before = commits(sandbox)
    refused = use(sandbox, "use-board.py", "file", "--title", "Probe the typo", "--body", replay_probe.write_text(sandbox.work, "typo.md", "Typo.\n"), "--scope", "nowhere", check=False)
    if refused.returncode == 0 or commits(sandbox) != before or "nowhere" not in refused.stderr:
        return replay_probe.fail(f"a scope that names no folder: exit {refused.returncode}, {commits(sandbox) - before} commits, {refused.stderr.strip()[-200:]}")
    read = {number: use(sandbox, "use-board.py", "read", number).stdout for number in ("1", "2")}
    if "scope: probe\n" not in read["1"] or "scope: (repository root)\n" not in read["2"]:
        return replay_probe.fail(f"read gives {read['1'][:80]!r} and {read['2'][:80]!r}")
    for project, wanted in (("probe", {1}), ("nofolder", {1, 2})):
        pane = sandbox.python(HOOKS / "route-event.py", "rows", project, "--json")
        shown = {task["number"] for task in json.loads(pane.stdout)["tasks"]} if pane.returncode == 0 else None
        if shown != wanted:
            return replay_probe.fail(f"the pane of {project} shows {shown}, wanted {wanted}: {pane.stderr[-200:]}")
    folders = [use(sandbox, "use-board.py", "scope", name).stdout for name in ("probe-manager", "nofolder-manager")]
    if folders != ["probe\n", "\n"]:
        return replay_probe.fail(f"use-board.py scope gave {folders}")
    return 0


def case_atomic(sandbox):
    for title, body in (("Probe the part", PART), ("Probe the root", ROOT), ("Probe the stopped part", "Stopped part.\n"), ("Probe the stopped task", "Stopped.\n\n## Definition of done\n\n1. [task] #3 Probe the stopped part\n")):
        filed(sandbox, title, body, "--scope", "probe")

    def added(why, run, want=1, refusal=""):
        before = commits(sandbox)
        done = run()
        got = commits(sandbox) - before
        right = got == want and (not refusal or done.returncode == 2 and refusal in done.stderr)
        return None if right else f"{why} added {got} commits, wanted {want}: {getattr(done, 'stderr', '')[-200:]}"

    def edit(name, body, *base):
        return use(sandbox, "use-board.py", "edit", "2", "--body", replay_probe.write_text(sandbox.work, name, body), "--reason", "probe the edit", *base, check=False)

    def current():
        return "--base", next(line.split(": ", 1)[1] for line in use(sandbox, "use-board.py", "read", "2").stdout.splitlines() if line.startswith("body sha: "))

    def locked_resolve():
        lock = sandbox.repository / ".git" / "teamwork" / "store.git" / f"{REF}.lock"
        lock.write_text("")
        done = use(sandbox, "use-board.py", "resolve", "1", "--summary", "Part done.", check=False)
        lock.unlink()
        if not done.returncode or done.stdout.strip():
            raise RuntimeError(f"a refused resolve exited {done.returncode} and printed {done.stdout.strip()!r}")
        return done
    longer = ROOT + "\nExtra paragraph.\n"

    def reopening_edit():
        return replay_probe.sh(sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import board; board.edit(2, board.body(2) + '\\n2. [task] #5 Probe the new part\\n')",
                  HERE.parents[2] / "lib", cwd=sandbox.repository, environment=sandbox.environment, check=False)

    for why, run, want, *refusal in (("a new body made from one that changed since it was read", lambda: edit("edit.md", longer, "--base", "0" * 12), 0),
                           ("an edit with no --base", lambda: edit("edit.md", longer), 0, "--base"),
                           ("use-board.py edit", lambda: edit("edit.md", longer, *current()), 1),
                           ("a diff handed over as the new body", lambda: edit("bad.diff", "--- a/body\n+++ b/body\n@@ -1 +1 @@\n-Other text.\n+Changed.\n", *current()), 0),
                           ("a resolve while git holds the ref's lock", locked_resolve, 0),
                           ("resolve of a part whose parent closes", lambda: use(sandbox, "use-board.py", "resolve", "1", "--summary", "Part done."), 1),
                           ("resolve --not-planned of a task with an open part", lambda: use(sandbox, "use-board.py", "resolve", "4", "--summary", "Not now.", "--not-planned"), 1),
                           ("a hold on a closed task", lambda: use(sandbox, "use-board.py", "hold", "1", "--holders", "late-worker", check=False), 0, "is closed, so no one holds it")):
        problem = added(why, run, want, *refusal)
        if problem:
            return replay_probe.fail(problem)
    if state(sandbox, "2") != ["state: completed"] or state(sandbox, "4") != ["state: stopped"]:
        return replay_probe.fail(f"the verbs did not close what they should: {state(sandbox, '2')} {state(sandbox, '4')}")
    # the part is filed first, so the reopening edit is the only write counted
    filed(sandbox, "Probe the new part", "New part.\n", "--scope", "probe")
    problem = added("an edit that reopens a closed root", reopening_edit, 1)
    if problem:
        return replay_probe.fail(problem)
    if state(sandbox, "2") != ["state: open"]:
        return replay_probe.fail(f"the root did not reopen: {state(sandbox, '2')}")
    return 0


def case_cloud_refused(sandbox):
    filed(sandbox, "Probe the part", PART, "--scope", "probe")
    before = commits(sandbox)
    held = replay_probe.write_text(sandbox.work, "cloud.md", "```teamwork\ncloud: probe-worker\n```\n")
    run = use(sandbox, "use-board.py", "comment", "1", "--reported", "probe", "--text", held, check=False)
    if run.returncode == 0 or commits(sandbox) != before or "opens a `teamwork` fence" not in run.stdout + run.stderr:
        return replay_probe.fail(f"a `cloud:` holder line exited {run.returncode} and added {commits(sandbox) - before} commits: {(run.stdout + run.stderr)[-200:]}")
    return 0


def case_advised_log(sandbox):
    sandbox.git("branch", "spare-worker", sandbox.git("commit-tree", "main^{tree}", "-p", "main", "-m", "unlanded").strip())
    sandbox.git("tag", "spare-worker", "main")
    refused = use(sandbox, "use-landing.py", "add", "spare-worker", "main", check=False)
    advised = re.search("`(git log [^`]*)`", refused.stderr)
    if refused.returncode != 1 or not advised:
        return replay_probe.fail(f"use-landing.py add advised no log on an unlanded branch: exit {refused.returncode}, {refused.stderr.strip()}")
    listed = replay_probe.sh(*shlex.split(advised[1]), cwd=sandbox.repository, environment=sandbox.environment, check=False)
    if listed.returncode or "unlanded" not in listed.stdout or "base" in listed.stdout:
        return replay_probe.fail(f"`{advised[1]}` did not list the unlanded commit alone: exit {listed.returncode}, {listed.stdout}{listed.stderr[-200:]}")
    return 0


def case_join(sandbox):
    for title in ("Probe the narrow task", "Probe the wide task", "Probe another task"):
        filed(sandbox, title, PART, "--scope", "probe")
    use(sandbox, "use-board.py", "depend", "1", "--depends", "2 3")

    def edit(number, part):
        base = next(line.split(": ", 1)[1] for line in use(sandbox, "use-board.py", "read", number).stdout.splitlines() if line.startswith("body sha: "))
        body = replay_probe.write_text(sandbox.work, "join.md", f"Probe the wide task.\n\n## Definition of done\n\n1. [task] #{part} Probe a part\n")
        return use(sandbox, "use-board.py", "edit", number, "--body", body, "--reason", "join the two", "--base", base, check=False)
    before = commits(sandbox)
    joined = edit("2", "1")
    links = [line for line in use(sandbox, "use-board.py", "read", "1").stdout.splitlines() if line.startswith(("parent: ", "depends: "))]
    if joined.returncode or commits(sandbox) - before != 1 or links != ["parent: 2", "depends: #3"]:
        return replay_probe.fail(f"an edit that takes in a task waiting on it exited {joined.returncode}, added {commits(sandbox) - before} commits and left {links}: {joined.stderr[-200:]}")
    before = commits(sandbox)
    looped = edit("1", "2")
    if looped.returncode != 1 or "a cycle #1 → #2 → #1" not in looped.stderr or commits(sandbox) != before:
        return replay_probe.fail(f"a task made a part of its own part exited {looped.returncode} and added {commits(sandbox) - before} commits: {looped.stderr[-200:]}")
    waiting = use(sandbox, "use-board.py", "file", "--title", "Probe a part that waits on its parent", "--body", replay_probe.write_text(sandbox.work, "filed.md", PART), "--parent", "3", "--depends", "3", check=False)
    if waiting.returncode != 1 or "a cycle" not in waiting.stderr:
        return replay_probe.fail(f"a part filed as waiting on its parent exited {waiting.returncode}, where only `edit` joins: {waiting.stderr[-200:]}")
    return 0


CASES = {"join": case_join, "advised-log": case_advised_log, "whole": case_whole, "cloud-refused": case_cloud_refused, "layout": case_layout, "atomic": case_atomic}


def main():
    name = replay_probe.one_case(__doc__, CASES)
    with replay_probe.scratch("local-task-") as work:
        try:
            if CASES[name](setup(work)):
                return 1
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            return replay_probe.fail(str(e)[-400:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main())
