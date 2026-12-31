#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Land a worker's change by use-landing.py in a scratch repository whose `origin` is a bare repository beside it, with the `gh` stand-in, which logs each call and fails,
and print `PASS` as the last line when the case holds, else `FAIL: <what differed>` and exit 1.

usage: replay-local-landing.py [--case <name>]   (no argument: every one in turn)
- pushes: the merge puts the new commit on `origin`'s base, and the local base, its checkout and the change record show it
- heard: a merge after the base moved is one commit on it holding both sides, and touches the signal file; the manager's heartbeat, started before it, prints the merge, and that of
  the worker whose change conflicts now its `rebase` line;
- race: of six filings at once on one branch one gets a number
- push-refused: an `origin` that refuses the push makes the merge exit 1 with the remote's reason, and the base here, the remote's base and the change are as they were
- no-gh: change, merge and remove call no gh
- no-origin: a repository with no remote merges locally and removes the worker's worktree with no gh call, and pushes nothing
- swap-retired: a swapped-out worker's branch, the ancestor of its successor's merged branch, is removed with its worktree once the successor's change merges, and one branch is left
- owned-branches: removing a worker removes each merged `<name>-<word>` branch it owns, here and on `origin`, keeps one with unmerged commits and an `origin` one of no worker branch name and says so, and leaves a branch of another name
- rebased: a sha a judge approved still merges once a rebase onto a moved base left its diff the same, or onto a base that took one of its edits, and is refused once the rebased branch changed its diff, by its text or by whitespace alone
- merged-base: a sha a judge approved still merges once the base, moved on, was merged into the branch with no conflict, even after the base moved again, and is refused once the merge
  resolved a conflict, whose resolution no judge read
- dirty-base: an uncommitted file of the base checkout that the change also edits, its name holding a space, refuses the merge before any push, and nothing moves
- release: a merge in a repository with a release hook commits the file the hook writes and pushes the tag it prints;
- hook-timeout: a merge or release hook past its time limit ends with each process it started, one that starts another on SIGTERM and goes on, one in a session of its own that
  does so and ends, and one that ends at once, leaving a child, among them; the merge exits 1 saying how many it ended, and nothing moves; a server another tool call started outlives that call's limit
- moved-base-breaks: of two changes from one base, one renaming a definition and one adding a caller of the old name in another file, the first merges
  once the repository's merge check passed on it, though its base did not move, and the second, rebased onto the moved base with no text conflict, is refused naming the check's failure and a byte no UTF-8 reads, the check handed the base first, main unchanged here and on `origin` and only the check's last lines named, while a third, onto the moved base, passes the check, slower than a tool call's limit, run on the merged tree and not its own unrebased one, and merges,
  leaving no worktree of the merged tree;
- version-line: a change that conflicts with the base on a manifest's `version` line alone lands, with the version the release hook sets above the base's and
  both sides' other edits; one that also conflicts on another line of the manifest or in another file, or in a repository with no release hook, is refused and moves nothing
- finder: `find` ends a body's task url at `;` or `,`, lists in the changes' order, and outside a repository exits 1 naming that;
- closed: `find <task>...` lists each open change citing one of the tasks by its title, else its body's first task url, and none by a later mention, nor an abandoned one; an `abandon` with no reason and an unknown verb print the usage, exit 2 and change nothing; another worker's `abandon` of a change, and its own worker's with a blank reason, exit 1 and leave it open, its own worker's closes it unmerged with its reason, trimmed, the branch's tip and the time, and a second close and a merge of it are then refused, the base as it was
- gathered: two workers, each in its own worktree, feed one branch by `git merge`; one change naming both tasks lands on one approval as one commit with the work of both, and `remove` then puts away
  the worktree and branch of the one that fed it
- strategy: in a worktree whose change is an eight-line `tool.py`, an untracked nested repository and a broken link count no lines, so `use-landing.py strategy` prints the code playbook
  at its small-change tier, `mid`, `medium`, under its 10 lines, and an unreadable untracked file counts as too many, so it prints the full tier, `mid`, `high`
- brief-sweep: the brief of a change to code names where the worker's sweep of its head is kept and tells the judge to run none where that file names the head it judges and no other sha to sweep from than the one last judged, with no change filed, with one, and in a later round; a document's brief does not
- brief: `use-landing.py strategy` prints the brief to send the judge, its subject left open with no change here, else with this branch's open change, the round and the sha a judge last read, and always the turn a heavy run takes
- taken-over: a change whose text names a change of another repository, the head or merge a judge approved there and the files it took gets a brief that lists the same files, the lines that
  differ, those taken out of what stood in their place, the files beside them and the places that call them, and whose commands print the difference, from a folder below the top too; with no such line the brief is as before,
  and it is the full one, saying why, for a head sent back, then or since, or never judged, one that holds another change's head, a merge the owner let in or no judge approved, a store or change that is not there,
  a file that approval did not cover, a line in no known form, and a change most of which differs, an edited line counted once
- fix-count: across the changes of one task, an abandoned one included, a `fix` from the judged head `FIX_VERDICTS` counts on prints a `BLOCKED due` line naming that task, a head kept twice or on two changes counting once, a change citing two tasks counting for each, and no other verdict nor a task with two does;
- approved: a merge of a head no judge approved, or one sent back by `fix`, exits 1 and moves nothing, as a `--change` with no number or head exits 2;
  after an `approve` and a fix `use-landing.py verdict --since` calls `judge again`, the tip is refused, a verdict on the head the tip moved past is refused, and the
  approved head, named by a short sha, lands without the fix; a document fix it calls `merge` carries the approval to the tip, a rewritten tip is refused,
  and the rebased tip lands; with its branch deleted, a verdict and a merge exit 1 naming why; a verdict on a merged change exits 1 printing
  nothing; a tip whose hunk is the approved one at other lines is refused
- new-text: `change` on a filed branch gives its change a new title and body, twice, and the number, the verdicts and each earlier text with its writer stay for `read`; the same text,
  another base, another worker, a merge under way or about to take its ticket, a landed change whose record says open, and a merged one are refused; its branch is filed into another base, and an abandoned one's branch is filed anew
- gone-base: a new text on a change whose base branch was removed is refused naming that base, with another base too, and the change stays as it was
- empty-title: `change` refuses a title with no words, on a new branch and on a filed one, whose text stays
- text-approval: a head approved before its text changed neither merges nor carries its approval, whatever the fix changed, a verdict lands on the newest text alone, by its number, and one
  kept before texts were numbered counts for the first
- verdict-gaps: the lines of `verdict --gaps <file>` give the verdict by their classes and `read` prints them, after a rebase, a new text and a carried approval too, until the next judge's verdict; a file with a line of no class or no line, or beside a class,
  exits 2 keeping nothing, and a verdict from before gaps were kept reads with none
- draft: an approved change is refused while the second of two tasks its title cites, or the one its body cites, has an open question to the owner, naming it, after a manager's answer too, and lands once the owner's decision answers it, a question to the manager still open
- pull-request: on a repository landing by GitHub, `verdict --since <sha> --change <n>`, `<n>` a pull request the `gh` stand-in knows, prints `merge` after a document fix
  and `judge again` after a code fix, and `verdict <class> --change <n> --head <sha> --base <sha>` prints its verdict, keeping no record, while a number neither names exits 1"""
import concurrent.futures
import fcntl
import itertools
import json
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import policy  # noqa: E402
import replay_probe  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
LANDING = SCRIPTS / "use-landing.py"
BOARD = SCRIPTS / "use-board.py"


def setup(work, remote=True):
    """A sandbox whose repository holds `a.txt` and `a b.txt`, pushed to a bare `origin` at `sandbox.origin` when REMOTE."""
    sandbox = replay_probe.Sandbox(work, commit=False)
    sandbox.origin = work / "origin.git"

    def build(built):
        repository, origin = built / "repo", built / "origin.git"
        sandbox.build(repository, commit=False)
        for name in ("a.txt", "a b.txt"):
            replay_probe.write_text(repository, name, "base\n")
        sandbox.git("add", "-A", cwd=repository)
        sandbox.git("commit", "-q", "-m", "base", cwd=repository)
        if remote:
            sandbox.git("init", "-q", "--bare", origin, cwd=built)
            sandbox.git("remote", "add", "origin", origin, cwd=repository)
            sandbox.git("push", "-q", "-u", "origin", "main", cwd=repository)

    replay_probe.copy_template(("landing", remote), work, build)
    return sandbox


def script(sandbox, path, *argv, cwd=None, check=False, claude=None):
    """The run of the plugin script PATH, under a stand-in `claude` started with the options CLAUDE when given; a failed one raises RuntimeError when CHECK."""
    done = sandbox.python(path, *argv, cwd=cwd, claude=claude)
    if check and done.returncode:
        raise RuntimeError(f"{pathlib.Path(path).name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
    return done


def noted(sandbox, number):
    """The sha the base of the change NUMBER is at, as a judge notes it before reading; a sha naming nothing when the record or the base is gone."""
    base = (sandbox.change(number) or {}).get("base")
    return base and rev(sandbox, sandbox.repository, f"refs/heads/{base}") or "0" * 40


def worker(sandbox, name="b.txt", text="work\n"):
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, name, text, "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    script(sandbox, LANDING, "verdict", "--change", "1", "--head", rev(sandbox, tree, "HEAD"), "--base", noted(sandbox, "1"), cwd=tree, check=True)
    return tree, rev(sandbox, tree, "HEAD")


def sibling(sandbox, tree, n):
    """The branch `probe-worker-N`, which the worker owns, at one commit of its own that holds the work of TREE's head, since a branch holds one open change and a commit belongs to one."""
    alone = sandbox.git("commit-tree", "HEAD^{tree}", "-p", "main", "-m", f"{n} of {rev(sandbox, tree, 'HEAD')}", cwd=tree).strip()
    if rev(sandbox, tree, f"probe-worker-{n}^{{tree}}") != rev(sandbox, tree, "HEAD^{tree}"):
        sandbox.git("branch", "-f", f"probe-worker-{n}", alone, cwd=tree)
    return f"probe-worker-{n}"


def commit_in(sandbox, tree, name, text, message):
    replay_probe.write_text(tree, name, text)
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", message, cwd=tree)


def rev(sandbox, path, ref):
    return replay_probe.sh("git", "rev-parse", "--verify", "-q", ref, cwd=path, environment=sandbox.environment, check=False).stdout.strip()


def bases(sandbox):
    return rev(sandbox, sandbox.repository, "main"), rev(sandbox, sandbox.origin, "refs/heads/main")


def change_state(sandbox):
    return (sandbox.change(1) or {"state": None})["state"]


def merged(sandbox, tree, head, number="1"):
    return script(sandbox, LANDING, "merge", number, head, cwd=tree)


def case_pushes(work):
    sandbox = setup(work)
    tree, head = worker(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode:
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr.strip()}")
    commit = run.stdout.strip()
    if bases(sandbox) != (commit, commit):
        return replay_probe.fail(f"local and origin main {bases(sandbox)}, merge printed {commit[:9]}")
    if not (sandbox.repository / "b.txt").exists() or change_state(sandbox) != "CLOSED":
        return replay_probe.fail("the checkout lacks the merged file, or the change is still open")
    return 0


def case_heard(work):
    sandbox = setup(work, remote=False)
    sandbox.herdr([replay_probe.agent("probe-manager", 1, "working"), replay_probe.agent("probe-worker", 2), replay_probe.agent("clash-worker", 3, "working")])
    clash = pathlib.Path(script(sandbox, LANDING, "add", "clash-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, clash, "a.txt", "theirs\n", "clash")
    tree, head = worker(sandbox, "a.txt")
    script(sandbox, LANDING, "change", "clash-worker", "Clash change", sandbox.work / "body.md", cwd=clash, check=True)
    commit_in(sandbox, sandbox.repository, "c.txt", "moved on\n", "moved")
    base, log = rev(sandbox, sandbox.repository, "main"), sandbox.work / "heartbeat.log"
    stamps = lambda: sandbox.evaluate("import json, shell; print(json.dumps([shell.stamp(), shell.signal_stamp()]))")
    with sandbox.monitor("w1:p1", 4000, log) as live:
        live.until(lambda: "idle probe-worker" in live.text())
        time.sleep(1.1)  # the records filed above carry this second, which must not count as the merge
        before, signal = stamps()
        run = merged(sandbox, tree, head)
        live.until(lambda: "merged #1 by probe-worker:" in live.text())
    commit = run.stdout.strip()
    whole = sandbox.git("rev-list", "--parents", "-1", commit).split()[1:] == [base] and sandbox.git("rev-parse", f"{commit}^{{tree}}") == sandbox.git("merge-tree", "--write-tree", base, head)
    changed = stamps()[1] != signal and sandbox.evaluate(f"import json, landing; print(json.dumps(landing.changed_since({before!r})))")
    told = sandbox.python(replay_probe.MONITOR, "--polls", "1", pane="w1:p3", timeout=60, TEAMWORK_MONITOR_POLL=0).stdout
    if run.returncode or not whole or not changed or "merged #1 by probe-worker:" not in log.read_text() or "rebase #2: it conflicts with its base" not in told:
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr}; one commit on the base {whole}, signal {changed}; heartbeats: {log.read_text()} | {told}")
    return 0


def case_race(work):
    sandbox = setup(work, remote=False)
    sandbox.git("branch", "race-worker", "main")
    body = replay_probe.write_text(sandbox.work, "body.md", "Closes #1\n")
    racers = [sandbox.start([LANDING, "change", "race-worker", "Race", body], sandbox.work / f"{n}.log", claude=[]) for n in range(6)]
    codes = [replay_probe.ended(racer) for racer in racers]
    filed = sandbox.evaluate("import json, landing; print(json.dumps(len(landing.records())))")
    return 0 if codes.count(0) == filed == 1 else replay_probe.fail(f"{filed} filed, exits {codes}: {[(sandbox.work / f'{n}.log').read_text() for n in range(6)]}")


def case_push_refused(work):
    sandbox = setup(work)
    replay_probe.write_text(sandbox.origin / "hooks", "pre-receive", "#!/bin/sh\nfor word in one two three four five six; do echo \"push line $word\" >&2; done\necho 'no pushes today' >&2\nexit 1\n").chmod(0o755)
    tree, head = worker(sandbox)
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    # the refusal quotes git's last lines only
    if run.returncode != 1 or "no pushes today" not in run.stderr or "push line six" not in run.stderr or "push line one" in run.stderr:
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stdout}{run.stderr}")
    if before != bases(sandbox) or (sandbox.repository / "b.txt").exists() or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"the base here, the remote's base or the change moved: {before} -> {bases(sandbox)}, change {change_state(sandbox)}")
    return 0


def case_no_gh(work, remote=True):
    sandbox = setup(work, remote)
    tree, head = worker(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode or rev(sandbox, sandbox.repository, "main") != run.stdout.strip() or not (sandbox.repository / "b.txt").exists():
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stdout}{run.stderr}")
    removed = script(sandbox, LANDING, "remove", "probe-worker")
    if ("probe-worker: worktree, branch probe-worker removed" not in removed.stdout or sandbox.git("branch", "--list", "probe-worker").strip()
            or not remote and "fast-forward" in removed.stdout + removed.stderr):
        return replay_probe.fail(f"remove exited {removed.returncode}: {removed.stdout}{removed.stderr}")
    if sandbox.gh_calls():
        return replay_probe.fail(f"gh was called: {sandbox.gh_calls()} (remove exit {removed.returncode}: {removed.stderr.strip()[-200:]})")
    return 0


def case_no_origin(work):
    return case_no_gh(work, remote=False)


def case_swap_retired(work):
    sandbox = setup(work)
    old, _ = worker(sandbox)
    new = pathlib.Path(script(sandbox, LANDING, "add", "probe-opus-worker", "probe-worker", check=True).stdout.strip())
    commit_in(sandbox, new, "c.txt", "more\n", "more")
    script(sandbox, LANDING, "change", "probe-opus-worker", "Successor change", work / "body.md", cwd=new, check=True)
    script(sandbox, LANDING, "verdict", "--change", "2", "--head", rev(sandbox, new, "HEAD"), "--base", noted(sandbox, "2"), cwd=new, check=True)
    early = merged(sandbox, new, rev(sandbox, new, "HEAD"), "2")
    if early.returncode != 1 or "once change 1 landed, or is abandoned as this one takes its place" not in early.stderr:
        return replay_probe.fail(f"a successor's merge over the open change it takes over exited {early.returncode}: {early.stderr.strip()}")
    script(sandbox, LANDING, "abandon", "1", "swapped", cwd=old, claude=["--name", "probe-worker"], check=True)
    run = merged(sandbox, new, rev(sandbox, new, "HEAD"), "2")
    if run.returncode:
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr.strip()}")
    script(sandbox, LANDING, "remove", "probe-worker", "probe-opus-worker")
    left = sandbox.git("branch", "--list", "probe-*").strip()
    if left or old.exists() or new.exists():
        return replay_probe.fail(f"branches {left!r} or worktrees left after the successor merged")
    return 0


def case_dirty_base(work):
    sandbox = setup(work)
    tree, head = worker(sandbox, name="a b.txt")
    (sandbox.repository / "a b.txt").write_text("mine, not committed\n")
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or before != bases(sandbox) or change_state(sandbox) != "OPEN" or (sandbox.repository / "a b.txt").read_text() != "mine, not committed\n":
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr.strip()[-200:]}; the bases moved {before} -> {bases(sandbox)}")
    return 0


def rebased(work, edit):
    sandbox = setup(work)
    tree, approved = worker(sandbox)
    commit_in(sandbox, sandbox.repository, "c.txt", "base moved\n", "moved")
    sandbox.git("push", "-q", "origin", "main")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    if edit:
        (tree / "b.txt").write_text(edit)
        sandbox.git("commit", "-q", "-a", "--amend", "--no-edit", cwd=tree)
    return merged(sandbox, tree, approved), sandbox


def partly_taken(work):
    """A merge of an approved two-commit change, rebased onto a base that had taken the first of its edits."""
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    commit_in(sandbox, tree, "d.txt", "more work\n", "more")
    approved = rev(sandbox, tree, "HEAD")
    judge(sandbox, tree, "1", head=approved)
    commit_in(sandbox, sandbox.repository, "b.txt", "work\n", "the base takes one edit")
    sandbox.git("push", "-q", "origin", "main")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    return merged(sandbox, tree, approved), sandbox


def case_moved_base_breaks(work):
    sandbox = setup(work)
    log = work / "checked.log"
    (sandbox.repository / ".github").mkdir()
    # a stand-in whole check, slower than a tool call's limit, printing more lines than a refusal names: every name a `.calls` file calls must be one `defs.txt` defines
    replay_probe.write_text(sandbox.repository, ".github/check-merge.py",
                            f"import pathlib, sys, time\nsys.exit(2) if sys.argv[1] == '--when' else None\nopen({str(log)!r}, 'a').write(sys.argv[1] + '\\n')\ntime.sleep(4)\nprint(*(f'checked part {{n}}' for n in range(12)), sep='\\n')\n"
                            "sys.stdout.flush()\nsys.stdout.buffer.write(b'byte \\xff\\n')\n"
                            "defined = set(pathlib.Path('defs.txt').read_text().split())\n"
                            # each tree the check runs on holds the first change's rename, so a check run in an unrebased change's own worktree fails
                            "sys.exit('not the merged tree') if 'new' not in defined else None\n"
                            "missing = sorted({name for path in pathlib.Path('.').glob('*.calls') for name in path.read_text().split()} - defined)\n"
                            "print(*(f'undefined: {name}' for name in missing), sep='\\n')\nsys.exit(1 if missing else 0)\n")
    for name, text in (("defs.txt", "old\n"), ("a.calls", "old\n")):
        replay_probe.write_text(sandbox.repository, name, text)
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "a merge check")
    sandbox.git("push", "-q", "origin", "main")
    heads = []
    for number, (name, files) in enumerate((("probe-rename", {"defs.txt": "new\n", "a.calls": "new\n"}), ("probe-caller", {"b.calls": "old\n"}),
                                                     ("probe-note", {"note.txt": "note\n"})), 1):
        tree = pathlib.Path(script(sandbox, LANDING, "add", name, "main", check=True).stdout.strip())
        for path, text in files.items():
            replay_probe.write_text(tree, path, text)
        sandbox.git("add", "-A", cwd=tree)
        sandbox.git("commit", "-q", "-m", name, cwd=tree)
        replay_probe.write_text(sandbox.work, "body.md", f"Probe change. Closes #{number}.\n")
        script(sandbox, LANDING, "change", name, name, sandbox.work / "body.md", cwd=tree, check=True)
        script(sandbox, LANDING, "verdict", "--change", str(number), "--head", rev(sandbox, tree, "HEAD"), "--base", noted(sandbox, str(number)), cwd=tree, check=True)
        heads.append((tree, rev(sandbox, tree, "HEAD")))
    sandbox.environment["TEAMWORK_TOOL_TIMEOUT"] = "3"
    start = bases(sandbox)[0]
    first = merged(sandbox, *heads[0], number="1")
    checked_first = log.read_text() if log.exists() else ""
    before = bases(sandbox)
    # the second change rebased onto the moved base, as after a refused push: the tip then holds the base, yet no judge read its tree
    sandbox.git("rebase", "-q", "main", cwd=heads[1][0])
    second = merged(sandbox, *heads[1], number="2")
    if first.returncode or checked_first.split() != [start]:
        return replay_probe.fail(f"the first change, on an unmoved base, exited {first.returncode} with the check run {checked_first.count(chr(10))} times: {first.stderr.strip()[-300:]}")
    if (second.returncode != 1 or "check-merge.py" not in second.stderr or "undefined: old" not in second.stderr or "checked part 0\n" in second.stderr
            or "byte \ufffd" not in second.stderr or log.read_text().split() != [start, before[0]] or bases(sandbox) != before):
        return replay_probe.fail(f"the second change, onto the moved base, exited {second.returncode}, main {before} then {bases(sandbox)}: {second.stdout}{second.stderr.strip()[-400:]}")
    third = merged(sandbox, *heads[2], number="3")
    worktrees = sandbox.git("worktree", "list").count("\n")
    if third.returncode or log.read_text().count("\n") != 3 or not (sandbox.repository / "note.txt").exists() or worktrees != 4:
        return replay_probe.fail(f"the third change, onto the moved base and passing the check, exited {third.returncode}, leaving {worktrees} worktrees: {third.stderr.strip()[-300:]}")
    return 0


def case_rebased(work):
    run, sandbox = partly_taken(work / "taken")
    if run.returncode or not (sandbox.repository / "d.txt").exists() or change_state(sandbox) != "CLOSED":
        return replay_probe.fail(f"a rebase onto a base that took one edit: merge exited {run.returncode}: {run.stderr.strip()}")
    run, sandbox = rebased(work / "same", None)
    if run.returncode or not (sandbox.repository / "b.txt").exists() or change_state(sandbox) != "CLOSED":
        return replay_probe.fail(f"a rebase with the same diff: merge exited {run.returncode}: {run.stderr.strip()}")
    for n, edit in enumerate(("other work\n", "  work\n")):
        run, sandbox = rebased(work / str(n), edit)
        if run.returncode != 1 or "judge the tip again" not in run.stderr or change_state(sandbox) != "OPEN":
            return replay_probe.fail(f"a rebase that changed the diff to {edit!r}: merge exited {run.returncode}: {run.stdout}{run.stderr}")
    return 0


def merged_base(work, clash, again=False):
    """The merge of an approved change after its branch merged the moved base, which edits the change's own file when CLASH, the conflict resolved by hand."""
    sandbox = setup(work)
    tree, approved = worker(sandbox)
    commit_in(sandbox, sandbox.repository, "b.txt" if clash else "c.txt", "base moved\n", "moved")
    sandbox.git("push", "-q", "origin", "main")
    if clash:
        replay_probe.sh("git", "merge", "-q", "--no-edit", "main", cwd=tree, environment=sandbox.environment, check=False)
        commit_in(sandbox, tree, "b.txt", "resolved\n", "resolved")
    else:
        sandbox.git("merge", "-q", "--no-edit", "main", cwd=tree)
    if again:
        commit_in(sandbox, sandbox.repository, "d.txt", "again\n", "moved again")
        sandbox.git("push", "-q", "origin", "main")
    return merged(sandbox, tree, approved), sandbox


def case_merged_base(work):
    for name, again in (("once", False), ("again", True)):
        run, sandbox = merged_base(work / name, False, again)
        if run.returncode or not (sandbox.repository / "b.txt").exists() or change_state(sandbox) != "CLOSED":
            return replay_probe.fail(f"a clean merge of the base, base moved {name}: merge exited {run.returncode}: {run.stderr.strip()}")
    run, sandbox = merged_base(work / "clash", True)
    if run.returncode != 1 or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"a merge of the base with a resolved conflict: merge exited {run.returncode}: {run.stdout}{run.stderr}")
    return 0


def case_owned_branches(work):
    sandbox = setup(work)
    tree, head = worker(sandbox)
    if merged(sandbox, tree, head).returncode:
        return replay_probe.fail("the worker's change did not merge")
    for branch in ("probe-worker-docs", "probe-worker-two-words", "probe-workers"):
        sandbox.git("branch", branch, "main")
        sandbox.git("push", "-q", "origin", branch)
    sandbox.git("checkout", "-q", "-b", "probe-worker-wip")
    sandbox.git("commit", "-q", "--allow-empty", "-m", "wip")
    sandbox.git("checkout", "-q", "main")
    out = script(sandbox, LANDING, "remove", "probe-worker").stdout
    local = set(sandbox.git("branch", "--format=%(refname:short)").split())
    remote = set(sandbox.git("branch", "--format=%(refname:short)", cwd=sandbox.origin).split())
    if local != {"main", "probe-workers", "probe-worker-wip"} or remote != {"main", "probe-workers", "probe-worker-two-words"} \
            or "branch probe-worker-wip kept, unmerged commits" not in out or "origin branch probe-worker-two-words kept, not a worker branch name" not in out:
        return replay_probe.fail(f"local {sorted(local)}, origin {sorted(remote)}; printed {out.strip()}")
    return 0


def case_closed(work):
    sandbox = setup(work)
    tree, head = worker(sandbox)
    urls = "git+file:///x/refs/teamwork-blackboard/team/"
    replay_probe.write_text(sandbox.work, "cites.md", f"Task: {urls}8. Gaps go to {urls}7#comment-1.\n")
    for n, title in enumerate(("Part (task 7)", "Other part")):
        script(sandbox, LANDING, "change", sibling(sandbox, tree, n), title, sandbox.work / "cites.md", cwd=tree, check=True)
    for tasks, numbers in ((("7",), [2]), (("8",), [3]), (("7", "8"), [2, 3]), (("1",), [])):
        found = script(sandbox, LANDING, "find", *tasks, cwd=tree)
        listed = [int(line.rsplit("/", 1)[-1]) for line in found.stdout.split()]
        if found.returncode or listed != numbers:
            return replay_probe.fail(f"`find {' '.join(tasks)}` exited {found.returncode} and listed {listed}, not {numbers}: {found.stderr}")
    script(sandbox, LANDING, "abandon", "2", "taken over by another task", cwd=tree, claude=["--name", "probe-worker"], check=True)
    found = script(sandbox, LANDING, "find", "7", cwd=tree)
    if found.returncode or found.stdout.split():
        return replay_probe.fail(f"`find 7` listed an abandoned change: {found.stdout}{found.stderr}")
    for argv in (("abandon", "1"), ("abandoned", "1", "taken over by another task"), ("find",), ("find", "x")):
        wrong = script(sandbox, LANDING, *argv, cwd=tree, claude=["--name", "probe-worker"])
        if wrong.returncode != 2 or "usage:" not in wrong.stderr or change_state(sandbox) != "OPEN":
            return replay_probe.fail(f"`{' '.join(argv)}` exited {wrong.returncode}: {wrong.stdout}{wrong.stderr}; the change is {change_state(sandbox)}")
    other = script(sandbox, LANDING, "abandon", "1", "taken over by another task", cwd=tree, claude=["--name", "other-worker"])
    if other.returncode != 1 or "other-worker (worker) may not write an abandon on change 1: only manager, worker on its own branch may" not in other.stderr or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"another worker's close exited {other.returncode}: {other.stdout}{other.stderr}; the change is {change_state(sandbox)}")
    blank = script(sandbox, LANDING, "abandon", "1", "  ", cwd=tree, claude=["--name", "probe-worker"])
    if blank.returncode != 1 or "an abandon names its reason" not in blank.stderr or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"its own worker's close with a blank reason exited {blank.returncode}: {blank.stdout}{blank.stderr}; the change is {change_state(sandbox)}")
    own = script(sandbox, LANDING, "abandon", "1", "  taken over by another task ", cwd=tree, claude=["--name", "probe-worker"])
    entry = sandbox.change(1)
    if own.returncode or entry["state"] != "CLOSED" or entry.get("mergedAt") or entry.get("reason") != "taken over by another task" \
            or entry.get("headRefOid") != sandbox.git("rev-parse", "probe-worker").strip() or not re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+(Z|[+-]\d\d:?\d\d)", entry.get("closedAt", "")):
        return replay_probe.fail(f"its own worker's close exited {own.returncode}: {own.stdout}{own.stderr}; the change is {entry}")
    again = script(sandbox, LANDING, "abandon", "1", "taken over by another task", cwd=tree, claude=["--name", "probe-worker"])
    if again.returncode != 1 or "change 1 is closed" not in again.stderr:
        return replay_probe.fail(f"a second close of the closed change exited {again.returncode}: {again.stdout}{again.stderr}")
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "change 1 is closed" not in run.stderr or bases(sandbox) != before:
        return replay_probe.fail(f"a merge of the closed change exited {run.returncode}: {run.stdout}{run.stderr}; the bases moved {before} -> {bases(sandbox)}")
    return 0


def case_gathered(work):
    sandbox = setup(work)
    lead = {"claude": ["--name", "lead-worker"]}
    trees = [pathlib.Path(script(sandbox, LANDING, "add", name, "main", check=True).stdout.strip()) for name in ("lead-worker", "mate-worker")]
    for n, tree in enumerate(trees, 1):
        commit_in(sandbox, tree, f"part{n}.txt", f"{n}\n", f"part {n}")
    sandbox.git("merge", "-q", "--no-edit", "mate-worker", cwd=trees[0])
    body = replay_probe.write_text(sandbox.work, "body.md", "Both parts.\n")
    script(sandbox, LANDING, "change", "lead-worker", "Probe both (task 1) (task 2)", body, cwd=trees[0], check=True, **lead)
    judge(sandbox, trees[0], "1")
    before = bases(sandbox)[0]
    run = script(sandbox, LANDING, "merge", "1", rev(sandbox, trees[0], "HEAD"), cwd=trees[0], **lead)
    files, new = sorted(path.name for path in sandbox.repository.glob("part*")), sandbox.git("rev-list", "--count", f"{before}..main", cwd=sandbox.repository).strip()
    put = sandbox.python(LANDING, "remove", "mate-worker", cwd=sandbox.repository, claude=None)
    if run.returncode or files != ["part1.txt", "part2.txt"] or new != "1" or put.returncode or trees[1].exists() or rev(sandbox, sandbox.repository, "refs/heads/mate-worker"):
        return replay_probe.fail(f"two workers' parts on one branch: {run.returncode} {run.stderr}; {files}, {new} commits; {put.stdout}{put.stderr}")
    return 0


def case_strategy(work):
    sandbox = setup(work, remote=False)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    tier = re.search(r"\*\*Judge tier\*\*: `(\w+)`, `(\w+)`(?:; under (\d+) changed lines, `(\w+)`, `(\w+)`)?", (SCRIPTS.parent / "references/check/code.md").read_text())
    whole = tier.group(1, 2)
    commit_in(sandbox, tree, "tool.py", "print(1)\n" * (int(tier[3] or 2) - 1), "tool")  # the largest change still under the line's number
    sandbox.init(tree / "lib" / "nested")
    (tree / "gone").symlink_to(work / "missing")
    locked = tree / "locked.py"
    for large, (name, effort) in enumerate((tier.group(4, 5) if tier[3] else whole, whole)):
        if large:
            replay_probe.write_text(tree, locked.name, "print(2)\n").chmod(0)
        run = script(sandbox, LANDING, "strategy", cwd=tree)
        if run.returncode or "Strategy: check/code.md." not in run.stdout or f"start the judge at `{name}` (`{policy.TIERS[name]}`), `{effort}`." not in run.stdout:
            locked.unlink(missing_ok=True)
            return replay_probe.fail(f"the pick at `{name}`, `{effort}` exited {run.returncode}: {run.stdout}{run.stderr}")
    locked.unlink()
    return 0


def case_brief(work):
    sandbox = setup(work, remote=False)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "tool.py", "print(1)\n", "tool")
    body = replay_probe.write_text(work, "body.md", "Probe.\n")
    brief = lambda: next(line for line in script(sandbox, LANDING, "strategy", cwd=tree, check=True).stdout.splitlines() if line.startswith("brief: "))
    shown = [brief()]
    script(sandbox, LANDING, "change", sibling(sandbox, tree, 2), "Probe another branch", body, cwd=tree, check=True)
    script(sandbox, LANDING, "change", "probe-worker", "Probe an abandoned change", body, cwd=tree, check=True)
    script(sandbox, LANDING, "abandon", "2", "probe", cwd=tree, claude=["--name", "probe-worker"], check=True)
    commit_in(sandbox, tree, "tool.py", "print(2)\n", "again")
    script(sandbox, LANDING, "change", "probe-worker", "Probe the brief", body, cwd=tree, check=True)
    shown.append(brief())
    heads = []
    for n in range(2):
        commit_in(sandbox, tree, "tool.py", f"print({n + 3})\n", f"round {n}")
        heads.append(rev(sandbox, tree, "HEAD"))
        judge(sandbox, tree, 3, *([] if n else ["code-fault"]))
        shown.append(brief())
    commit_in(sandbox, tree, "note.md", "a note\n", "note")
    script(sandbox, LANDING, "verdict", "--since", heads[1], "--change", "3", cwd=tree, check=True)  # an approval carried on is no round
    shown.append(brief())
    ends = ["judge-<round>/. Strategy: check/code.md.", "read 3` shows. Judge folder: <scratchpad>/judge-1/. Strategy: check/code.md.",
            *(f"read 3` shows. Judge folder: <scratchpad>/judge-{n + 2}/. Strategy: check/code.md. Last judged: {heads[n]}." for n in (0, 1, 1))]
    turn = " Run what keeps the cores busy for minutes, such as a whole runner, as `take-turn machine -- <command>` in the background, one at a time."
    return 0 if all(turn in line for line in shown) and all(map(str.endswith, (line.replace(turn, "").split(" Sweep log: ")[0] for line in shown), ends)) and "judge <the pull request's url" in shown[0] else replay_probe.fail(f"the briefs: {shown}")


def judge(sandbox, tree, change, *gaps, head=None, check=True):
    """The judge's `use-landing.py verdict` call keeping its verdict on CHANGE at HEAD, by default the tree's."""
    return script(sandbox, LANDING, "verdict", *gaps, "--change", change, "--head", head or rev(sandbox, tree, "HEAD"), "--base", noted(sandbox, change), cwd=tree, check=check)


def case_pull_request(work):
    sandbox = setup(work)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    approved = rev(sandbox, tree, "HEAD")
    sandbox.environment["GH_REPO"] = "probe/probe"
    pull = "[ \"$1 $2 $3\" = 'pr view {}' ] && echo '{{\"title\": \"Probe\", \"body\": \"\", \"baseRefName\": \"main\", \"headRefName\": \"{}\"}}' && exit 0\n"
    replay_probe.write_text(sandbox.bin, "gh", "#!/bin/sh\n" + pull.format(9, "probe-worker") + pull.format(7, "a-branch-not-fetched") + "exit 1\n").chmod(0o755)
    commit_in(sandbox, tree, "notes.md", "a note\n", "a document fix")
    document = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "9", cwd=tree)
    gaps = script(sandbox, LANDING, "verdict", "document", "--change", "9", "--head", approved, "--base", rev(sandbox, tree, "main"), cwd=tree)
    commit_in(sandbox, tree, "b.txt", "work, fixed\n", "a code fix")
    code = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "9", cwd=tree)
    unknown = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "8", cwd=tree)
    elsewhere = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "9")
    unfetched = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "7", cwd=tree)
    said = [(done.returncode, done.stdout.split("\n", 1)[0]) for done in (document, gaps, code, unknown, elsewhere, unfetched)]
    if said != [(0, "merge"), (0, "approve"), (0, "judge again"), (1, ""), (1, ""), (0, "judge again")] or "run it in the worktree of probe-worker" not in elsewhere.stderr or sandbox.change(1) or "as policy-worker.md's Filing bar says" not in code.stdout:
        return replay_probe.fail(f"the verdicts on pull request 9 and on no change 8 were {said}: {[done.stderr for done in (document, gaps, code, unknown, elsewhere, unfetched)]}")
    return 0


def case_brief_sweep(work):
    sandbox = setup(work, remote=False)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    brief = lambda: next(line for line in script(sandbox, LANDING, "strategy", cwd=tree, check=True).stdout.splitlines() if line.startswith("brief: "))
    commit_in(sandbox, tree, "note.md", "a note\n", "a document alone")
    plain = brief()
    commit_in(sandbox, tree, "tool.py", "print(1)\n", "tool")
    first, head = brief(), rev(sandbox, tree, "HEAD")
    commit_in(sandbox, tree, "tool.py", "print(2)\n", "again")
    words = " printed to, or drop this sentence>; where its `sweep of` line names the head you judge, and after `changed since` no sha but your `Last judged:`, run no sweep of your own."
    script(sandbox, LANDING, "change", "probe-worker", "Probe the brief", replay_probe.write_text(work, "body.md", "Probe.\n"), cwd=tree, check=True)
    filed, tip = brief(), rev(sandbox, tree, "HEAD")
    judge(sandbox, tree, 1, "code-fault")
    commit_in(sandbox, tree, "tool.py", "print(3)\n", "a mend")  # so the head to sweep is no longer the one last judged
    later, mended = brief(), rev(sandbox, tree, "HEAD")
    wrong = [name for name, right in {"a document has no sweep": "Sweep log" not in plain and plain.endswith("Strategy: check/instructions.md."),
                                     "code names the sweep of its head": first.endswith(f"Strategy: check/code.md. Sweep log: <the file your sweep of {head[:12]}" + words),
                                     "a new head is named, with a change filed": filed.endswith(f"Strategy: check/code.md. Sweep log: <the file your sweep of {tip[:12]}" + words) and "read 1` shows" in filed,
                                     "and in a later round": tip != mended and later.endswith(f"Last judged: {tip}. Sweep log: <the file your sweep of {mended[:12]}" + words)}.items() if not right]
    return replay_probe.fail(f"the brief's sweep: {wrong}: {plain} / {first} / {filed} / {later}") if wrong else 0


def case_taken_over(work):
    (work / "source+one").mkdir()  # a url quotes the `+`
    source, sandbox = setup(work / "source+one", remote=False), setup(work, remote=False)
    feature = [f"line_{n} = {n}\n" for n in range(40)]
    whole = "".join(feature)
    origin = pathlib.Path(script(source, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    (origin / "lib").mkdir()
    for name in ("clock", "limit", "bare"):
        commit_in(source, origin, f"lib/{name}.py", whole, name)
    commit_in(source, origin, "lib/image.bin", "\0one\n", "a binary file")
    url = script(source, LANDING, "change", "probe-worker", "Feature", replay_probe.write_text(source.work, "body.md", "Feature.\n"), cwd=origin, check=True).stdout.split()[-1]
    unjudged = rev(source, origin, "HEAD")
    judge(source, origin, 1, "code-fault")
    commit_in(source, origin, "lib/clock.py", whole + "last = 1\n", "mend")
    judge(source, origin, 1)
    approved = rev(source, origin, "HEAD")
    landed = merged(source, origin, approved).stdout.strip()

    (sandbox.repository / "tools").mkdir()
    commit_in(sandbox, sandbox.repository, "tools/clock.py", "guard = 1\nguard = 2\nguard = 3\n", "a file with a guard of its own")
    commit_in(sandbox, sandbox.repository, "tools/old.py", "".join(f"old_{n} = {n}\n" for n in range(60)), "a file far from the source")
    commit_in(sandbox, sandbox.repository, "tools/copy.py", whole.replace("line_3 = 3", "line_3 = 0") + "last = 1\n", "an older copy")
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    (tree / "lib").mkdir()
    commit_in(sandbox, tree, "tools/clock.py", whole + "last = 1\n", "the same file")
    commit_in(sandbox, tree, "lib/bare.py", whole, "the same file at the same path")
    commit_in(sandbox, tree, "tools/limit.py", "".join([*feature[:4], "clock = 5\n", "clock = 6\n", *feature[6:]]), "a changed file")
    commit_in(sandbox, tree, "tools/old.py", "line_0 = 0\n" + "".join(f"old_{n} = {n}\n" for n in range(1, 60)), "one line taken over")
    commit_in(sandbox, tree, "use.py", "import os\nmyclock = 1\nimport clock  # \f \u2028 and more\n", "a caller")
    base, head = rev(sandbox, tree, "main"), rev(sandbox, tree, "HEAD")
    paths = "lib/clock.py=tools/clock.py lib/bare.py lib/limit.py=tools/limit.py lib/clock.py=tools/old.py"
    script(sandbox, LANDING, "change", "probe-worker", "Probe", replay_probe.write_text(work, "body.md", "Probe.\n"), cwd=tree, check=True)

    texts = itertools.count()  # a change refuses the text it has

    def told(line, tree=tree, name="probe-worker", below="."):
        """What `strategy` prints before its brief, and the brief, with LINE in the text of the change on NAME."""
        script(sandbox, LANDING, "change", name, "Probe", replay_probe.write_text(work, "new.md", f"Probe {next(texts)}.\n\n{line}\n"), cwd=tree, check=True)
        said = script(sandbox, LANDING, "strategy", cwd=tree / below, check=True).stdout
        return said.partition("brief: ")[0], next(row for row in said.split("\n") if row.startswith("brief: "))
    plain = told("Nothing is named.")
    if "full judge" in plain[0] or "Taken from" in plain[1]:
        return replay_probe.fail(f"with no source: {plain}")
    for sha, below in ((approved, "."), (landed, "tools")):
        before, brief = told(f"Taken from: {url} {sha} {paths}", below=below)
        wanted = (f"Taken from: {url} at {sha}", "the same as approved: tools/clock.py, lib/bare.py;", "differing: tools/limit.py:5-6, tools/old.py:2-60;",
                  "taken out of what stood in their place: tools/clock.py, 3 lines, tools/old.py, 1 lines;", "changed beside them: use.py;", "calling them: use.py:3.")
        lost = [words for words in wanted if words not in brief]
        if "full judge" in before or not brief.startswith(plain[1]) or lost:
            return replay_probe.fail(f"the light brief at {sha} lacks {lost}: {before}{brief}")
        shown = "".join(replay_probe.sh("sh", "-c", command, cwd=tree / below, environment=sandbox.environment).stdout for command in re.findall(r"`((?:GIT_ALTERNATE[^`]+ )?git diff [^`]+)`", brief))
        if lost := [line for line in ("+clock = 5", "-line_4 = 4", "-guard = 2", "-old_0 = 0") if line not in shown] or head not in brief or base not in brief:
            return replay_probe.fail(f"the commands of the brief do not show {lost}: {brief}: {shown}")
    record = source.change(1)
    refused = {"accepted by the owner": (landed, {"accepted": {"text": "yes"}}, None), "landed with no approval": (landed, {"verdicts": record["verdicts"][:1]}, None),
               "sent back since": (approved, {"verdicts": [*record["verdicts"], {**record["verdicts"][0], "sha": landed}]}, None),
               "over the head of another change": (approved, {}, {**record, "number": 2, "state": "OPEN", "filedOid": unjudged, "headRefOid": None, "mergeOid": None, "verdicts": []})}
    for case, (sha, edit, other) in refused.items():
        source.put_change(1, {**record, **edit})
        if other:
            source.put_change(2, other)
        before, brief = told(f"Taken from: {url} {sha} {paths}")
        if "\nfull judge: " not in before or brief != plain[1]:
            return replay_probe.fail(f"{case}: {before}{brief}")
    source.put_change(1, record)
    full = {"a head sent back": f"{url} {unjudged} {paths}", "a head no judge read": f"{url} {rev(source, origin, 'main~1')} {paths}", "no store": f"{url.replace('/source%2Bone/', '/gone/')} {approved} {paths}",
            "no such change": f"{url[:-1]}7 {landed} {paths}", "a file its approval did not cover": f"{url} {landed} a.txt {paths}", "a file not there": f"{url} {landed} lib/clock.py=gone.py",
            "no form": f"{url} {paths}", "mostly different": f"{url} {landed} lib/limit.py=tools/limit.py"}
    for case, line in full.items():
        before, brief = told(f"Taken from: {line}")
        if "\nfull judge: " not in before or brief != plain[1]:
            return replay_probe.fail(f"{case}: {before}{brief}")
    renewed = pathlib.Path(script(sandbox, LANDING, "add", "copy-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, renewed, "tools/copy.py", whole + "last = 1\n", "the copy as approved")
    script(sandbox, LANDING, "change", "copy-worker", "Copy", work / "body.md", cwd=renewed, check=True)
    before, brief = told(f"Taken from: {url} {landed} lib/clock.py=tools/copy.py", renewed, "copy-worker")
    if "full judge" in before or "the same as approved: tools/copy.py;" not in brief or "in their place: tools/copy.py, 1 lines;" not in brief:
        return replay_probe.fail(f"an older copy brought up to the approved file: {before}{brief}")
    # lines put in as approved do not differ, whatever the file held before or lacks of the approved one
    commit_in(sandbox, renewed, "tools/copy.py", "".join(feature[:20]), "a part of the approved file")
    part = told(f"Taken from: {url} {landed} lib/clock.py=tools/copy.py", renewed, "copy-worker")
    own = whole.replace("line_3 = 3", "line_3 = 0").replace("line_9 = 9", "line_9 = 0")
    commit_in(sandbox, sandbox.repository, "tools/own.py", own.replace("line_20 = 20\nline_21 = 21\n", ""), "a copy with lines of its own")
    kept = pathlib.Path(script(sandbox, LANDING, "add", "kept-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, kept, "tools/own.py", own, "the copy brought up")
    script(sandbox, LANDING, "change", "kept-worker", "Kept", work / "body.md", cwd=kept, check=True)
    before, brief = told(f"Taken from: {url} {landed} lib/limit.py=tools/own.py", kept, "kept-worker")
    if "full judge" in part[0] or "full judge" in before or "differing: tools/own.py:4,10;" not in brief:
        return replay_probe.fail(f"a part of the approved file: {part}; a copy with lines of its own: {before}{brief}")
    commit_in(sandbox, kept, "beside.py", "own = 1\n" * 3, "more beside it than is taken")
    before, _ = told(f"Taken from: {url} {landed} lib/limit.py=tools/own.py lib/limit.py=tools/own.py", kept, "kept-worker")
    if "full judge: 3 of the 5 lines" not in before:
        return replay_probe.fail(f"a file named twice counts once: {before}")
    binary = pathlib.Path(script(sandbox, LANDING, "add", "binary-worker", "main", check=True).stdout.strip())
    for text, lines in (("\0two\n", 1), ("one\ntwo\n", 2)):  # a binary file, or text in the place of one, differs as a whole
        commit_in(sandbox, binary, "image.bin", text, "a file that is not the approved one")
        script(sandbox, LANDING, "change", "binary-worker", "Binary", work / "body.md", cwd=binary, check=True)
        before, _ = told(f"Taken from: {url} {landed} lib/image.bin=image.bin", binary, "binary-worker")
        if f"full judge: {lines} of the {lines} lines" not in before:
            return replay_probe.fail(f"{text!r} in place of an approved binary file: {before}")
    # an edited line counts once, so half of them is light and just over is not
    for name, file in (("half-worker", "half.py"), ("over-worker", "tools/old.py")):  # the second takes the place of a longer file
        half = pathlib.Path(script(sandbox, LANDING, "add", name, "main", check=True).stdout.strip())
        for there, lines, edited in (("limit", feature, 20), ("limit", feature, 21), ("clock", [*feature, "last = 1\n"], 20), ("clock", [*feature, "last = 1\n"], 21)):
            commit_in(sandbox, half, file, "".join(f"mine_{n} = 0\n" for n in range(edited)) + "".join(lines[edited:]), f"{edited} of {len(lines)} lines edited")
            script(sandbox, LANDING, "change", name, "Half", work / "body.md", cwd=half, check=True)
            before, brief = told(f"Taken from: {url} {landed} lib/{there}.py={file}", half, name)
            if (f"full judge: 21 of the {len(lines)} lines" in before) != (edited == 21) or ("Taken from" in brief) != (edited < 21):
                return replay_probe.fail(f"{edited} of {len(lines)} lines edited in {file}: {before}{brief}")
    return 0


def case_approved(work):
    sandbox = setup(work)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    approved, before = rev(sandbox, tree, "HEAD"), bases(sandbox)
    unkept = script(sandbox, LANDING, "verdict", cwd=tree)
    malformed = [script(sandbox, LANDING, "verdict", *tail, cwd=tree).returncode for tail in (["--change"], ["--change", "1"], ["--change", "1", "--head", approved], ["--change", "one", "--head", approved, "--base", approved])]
    run, unknown = merged(sandbox, tree, approved), merged(sandbox, tree, "0123456")
    if unkept.returncode or "Kept" in unkept.stdout or malformed != [2, 2, 2, 2] or unknown.returncode != 1 or run.returncode != 1 or "no judge approved" not in run.stderr \
            or bases(sandbox) != before:
        return replay_probe.fail(f"a merge no judge approved exited {run.returncode}: {run.stdout}{run.stderr}; a malformed call exited {malformed};"
                                 f" the bases moved {before} -> {bases(sandbox)}")
    judge(sandbox, tree, "1")
    sent_back = judge(sandbox, tree, "1", "code-fault")  # the newest verdict at a head counts
    run = merged(sandbox, tree, approved)
    if f"Kept on change 1 at {approved}." not in sent_back.stdout or run.returncode != 1 or "no judge approved" not in run.stderr:
        return replay_probe.fail(f"a head sent back: the verdict said {sent_back.stdout!r}, its merge exited {run.returncode}: {run.stderr}")
    judge(sandbox, tree, "1", "form")
    commit_in(sandbox, tree, "b.txt", "work, fixed\n", "a fix a judge must read")
    fixed = rev(sandbox, tree, "HEAD")
    again = script(sandbox, LANDING, "verdict", "--since", approved, "--change", "1", cwd=tree, check=True)
    run = merged(sandbox, tree, fixed)
    stale = judge(sandbox, tree, "1", head=approved, check=False)  # a verdict on a head the tip has moved past
    judge(sandbox, tree, "1", "code-fault")
    carried = script(sandbox, LANDING, "verdict", "--since", fixed, "--change", "1", cwd=tree)
    if not again.stdout.startswith("judge again") or run.returncode != 1 or "no judge approved" not in run.stderr or stale.returncode != 1 or carried.returncode != 1:
        return replay_probe.fail(f"the unjudged fix: the verdict said {again.stdout!r}, its merge exited {run.returncode}: {run.stderr};"
                                 f" a verdict on the moved head exited {stale.returncode}, carrying a head sent back {carried.returncode}")
    run = merged(sandbox, tree, approved[:12])  # a short sha names the approved head as its whole one does
    landed = rev(sandbox, sandbox.repository, "main")
    if run.returncode or replay_probe.sh("git", "show", f"{landed}:b.txt", cwd=sandbox.repository, environment=sandbox.environment).stdout != "work\n":
        return replay_probe.fail(f"the approved head before the fix: merge exited {run.returncode}: {run.stdout}{run.stderr}")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    replay_probe.write_text(sandbox.work, "body.md", "Probe the fix. Closes #2.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe the fix", sandbox.work / "body.md", cwd=tree, check=True)
    judge(sandbox, tree, "2")
    judged = rev(sandbox, tree, "HEAD")
    commit_in(sandbox, tree, "notes.md", "a note\n", "a document fix")
    noted = rev(sandbox, tree, "HEAD")
    sandbox.git("checkout", "-q", "--detach", judged, cwd=tree)
    elsewhere = script(sandbox, LANDING, "verdict", "--since", judged, "--change", "2", cwd=tree)  # read at the judged head, not at the tip it would carry to
    sandbox.git("checkout", "-q", "probe-worker", cwd=tree)
    carried = script(sandbox, LANDING, "verdict", "--since", judged, "--change", "2", cwd=tree, check=True)
    replay_probe.write_text(tree, "b.txt", "work, rewritten\n")
    sandbox.git("commit", "-q", "-a", "--amend", "--no-edit", cwd=tree)
    rewritten = merged(sandbox, tree, noted, "2")  # the tip neither follows the approved head nor has its diff
    sandbox.git("reset", "-q", "--hard", noted, cwd=tree)
    commit_in(sandbox, sandbox.repository, "c.txt", "the base moves\n", "base")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    rebased = rev(sandbox, tree, "HEAD")
    run = merged(sandbox, tree, noted, "2")  # the rebased tip has the approved diff
    took = sandbox.change(2).get("headRefOid")
    if elsewhere.returncode != 1 or "run it in the worktree of probe-worker" not in elsewhere.stderr or not carried.stdout.startswith("merge") or rewritten.returncode != 1 or "judge the tip again" not in rewritten.stderr \
            or run.returncode or took != rebased:
        return replay_probe.fail(f"the document fix: read elsewhere exited {elsewhere.returncode}, the verdict said {carried.stdout!r}, a rewritten tip's merge"
                                 f" exited {rewritten.returncode}: {rewritten.stderr}; the rebased tip's merge exited {run.returncode}, taking {took} for {rebased}:"
                                 f" {run.stderr}")
    sandbox.git("branch", "probe-gone", "main", cwd=sandbox.repository)
    script(sandbox, LANDING, "change", "probe-gone", "Probe a gone branch", sandbox.work / "body.md", cwd=tree, check=True)
    gone = rev(sandbox, sandbox.repository, "probe-gone")
    judge(sandbox, tree, "3", head=gone)
    sandbox.git("branch", "-D", "probe-gone", cwd=sandbox.repository)
    calls = [judge(sandbox, tree, "3", head="0123456", check=False), merged(sandbox, tree, gone, "3")]  # the branch was deleted after its approval
    if [call.returncode for call in calls] != [1, 1] or any("Traceback" in call.stderr for call in calls):
        return replay_probe.fail(f"a deleted branch: {[(call.returncode, call.stderr[-300:]) for call in calls]}")
    closed = judge(sandbox, tree, "2", check=False)  # change 2 merged above
    lines = ["p\n"] * 9 + ["q\n"] + ["p\n"] * 10
    commit_in(sandbox, sandbox.repository, "x.txt", "".join(lines), "twenty lines")
    shifted = pathlib.Path(script(sandbox, LANDING, "add", "probe-lines", "main", check=True).stdout.strip())
    commit_in(sandbox, shifted, "x.txt", "".join(lines[:4] + ["z\n"] + lines[5:]), "line 5")
    script(sandbox, LANDING, "change", "probe-lines", "Probe moved lines", sandbox.work / "body.md", cwd=shifted, check=True)
    seen = rev(sandbox, shifted, "HEAD")
    judge(sandbox, shifted, "4")
    sandbox.git("reset", "-q", "--hard", "HEAD~1", cwd=shifted)
    commit_in(sandbox, shifted, "x.txt", "".join(lines[:14] + ["z\n"] + lines[15:]), "line 15, the same hunk but its line numbers")
    moved, named = merged(sandbox, shifted, seen, "4"), merged(sandbox, shifted, "refs/heads/probe-lines", "4")
    if closed.returncode != 1 or closed.stdout or any(run.returncode != 1 or "judge the tip again" not in run.stderr for run in (moved, named)):
        return replay_probe.fail(f"a verdict on a merged change exited {closed.returncode}, printing {closed.stdout!r}; a tip whose hunk differs from the"
                                 f" approved one only in its line numbers merged with exit {moved.returncode}: {moved.stderr}; a merge naming the branch, not a sha, exited {named.returncode}: {named.stderr}")
    return 0


def case_draft(work):
    sandbox = setup(work)
    named = {"claude": ["--name", "probe-worker"]}
    body = replay_probe.write_text(sandbox.work, "task.md", replay_probe.BODY)
    other, task = [script(sandbox, BOARD, "file", "--title", title, "--body", body, check=True, **named).stdout.strip() for title in ("Probe the part", "Probe the draft")]
    script(sandbox, BOARD, "comment", task, "--blocked", "which order", "--option", "ok: the first", "--option", "no: the second", check=True, **named)
    asked = script(sandbox, BOARD, "comment", task, "--blocked", "which layout", "--asks", "owner", "--option", "ok: the first", "--option", "no: the second", check=True, **named).stdout.strip()
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    script(sandbox, LANDING, "change", "probe-worker", "Probe draft " + " ".join(f"(task {url.rsplit('/', 1)[1]})" for url in (other, task)), replay_probe.write_text(sandbox.work, "body.md", "Probe.\n"), cwd=tree, check=True)
    judge(sandbox, tree, "1")
    head, before = rev(sandbox, tree, "HEAD"), bases(sandbox)
    refused = [merged(sandbox, tree, head)]
    script(sandbox, BOARD, "decide", task, "--decision", "take the first layout", "--answers", asked, claude=["--name", "probe-manager"])
    sandbox.put_change(1, {**sandbox.change(1), "title": "Probe draft", "body": f"Task: {task}\n"})  # the other way a change cites its task
    refused.append(merged(sandbox, tree, head))
    if any(run.returncode != 1 or asked not in run.stderr for run in refused) or bases(sandbox) != before:
        return replay_probe.fail(f"merges of a draft with an open question to the owner: {[(run.returncode, run.stderr) for run in refused]}")
    owner, words = sandbox.decider("owner", "the first one")
    done = sandbox.python(BOARD, "decide", task, "--decision", "take the first layout", "--answers", asked, *words, **owner)
    run = merged(sandbox, tree, head)
    if done.returncode or run.returncode or bases(sandbox) != (run.stdout.strip(),) * 2:
        return replay_probe.fail(f"the answered draft: {done.stderr}{run.returncode}: {run.stderr}")
    return 0


def case_fix_count(work):
    sandbox = setup(work)
    tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change.\n")
    for n, title in enumerate(("Part (task 7)", "Part again (task 7)", "Other part (task 8)")):
        script(sandbox, LANDING, "change", sibling(sandbox, tree, n), title, sandbox.work / "body.md", cwd=tree, check=True)
    said = []
    # each round judges a new head, except one the judge keeps twice
    for round_, (change, gap) in enumerate((("1", "code-fault"), ("3", "code-fault"), ("1", "not-run"), ("1", "not-run"), ("3", "code-fault"),
                                            ("2", "form"), ("2", "failed-scenario"), ("2", "form"), ("2", "code-fault"))):
        if round_ != 3:
            commit_in(sandbox, tree, "b.txt", f"work {round_}\n", f"round {round_}")
        said.append(judge(sandbox, tree, change, gap, head=rev(sandbox, tree, sibling(sandbox, tree, int(change) - 1))).stdout)  # the judge reads the change's tip
        if round_ == 4:  # a closed change's verdicts still count
            script(sandbox, LANDING, "abandon", "1", "refiled", cwd=tree, claude=["--name", "probe-worker"], check=True)
    due = [[line for line in out.splitlines() if line.startswith("BLOCKED due")] for out in said]
    counts = ((7, 1), (8, 1), (7, 2), (7, 2), (8, 2), None, (7, 3), None, (7, 4))  # each round's task and its `fix` heads so far; `form` asks for no fix
    if due != [[f"BLOCKED due: a judge returned fix {of[1]} times on #{of[0]}; name what removes their cause; ask your manager by BLOCKED:"] if of and of[1] >= policy.FIX_VERDICTS else [] for of in counts]:
        return replay_probe.fail(f"the BLOCKED due lines of each verdict were {due}")
    # a change citing two tasks counts for each, and a head one of them already counts, on another of its changes, counts once
    script(sandbox, LANDING, "abandon", "2", "refiled", cwd=tree, claude=["--name", "probe-worker"], check=True)
    sandbox.git("branch", "-f", "probe-worker-3", "probe-worker-1", cwd=tree)
    script(sandbox, LANDING, "change", "probe-worker-3", "Joint part (task 7) (task 8)", sandbox.work / "body.md", cwd=tree, check=True)
    joint = sorted(line for line in judge(sandbox, tree, "4", "code-fault", head=rev(sandbox, tree, "probe-worker-3")).stdout.splitlines() if line.startswith("BLOCKED due"))
    if joint != [f"BLOCKED due: a judge returned fix {count} times on #{task}; name what removes their cause; ask your manager by BLOCKED:" for count, task in ((3, 8), (4, 7)) if count >= policy.FIX_VERDICTS]:
        return replay_probe.fail(f"the BLOCKED due lines of a change citing two tasks were {joint}")
    return 0


def case_finder(work):
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    urls = "git+file:///x/refs/teamwork-blackboard/team/"
    for number, joint in ((2, ";"), (3, ",")):
        replay_probe.write_text(sandbox.work, "joined.md", f"Task: {urls}{number}{joint}{urls}9\n")
        script(sandbox, LANDING, "change", sibling(sandbox, tree, number), "Joined urls", sandbox.work / "joined.md", cwd=tree, check=True)
    found = [[int(line.rsplit("/", 1)[-1]) for line in script(sandbox, LANDING, "find", task, cwd=tree, check=True).stdout.split()] for task in ("2", "3", "9")]
    if found != [[2], [3], []]:
        return replay_probe.fail(f"`find` of 2, 3 and 9 over urls joined by `;` and `,` listed {found}")
    for n in range(4, 11):  # change 10's file name sorts before change 2's
        script(sandbox, LANDING, "change", sibling(sandbox, tree, n), "Later part (task 2)", sandbox.work / "joined.md", cwd=tree, check=True)
    listed = [int(line.rsplit("/", 1)[-1]) for line in script(sandbox, LANDING, "find", "2", cwd=tree, check=True).stdout.split()]
    if listed != [2, 4, 5, 6, 7, 8, 9, 10]:
        return replay_probe.fail(f"`find 2` listed {listed}, not in the changes' order")
    outside = work / "outside"
    outside.mkdir()
    run = script(sandbox, LANDING, "find", "2", cwd=outside)
    if run.returncode != 1 or run.stdout or "inside the repository" not in run.stderr:
        return replay_probe.fail(f"`find` outside a repository exited {run.returncode}: {run.stdout}{run.stderr}")
    return 0


def case_old_record(work):
    """A change record from before verdicts were kept, which holds no `verdicts`, read by `remove` and `find` as one with none; every record older than 2026-12-02 is so."""
    sandbox = setup(work)
    worker(sandbox)
    entry = sandbox.change(1)
    del entry["verdicts"]
    entry["state"] = "CLOSED"  # `pulls("closed")`, which `remove` and the heartbeat read, reads every closed one
    sandbox.put_change(1, entry)
    runs = [script(sandbox, LANDING, *args, cwd=sandbox.repository) for args in (("find", "1"), ("remove", "probe-worker"))]
    if any("Traceback" in run.stderr or "verdicts" in run.stderr for run in runs):
        return replay_probe.fail("an old record broke " + "; ".join(run.stderr.strip()[-200:] for run in runs))
    return 0


def case_release(work):
    sandbox = setup(work)
    (sandbox.repository / ".github").mkdir()
    replay_probe.write_text(sandbox.repository, ".github/plan-release.py",
                            "import pathlib, sys, time\ntime.sleep(5)\npathlib.Path(sys.argv[3], 'version.txt').write_text('1\\n')\nprint('probe-v1')\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "a release hook")
    sandbox.git("push", "-q", "origin", "main")
    tree, head = worker(sandbox)
    sandbox.environment["TEAMWORK_TOOL_TIMEOUT"] = "3"
    run = merged(sandbox, tree, head)
    written, tags = replay_probe.sh("git", "show", "main:version.txt", cwd=sandbox.repository, environment=sandbox.environment, check=False).stdout, sandbox.git("tag", cwd=sandbox.origin)
    if run.returncode or written != "1\n" or tags.split() != ["probe-v1"]:
        return replay_probe.fail(f"a merge with a release hook exited {run.returncode}: {run.stderr.strip()[-200:]}; main holds {written!r}, origin the tags {tags.split()}")
    return 0


# each process it starts leaves a file named by its pid; `true` ends unread, so it is no process the landing ends
HANGING = """import os, pathlib, signal, subprocess, sys, time
if sys.argv[1:2] == ["--when"]:
    sys.exit(2)
folder, role = pathlib.Path({folder!r}), sys.argv[1]
def start(*_):
    (folder / str(subprocess.Popen(["sleep", "600"]).pid)).touch()
def clean(*_):
    (folder / "cleaned").touch()
    start()
    time.sleep(1.5)  # long enough to be seen as the parent of what it started
    sys.exit()
if role == "goes-on":
    signal.signal(signal.SIGTERM, start)
elif role == "cleans":
    signal.signal(signal.SIGTERM, clean)
elif role == "ends":
    start()
else:
    for name in ("goes-on", "cleans", "ends"):
        child = subprocess.Popen([sys.executable, __file__, name], stdout=subprocess.PIPE, start_new_session=name == "cleans")
        child.stdout.readline()
        (folder / str(child.pid)).touch()
    (folder / str(os.getpid())).touch()
    ended = subprocess.Popen(["true"])
print(flush=True)
while True:
    time.sleep(600)
"""
# the command as a session runs it, its hooks' limits cut to the tool limit alone
SHORT = "import runpy, sys; sys.argv = sys.argv[1:]; sys.path.insert(0, sys.argv.pop(0)); import landing; landing.CHECK_SECONDS *= 0; landing.RELEASE_SECONDS *= 0; runpy.run_path(sys.argv[0], run_name='__main__')"


def alive(pid):
    return subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout.strip()[:1] not in ("", "Z")


def hang(work, hook):
    """What differed when HOOK ran past its limit in a merge, else None."""
    folder = work / hook / "started"
    folder.mkdir(parents=True)
    sandbox = setup(work / hook)
    (sandbox.repository / ".github").mkdir()
    commit_in(sandbox, sandbox.repository, f".github/{hook}", HANGING.format(folder=str(folder)), "a hanging hook")
    sandbox.git("push", "-q", "origin", "main")
    tree, head = worker(sandbox)
    commit_in(sandbox, sandbox.repository, "c.txt", "moved\n", "the base moves")  # the merge check runs only onto a moved base
    sandbox.git("push", "-q", "origin", "main")
    before = bases(sandbox)
    sandbox.environment["TEAMWORK_TOOL_TIMEOUT"] = "4"
    run = sandbox.run(sandbox.command([sys.executable, "-c", SHORT, replay_probe.PLUGIN / "lib", LANDING, "merge", "1", head], claude=["--name", "probe-worker"]), cwd=tree)
    started = [path.name for path in folder.glob("[0-9]*")]
    replay_probe.until(lambda: not any(map(alive, started)), 2)  # a killed one at nice 10 takes a moment to go under load; one that was missed sleeps on for minutes
    left = [pid for pid in started if alive(pid)]
    for pid in left:
        subprocess.run(["kill", "-9", pid])
    if len(started) != 7 or left or not (folder / "cleaned").exists() or run.returncode != 1 or "it and the 6 processes below it were ended" not in run.stderr or bases(sandbox) != before:
        return f"{hook} past its limit: exit {run.returncode}, started {started}, still alive {left}, cleaned {(folder / 'cleaned').exists()}, main {before} then {bases(sandbox)}: {run.stderr.strip()[-300:]}"
    return None


def outlived(work):
    """What differed when a tool call other than a hook ran past its limit, else None: the server it started lives on."""
    code = f"import sys; sys.path.insert(0, {str(replay_probe.PLUGIN / 'lib')!r}); import shell; shell.run(['sh', '-c', 'sleep 600 >/dev/null 2>&1 & echo $! >{work}/server; wait'])"
    run = subprocess.run([sys.executable, "-c", code], env={**os.environ, "TEAMWORK_TOOL_TIMEOUT": "1"}, capture_output=True, text=True)
    server = (work / "server").read_text().strip()
    lives = alive(server)
    subprocess.run(["kill", "-9", server], capture_output=True)
    return None if lives and "NoAnswer" in run.stderr else f"a tool call past its limit: its server alive {lives}: {run.stderr.strip()[-200:]}"


def case_hook_timeout(work):
    with concurrent.futures.ThreadPoolExecutor() as pool:  # each waits out its own limit
        waits = [pool.submit(hang, work, hook) for hook in ("check-merge.py", "plan-release.py")] + [pool.submit(outlived, work)]
        differed = [said for wait in waits if (said := wait.result())]
    return replay_probe.fail("; ".join(differed)) if differed else 0


RELEASE = """import json, pathlib, subprocess, sys
held = {rev: json.loads(subprocess.run(["git", "show", rev + ":part/.claude-plugin/plugin.json"], capture_output=True, text=True).stdout) for rev in sys.argv[1:3]}
base, merge = (held[rev] for rev in sys.argv[1:3])
if base["version"] != merge["version"]:
    sys.exit("the merge does not hold the base's version")
path = pathlib.Path(sys.argv[3], "part/.claude-plugin/plugin.json")
path.parent.mkdir(parents=True)
path.write_text(json.dumps({**merge, "version": "1.0.2"}, indent=2) + "\\n")
print("part-v1.0.2")
"""


def case_version_line(work):
    def manifest(version, name="part", license="MIT"):
        return json.dumps({"name": name, "version": version, "description": "what a part does", "author": {"version": "x"}, "keywords": [], "license": license}, indent=2) + "\n"

    def landed(folder, hook=True, theirs=None, ours=None):
        """(the merge's run, whether both mains stayed, the repository) of a change setting version 1.1.0 over a base that went on to 1.0.1, with `overlaps` and the heartbeat warning of just what the merge refuses; THEIRS and OURS are further edits."""
        folder.mkdir()
        sandbox = setup(folder)
        (sandbox.repository / "part/.claude-plugin").mkdir(parents=True)
        (sandbox.repository / ".github").mkdir()
        if hook:
            replay_probe.write_text(sandbox.repository, ".github/plan-release.py", RELEASE)
        commit_in(sandbox, sandbox.repository, "part/.claude-plugin/plugin.json", manifest("1.0.0"), "a plugin")
        sandbox.git("push", "-q", "origin", "main")
        tree = pathlib.Path(script(sandbox, LANDING, "add", "probe-worker", "main", check=True).stdout.strip())
        replay_probe.write_text(tree, "a.txt", "work\n")
        replay_probe.write_text(tree, "part/work.txt", "work\n")
        commit_in(sandbox, tree, "part/.claude-plugin/plugin.json", manifest("1.1.0", **(theirs or {})), "work")
        script(sandbox, LANDING, "change", "probe-worker", "Probe change", replay_probe.write_text(folder, "body.md", "Probe change. Closes #1.\n"), cwd=tree, check=True)
        head = rev(sandbox, tree, "HEAD")
        script(sandbox, LANDING, "verdict", "--change", "1", "--head", head, "--base", noted(sandbox, "1"), cwd=tree, check=True)
        ours = dict(ours or {})
        if "a" in ours:
            replay_probe.write_text(sandbox.repository, "a.txt", ours.pop("a"))
        commit_in(sandbox, sandbox.repository, "part/.claude-plugin/plugin.json", manifest("1.0.1", **{"license": "ISC", **ours}), "the base goes on")
        sandbox.git("push", "-q", "origin", "main")
        before = bases(sandbox)
        told = sandbox.evaluate("import json, landing; print(json.dumps(landing.conflicts(1)))", cwd=tree)  # the heartbeat's `rebase` line
        warned = "conflicts with it" in script(sandbox, LANDING, "overlaps", cwd=tree, check=True).stdout
        run = merged(sandbox, tree, head)
        if not warned == told == (run.returncode != 0):
            raise RuntimeError(f"{folder.name}: `overlaps` names a conflict with the base: {warned}, the heartbeat: {told}, and the merge exited {run.returncode}: {run.stderr}")
        return run, bases(sandbox) == before, sandbox.repository
    run, _, repository = landed(work / "alone")
    held = json.loads((repository / "part/.claude-plugin/plugin.json").read_text())
    if run.returncode or (held["version"], held["license"], held["author"]) != ("1.0.2", "ISC", {"version": "x"}) or (repository / "a.txt").read_text() != "work\n":
        return replay_probe.fail(f"a clash of versions alone exited {run.returncode}: {run.stderr.strip()[-300:]}; main holds {held}")
    for label, options in {"another line": {"theirs": {"name": "one"}, "ours": {"name": "two"}}, "another file": {"ours": {"a": "base goes on\n"}}, "no hook": {"hook": False}}.items():
        run, stayed, _ = landed(work / label.replace(" ", "-"), **options)
        if run.returncode != 1 or "conflicts with main" not in run.stderr or not stayed:
            return replay_probe.fail(f"a clash with {label} exited {run.returncode}, mains unmoved {stayed}: {run.stderr.strip()[-300:]}")
    return 0


def case_version_trees(work):
    """What `landing.merged_tree` settles, by one repository per row: the files at the fork, on the base and in the change, and what the merge then holds, None when refused."""
    part, other, nested = (f"{folder}/.claude-plugin/plugin.json" for folder in ("part", "other", "part/fixtures/p"))

    def held(version, license="MIT", end="\n", **more):
        return (json.dumps({"name": "part", "version": version, "description": "what a part does", "license": license, **more}, indent=2) + "\n").replace("\n", end)
    clash = {part: held("1.0.0")}, {part: held("1.0.1")}, {part: held("1.1.0"), "part/a": "work\n"}
    lines = "".join(f"line {n}\n" for n in range(20))
    split = {"d/1": lines, "d/2": lines + "2\n"}, {"d/1": None, "d/2": None, "e/1": lines, "f/2": lines + "2\n"}, {"d/new": "new\n"}
    in_way = {"d/1": lines}, {"d/1": None, "e/1": lines, "e/new": "base\n"}, {"d/new": "new\n"}
    both = lambda one, two: [{**a, **b} for a, b in zip(one, two)]
    rows = {
        "a clash alone": (*clash, {part: held("1.0.1"), "part/a": "work\n"}),
        "each side edits another line": ({part: held("1.0.0")}, {part: held("1.0.1", "ISC")}, {part: held("1.1.0", keywords=["k"])}, None),
        "a line far from it": ({part: held("1.0.0", keywords=["k"])}, {part: held("1.0.1")[:-3] + ',\n  "keywords": [\n    "k"\n  ]\n}\n'}, {part: held("1.1.0", keywords=["w"])},
                               {part: held("1.0.1", keywords=["w"])}),
        "line ends of a CRLF file": ({part: held("1.0.0", end="\r\n")}, {part: held("1.0.1", end="\r\n")}, {part: held("1.1.0", "ISC", end="\r\n")},
                                     {part: held("1.0.1", "ISC", end="\r\n")}),
        "a nested version the change edits": ({part: held("1.0.0", author={"version": "x"})}, {part: held("1.0.1", author={"version": "x"})}, {part: held("1.1.0", author={"version": "y"})},
                                              {part: held("1.0.1", author={"version": "y"})}),
        "two plugins": (*both(clash, ({other: held("1.0.0")}, {other: held("1.0.2")}, {other: held("3.0.0"), "other/a": "work\n"})), {part: held("1.0.1"), other: held("1.0.2")}),
        "a version the base left alone": (*both(clash, ({other: held("1.0.0")}, {}, {other: held("3.0.0")})), {part: held("1.0.1"), other: held("3.0.0")}),
        "nothing but the version": ({part: held("1.0.0")}, {part: held("1.0.1")}, {part: held("2.0.0"), "a.txt": "work\n"}, None),
        "a nested manifest": ({nested: held("1.0.0")}, {nested: held("1.0.1")}, {nested: held("1.1.0"), "part/a": "work\n"}, None),
        "a nested manifest edited elsewhere too": ({nested: held("1.0.0")}, {nested: held("1.0.1")}, {nested: held("1.1.0", "ISC")}, None),
        "two fork points": (*clash, None),
        "a clash and a nested one": (*both(clash, ({nested: held("1.0.0")}, {nested: held("1.0.1")}, {nested: held("1.1.0")})), None),
        "a nested object's version first": ({part: '{"author": {"version": "1"}, "version": "1.0.0"}\n'}, {part: '{"author": {"version": "1"}, "version": "1.0.1"}\n'},
                                            {part: '{"author": {"version": "1"}, "version": "1.1.0"}\n', "part/a": "work\n"}, None),
        "a nested version moved to the front": ({part: held("1.0.0", author={"version": "x"})}, {part: held("1.0.1", author={"version": "x"})},
                                                {part: '{\n  "author": {\n    "version": "x"\n  },\n' + held("1.1.0")[2:], "part/a": "work\n"}, None),
        "a manifest that is no JSON": ({part: held("1.0.0")}, {part: held("1.0.1")}, {part: held("1.1.0")[:-3], "part/a": "work\n"}, None),
        "a split folder": (*split, None), "a clash and a split folder": (*both(clash, split), None),
        "a file in a moved folder's way": (*in_way, None), "a clash and a file in the way": (*both(clash, in_way), None),
        "a removed plugin": ({part: held("1.0.0")}, {part: held("1.0.1")}, {part: None}, None),
    }

    def replayed(named):
        label, (fork, ours, theirs, wanted) = named
        folder = work / re.sub(r"\W+", "-", label)
        folder.mkdir()
        sandbox = setup(folder)
        repository = sandbox.repository

        def committed(files, message):
            for name, text in files.items():
                if text is None:
                    (repository / name).unlink()
                else:
                    (repository / name).parent.mkdir(parents=True, exist_ok=True)
                    (repository / name).write_bytes(text.encode())
            sandbox.git("add", "-A")
            sandbox.git("commit", "-q", "--allow-empty", "-m", message)
        committed({".github/plan-release.py": RELEASE, **fork}, "fork")
        sandbox.git("checkout", "-q", "-b", "side")
        committed(theirs, "work")
        sandbox.git("checkout", "-q", "main")
        committed(ours, "the base goes on")
        if label == "two fork points":  # each side takes in the other's first commit, then moves the version again
            tips = {branch: sandbox.git("rev-parse", branch).strip() for branch in ("main", "side")}
            for branch, other, version in (("side", "main", "1.2.0"), ("main", "side", "1.0.2")):
                sandbox.git("checkout", "-q", branch)
                sandbox.git("merge", "-q", "-s", "ours", "--no-commit", tips[other])
                committed({part: held(version)}, "crossed")
        (repository / "sub").mkdir()
        tree = sandbox.evaluate("import json, landing; print(json.dumps(landing.merged_tree('main', 'side')[0]))", cwd=repository / "sub")
        found = tree and {name: subprocess.run(["git", "show", f"{tree}:{name}"], cwd=repository, capture_output=True).stdout.decode() for name in wanted or ()}
        return [] if found == wanted else [f"{label}: the merge holds {found if wanted else tree}, not {wanted}"]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        wrong = [line for lines_of in pool.map(replayed, rows.items()) for line in lines_of]
    return replay_probe.fail("; ".join(wrong)) if wrong else 0


def retell(sandbox, tree, title, body, *base, name="probe-worker"):
    """The run of `change` on the filed branch by the worker NAME with the text TITLE and BODY."""
    replay_probe.write_text(sandbox.work, "new.md", body)
    return script(sandbox, LANDING, "change", "probe-worker", title, sandbox.work / "new.md", *base, cwd=tree, claude=["--name", name])


def case_new_text(work):
    """A worker corrects its text on the open change alone, and the number, the verdicts and the earlier text stay."""
    sandbox = setup(work)
    tree, head = worker(sandbox)
    first = sandbox.change(1)
    for argv, name, why in ((("Probe change", "Probe change. Closes #1.\n"), "probe-worker", "holds one open change"), (("New", "New.\n"), "other-worker", "may not write a change"),
                            (("New", "New.\n", "other"), "probe-worker", "into main, not other")):
        refused = retell(sandbox, tree, *argv, name=name)
        if refused.returncode != 1 or why not in refused.stderr or sandbox.change(1) != first:
            return replay_probe.fail(f"{name}'s new text {argv} exited {refused.returncode}: {refused.stdout}{refused.stderr}; the change is {sandbox.change(1)}")
    queue = sandbox.repository / ".git/teamwork/landing-queue"
    queue.mkdir(exist_ok=True)
    with (queue / "000000001.json").open("w") as ticket:  # a merge of the change under way
        fcntl.flock(ticket, fcntl.LOCK_EX)
        ticket.write(json.dumps({"change": 1, "by": "probe-worker", "at": "", "turn": None}))
        ticket.flush()
        landing_now = retell(sandbox, tree, "New", "New.\n")
    if landing_now.returncode != 1 or "its merge is under way" not in landing_now.stderr or sandbox.change(1) != first:
        return replay_probe.fail(f"a new text while its merge is under way exited {landing_now.returncode}: {landing_now.stderr}")
    folder = os.open(queue, os.O_RDONLY)
    with concurrent.futures.ThreadPoolExecutor(1) as pool, (queue / "000000002.json").open("w") as ticket:  # a merge about to write its ticket
        fcntl.flock(folder, fcntl.LOCK_EX)
        early = pool.submit(retell, sandbox, tree, "New", "New.\n")
        concurrent.futures.wait([early], 3)
        fcntl.flock(ticket, fcntl.LOCK_EX)
        ticket.write(json.dumps({"change": 1, "by": "probe-worker", "at": "", "turn": None}))
        ticket.flush()
        os.close(folder)
        early = early.result()
    if early.returncode != 1 or "its merge is under way" not in early.stderr or sandbox.change(1) != first:
        return replay_probe.fail(f"a new text while a merge takes its ticket exited {early.returncode}: {early.stderr}")
    retell(sandbox, tree, "Middle title", "Middle claim.\n")
    told = retell(sandbox, tree, "True title", "True claim. Closes #1.\n")
    entry = sandbox.change(1)
    if told.returncode or not told.stdout.strip().endswith("/1") or entry["title"] != "True title" or entry["verdicts"] != first["verdicts"] or sandbox.change(2):
        return replay_probe.fail(f"a worker corrects its text: exited {told.returncode}: {told.stdout}{told.stderr}; the change is {entry}")
    shown = script(sandbox, LANDING, "read", "1", cwd=tree).stdout
    if not all(part in shown for part in ("change 1: True title", "True claim.", "text: 3, changed at", "by probe-worker; a judge", "earlier text 2, until", ": Middle title\n\nMiddle claim.", f"approve at {head}", "on text 1", "earlier text 1, until", ": Probe change\n\nProbe change. Closes #1.")):
        return replay_probe.fail(f"`read` after a new text printed {shown}")
    judge(sandbox, tree, "1", "--text", "3")
    before = sandbox.change(1)
    if (run := merged(sandbox, tree, head)).returncode:
        return replay_probe.fail(f"the merge after a judge read the new text exited {run.returncode}: {run.stderr}")
    said = sandbox.git("log", "-1", "--format=%B", "main")
    if "True title (change 1)" not in said or "True claim." not in said or "Probe change" in said:
        return replay_probe.fail(f"the merge's commit says {said}")
    late = sandbox.change(1)
    sandbox.put_change(1, before)  # as a merge killed before it wrote the record leaves it
    killed = retell(sandbox, tree, "Later", "Later.\n")
    if killed.returncode != 1 or "main already holds it" not in killed.stderr or sandbox.change(1)["title"] != "True title":
        return replay_probe.fail(f"a new text on a landed change whose record is open exited {killed.returncode}: {killed.stderr}")
    again, closed = merged(sandbox, tree, head), sandbox.change(1)
    if again.returncode != 1 or "already holds it" not in again.stderr or [closed[key] for key in ("state", "mergeOid", "verdicts")] != ["CLOSED", late["mergeOid"], late["verdicts"]] or not closed["mergedAt"] or rev(sandbox, sandbox.repository, "main") != late["mergeOid"]:
        return replay_probe.fail(f"the next merge of a landed change whose record is open exited {again.returncode}: {again.stderr}; the change is {closed}")
    sandbox.put_change(1, late)
    after = retell(sandbox, tree, "Later", "Later.\n")
    if sandbox.change(1) != late or after.returncode != 1 or "a merged change keeps its text" not in after.stderr or sandbox.change(2):
        return replay_probe.fail(f"a new text once merged exited {after.returncode}: {after.stdout}{after.stderr}; the merged change is {sandbox.change(1)}")
    sandbox.git("branch", "release", "main~1")
    second = retell(sandbox, tree, "Backport", "Backport.\n", "release")  # the same work into another base
    if second.returncode or not second.stdout.strip().endswith("/2"):
        return replay_probe.fail(f"a merged branch filed into another base exited {second.returncode}: {second.stdout}{second.stderr}")
    script(sandbox, LANDING, "abandon", "2", "tried", cwd=tree, claude=["--name", "probe-worker"], check=True)
    commit_in(sandbox, tree, "c.txt", "more\n", "more")
    retell(sandbox, tree, "Second", "Second.\n")
    script(sandbox, LANDING, "abandon", "3", "filed anew", cwd=tree, claude=["--name", "probe-worker"], check=True)
    anew = retell(sandbox, tree, "Third", "Third.\n")
    if anew.returncode or not anew.stdout.strip().endswith("/4") or sandbox.change(3)["title"] != "Second":
        return replay_probe.fail(f"filing an abandoned change's branch anew exited {anew.returncode}: {anew.stdout}{anew.stderr}")
    sandbox.git("branch", "other-worker", late["headRefOid"])  # another branch at the tip change 1 merged
    other = script(sandbox, LANDING, "change", "other-worker", "Other", sandbox.work / "new.md", cwd=tree, claude=["--name", "other-worker"])
    if other.returncode or not other.stdout.strip().endswith("/5"):
        return replay_probe.fail(f"another branch at a merged tip exited {other.returncode}: {other.stdout}{other.stderr}")
    return 0


def case_gone_base(work):
    """A change whose base branch was removed keeps its text, and the refusal says so."""
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    script(sandbox, LANDING, "abandon", "1", "filed onto a branch", cwd=tree, claude=["--name", "probe-worker"], check=True)
    sandbox.git("branch", "fed", "main")
    onto = retell(sandbox, tree, "Onto fed", "Onto fed.\n", "fed")
    sandbox.git("branch", "-D", "fed")
    if not (first := sandbox.change(2)):
        return replay_probe.fail(f"a change onto fed exited {onto.returncode}: {onto.stderr}")
    for base in ((), ("main",)):
        gone = retell(sandbox, tree, "New", "New.\n", *base)
        if gone.returncode != 1 or "its base fed is gone" not in gone.stderr or "Traceback" in gone.stderr or sandbox.change(2) != first:
            return replay_probe.fail(f"a new text on a change whose base is gone, with base {base}, exited {gone.returncode}: {gone.stderr}; the change is {sandbox.change(2)}")
    return 0


def case_empty_title(work):
    """A change is neither filed nor told anew under a title with no words."""
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    first = sandbox.change(1)
    sandbox.git("branch", "probe-worker-new", "main")
    for branch, title in (("probe-worker", ""), ("probe-worker", " "), ("probe-worker-new", "")):
        done = script(sandbox, LANDING, "change", branch, title, replay_probe.write_text(sandbox.work, "new.md", "New.\n"), cwd=tree, claude=["--name", "probe-worker"])
        if done.returncode != 1 or "the title is empty" not in done.stderr or sandbox.change(1) != first or sandbox.change(2):
            return replay_probe.fail(f"the title {title!r} on {branch} exited {done.returncode}: {done.stdout}{done.stderr}")
    return 0


def case_text_approval(work):
    """A head approved before its text changed does not land, nor carry its approval, and a judge who read the earlier text keeps no verdict."""
    sandbox = setup(work)
    tree, head = worker(sandbox)
    first = sandbox.change(1)
    del first["verdicts"][0]["text"]  # as a verdict was kept before texts were numbered
    sandbox.put_change(1, first)
    commit_in(sandbox, tree, "a.md", "note\n", "a document")
    if (carried := script(sandbox, LANDING, "verdict", "--since", head, "--change", "1", cwd=tree)).returncode or not carried.stdout.startswith("merge"):
        return replay_probe.fail(f"an approval with no text number did not carry: {carried.stdout}{carried.stderr}")
    head = rev(sandbox, tree, "HEAD")
    if (told := retell(sandbox, tree, "True title", "True claim.\n")).returncode:
        return replay_probe.fail(f"a new text exited {told.returncode}: {told.stderr}")
    before = bases(sandbox)
    kept = sandbox.change(1)
    calls = {"the merge": ("merge", "1", head), "the carry": ("verdict", "--since", head, "--change", "1"),
             "a verdict on the earlier text": ("verdict", "--change", "1", "--head", head, "--base", noted(sandbox, 1)),
             "a verdict on no text": ("verdict", "--change", "1", "--head", head, "--base", noted(sandbox, 1), "--text", "3")}
    for what, argv in calls.items():
        run = script(sandbox, LANDING, *argv, cwd=tree)
        why = "approved before its text changed" if what in ("the merge", "the carry") else "its newest text is 2"
        if run.returncode != 1 or why not in run.stderr or bases(sandbox) != before or sandbox.change(1) != kept:
            return replay_probe.fail(f"{what} exited {run.returncode}: {run.stdout}{run.stderr}; the change is {sandbox.change(1)}")
    changed = kept["texts"][0]["until"]
    commit_in(sandbox, tree, "tool.py", "code\n", "code")
    fixed = script(sandbox, LANDING, "verdict", "--since", head, "--change", "1", cwd=tree)
    if fixed.returncode != 1 or f"approved before its text changed at {changed}" not in fixed.stderr or fixed.stdout:
        return replay_probe.fail(f"the carry over a code fix after a new text exited {fixed.returncode}: {fixed.stdout}{fixed.stderr}")
    head = rev(sandbox, tree, "HEAD")
    if "verdict --since <this head> --change 1`" not in (told := judge(sandbox, tree, "1", "form", "--text", "2")).stdout:
        return replay_probe.fail(f"an approve with a gap named no change to carry it on: {told.stdout}")
    if "verdict --since <this head>`" not in (bare := script(sandbox, LANDING, "verdict", "form", cwd=tree)).stdout:
        return replay_probe.fail(f"an approve with a gap on no change printed {bare.stdout}{bare.stderr}")
    if (wrong := script(sandbox, LANDING, "verdict", "--since", head, "--change", "1", "--text", "2", cwd=tree)).returncode != 2:
        return replay_probe.fail(f"`--since` with `--text` exited {wrong.returncode}: {wrong.stdout}{wrong.stderr}")
    commit_in(sandbox, tree, "note.md", "note\n", "note")
    carried = script(sandbox, LANDING, "verdict", "--since", head, "--change", "1", cwd=tree)
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if carried.returncode or not carried.stdout.startswith("merge") or run.returncode:
        return replay_probe.fail(f"after the new text's approval the carry printed {carried.stdout}{carried.stderr} and the merge exited {run.returncode}: {run.stderr}")
    return 0


def case_verdict_gaps(work):
    """The gaps a judge names stay on the change for the next judge."""
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    first = sandbox.change(1)
    del first["verdicts"][0]["gaps"]  # as a verdict was kept before gaps were
    sandbox.put_change(1, first)

    def shown():
        said = script(sandbox, LANDING, "read", "1", cwd=tree, check=True).stdout.splitlines()
        return [line for line in said[:said.index("")] if line.startswith(("gaps", "- "))]

    def told(text, *more):
        return judge(sandbox, tree, "1", *more, "--gaps", replay_probe.write_text(sandbox.work, "gaps.md", text), check=False)
    if shown():
        return replay_probe.fail(f"an old verdict read with gaps: {shown()}")
    for text, more in (("form: a\nno class here\n", ()), ("a broken form: b\n", ()), ("otherwise: c\n", ()), ("\n", ()), ("form: a\n", ("form",))):
        if (run := told(text, *more)).returncode != 2 or run.stdout or sandbox.change(1) != first:
            return replay_probe.fail(f"the gaps {text!r} beside {more} exited {run.returncode}: {run.stdout}{run.stderr}")
    lines = ["form, criterion 1: `a` isn't \"b\" | $c", "code-fault: 둘째 틈"]
    run, head = told(f"- {lines[0].replace('form', '`form`', 1)}\n\n2. **{lines[1].replace(':', '**:')}\n"), rev(sandbox, tree, "HEAD")
    want = [f"gaps the last judge listed, at {head}:", *(f"- {line}" for line in lines)]
    if run.returncode or not run.stdout.startswith("fix\n") or shown() != want:
        return replay_probe.fail(f"two gaps exited {run.returncode}, printing {run.stdout}{run.stderr}; `read` shows {shown()}")
    commit_in(sandbox, sandbox.repository, "c.txt", "base\n", "the base moves")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    retell(sandbox, tree, "True title", "True claim.\n")
    if rev(sandbox, tree, "HEAD") == head or shown() != want:
        return replay_probe.fail(f"after a rebase and a new text `read` shows {shown()}")
    run, head = told("document: a wrong path\n", "--text", "2"), rev(sandbox, tree, "HEAD")
    want = [f"gaps the last judge listed, at {head}:", "- document: a wrong path"]
    commit_in(sandbox, tree, "note.md", "note\n", "note")
    carried = script(sandbox, LANDING, "verdict", "--since", head, "--change", "1", cwd=tree)
    if not run.stdout.startswith("approve\n") or not carried.stdout.startswith("merge\n") or shown() != want:
        return replay_probe.fail(f"a listed gap printed {run.stdout}{run.stderr}, its carry {carried.stdout}{carried.stderr}; `read` shows {shown()}")
    judge(sandbox, tree, "1", "form", "--text", "2")
    if shown()[1:] != ["- form"]:
        return replay_probe.fail(f"after a bare class `read` shows {shown()}")
    judge(sandbox, tree, "1", "--text", "2")
    if shown():
        return replay_probe.fail(f"after a verdict with no gap `read` shows {shown()}")
    return 0


CASES = {"verdict-gaps": case_verdict_gaps, "new-text": case_new_text, "gone-base": case_gone_base, "empty-title": case_empty_title, "text-approval": case_text_approval, "version-line": case_version_line, "version-trees": case_version_trees, "draft": case_draft, "release": case_release, "hook-timeout": case_hook_timeout, "finder": case_finder, "fix-count": case_fix_count, "pushes": case_pushes, "heard": case_heard, "race": case_race, "push-refused": case_push_refused, "no-gh": case_no_gh, "no-origin": case_no_origin, "swap-retired": case_swap_retired, "rebased": case_rebased, "merged-base": case_merged_base,
         "dirty-base": case_dirty_base, "owned-branches": case_owned_branches,
         "moved-base-breaks": case_moved_base_breaks, "closed": case_closed, "gathered": case_gathered, "strategy": case_strategy, "brief": case_brief, "brief-sweep": case_brief_sweep, "taken-over": case_taken_over, "approved": case_approved, "pull-request": case_pull_request, "old-record": case_old_record}


def main():
    name = replay_probe.one_case(__doc__, CASES)
    with replay_probe.scratch("local-landing-") as work:
        try:
            if CASES[name](work):
                return 1
        except RuntimeError as e:
            return replay_probe.fail(str(e)[-400:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main())
