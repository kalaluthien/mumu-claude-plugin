#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Land a worker's change by use-landing.py in a scratch repository whose `origin` is a bare repository beside it, with the `gh` stand-in, which logs each call and fails,
and print `PASS` as the last line when the case holds, else `FAIL: <what differed>` and exit 1.

usage: replay-local-landing.py [--case <name>]   (no argument: every one in turn)
- retried-merge: after a merge whose record was not saved, with and without `origin`, one whose move and read-back hung with no `origin` and one whose push
  `origin` finished after the limit, merging again after a pull adds no commit, says the base holds it and closes the change as merged at the head that commit squashed,
  not at a later commit of the branch that takes the change back, saying not to merge again while it cannot save that, a rebased tip included, while commits that only look
  like its landing, or one the base does not hold, stop no merge, and a base git does not search refuses the merge;
- refused-move: a base move a hook refuses leaves the checkout of the base as it was, a staged and an untracked file with it, and so does the retry, and with no
  such checkout leaves every worktree alone; a file only touched is taken back, as are the files of a merge `origin` took; a base then not read, a file edited while the
  move was refused, a checkout that failed partway and leftovers git does not list in time or at all end in a failure that says not to commit, as does the retry;
- pushes: the merge puts the new commit on `origin`'s base, and the local base, its checkout and the change record show it
- push-refused: an `origin` that refuses the push makes the merge exit 1 with the remote's reason, and the base here, the remote's base and the change are as they were
- no-gh: change, merge and remove-worktree call no gh
- no-origin: a repository with no remote merges locally and removes the worker's worktree with no gh call, and pushes nothing
- swap-retired: a swapped-out worker's branch, the ancestor of its successor's merged branch, is removed with its worktree once the successor's change merges, and one branch is left
- owned-branches: removing a worker removes each merged `<name>-<word>` branch it owns, here and on `origin`, keeps one with unmerged commits and an `origin` one of no worker branch name and says so, and leaves a branch of another name
- rebased: a sha a judge approved still merges once a rebase onto a moved base left its diff the same, or onto a base that took one of its edits, and is refused once the rebased branch changed its diff, by its text or by whitespace alone
- merged-base: a sha a judge approved still merges once the base, moved on, was merged into the branch with no conflict, even after the base moved again, and is refused once the merge
  resolved a conflict, whose resolution no judge read
- conflict-marker: a change whose file adds a leftover `|||||||` conflict marker line is refused with its file and line, and nothing moves, while one that adds a Markdown `=======` heading underline merges
- marker-lines: a marker after a line holding a form feed is refused at the line git numbers it, and nothing moves, while a heading underline after a line holding a form feed,
  a lone CR and U+2028, and one ending CRLF, merges; a marker in a file whose name is no UTF-8 is refused by that name
- merge-bytes: a change whose lines are no UTF-8, one with trailing whitespace and one ending CRLF, merges with its bytes unchanged
- dirty-base: an uncommitted file of the base checkout that the change also edits, its name holding a space, refuses the merge before any push, and nothing moves
- half-done: a hook of a push, a tag or a ref move that writes bytes that are no UTF-8 fails no merge, and a push such a hook refuses names its reason; a record whose branch or base
  holds a NUL or a lone surrogate is named wrong, and the polled reads leave it out, while a filed body holding a NUL is read; an `info/exclude`, absent, ending a line or not UTF-8, keeps its bytes and takes the data's line once; a changes
  folder that cannot be written ends a verdict in the named cause, and a merge in one naming the moved base; with its branch deleted, a verdict and a merge name the branch;
- manifest-bytes: with this repository's release hook, a plugin's file name that is no UTF-8 is named in its refusal, a merge leaving a changed plugin's manifest not UTF-8, wide, marked, not JSON, nested too deep or no object is refused naming each such file, and
  nothing moves, while a change that repairs such a manifest of the base merges and tags it, and one beside it, in a folder holding no manifest, merges;
- release: a merge in a repository with a release hook commits the file the hook writes and pushes the tag it prints;
- moved-base-breaks: of two changes from one base, one renaming a definition and one adding a caller of the old name in another file, the first merges without
  running the repository's merge check, as its base did not move, and the second, rebased onto the moved base with no text conflict, is refused naming the check's failure and a byte no UTF-8 reads, the check handed the base first, main unchanged here and on `origin` and only the check's last lines named, while a third, onto the moved base, passes the check, slower than a tool call's limit, run on the merged tree and not its own unrebased one, and merges,
  leaving no worktree of the merged tree;
- keeps-ignored: a merge that would write over or remove a file the base's checkout holds and git ignores, at the same path, above it or below it, or in a repository
  nested there, exits 1 naming it and moves nothing, while an ignored file beside what it adds, the change's own renames, a tracked link it turns into a folder and a submodule it drops, refuse nothing;
- named-causes: a task number no `int` reads, a body file that is not UTF-8, a record that is no change record in each of its ways and a conflict marker on a line that is
  not UTF-8, a record or a changes folder that cannot be read, which the polled reads leave out, an argument that is not UTF-8, a deleted
  base branch, a main checkout whose branch cannot be read, a release hook or its refusal that is not UTF-8, which moves nothing, and a merge outside a repository each end in the named cause,
  never a traceback; a file no digit opens is no record, and a process list that is not UTF-8 fails no abandon;
- multiline-process: a process list whose command lines hold a CR, form feed, U+2028 or newline is read by process, the rest of a command line being none, by the nearest-claude, detached-command, running-tree, heartbeat and stray-killing reads;
- finder: `find` ends a body's task url at `;` or `,`, lists in the changes' order, and outside a repository exits 1 naming that;
- closed: `find <task>...` lists each open change citing one of the tasks by its title, else its body's first task url, and none by a later mention, nor an abandoned one; an `abandon` with no reason and an unknown verb print the usage, exit 2 and change nothing; another worker's `abandon` of a change, and its own worker's with a blank reason, exit 1 and leave it open, its own worker's closes it unmerged with its reason, trimmed, the branch's tip and the time, and a second close and a merge of it are then refused, the base as it was
- strategy: in a worktree whose change is an eight-line `tool.py`, an untracked nested repository and a broken link count no lines, so pick-check-strategy.py prints the code playbook
  at its small-change tier, `mid`, `medium`, under its 10 lines, and an unreadable untracked file counts as too many, so it prints the full tier, `mid`, `high`
- fix-count: across the changes of one task, an abandoned one included, a `fix` from the third judged head on prints a `BLOCKED due` line naming that task, a head kept twice or on two changes counting once, a change citing two tasks counting for each, and no other verdict nor a task with two does; beside an unreadable record the `fix` is kept and printed with a line naming the record;
- since-bytes: on a branch rebased since an approval, whose diff holds a line that is no UTF-8, `pick-verdict.py --since` calls `merge`, and `judge again` naming the file once one
  such byte of it becomes its escaped spelling, or another byte beside a second changed file; a removed file whose name is no UTF-8 is named with that byte written `\\xff`;
- approved: a merge of a head no judge approved, or one sent back by `fix`, exits 1 and moves nothing, as a `--change` with no number or head exits 2;
  after an `approve` and a fix `pick-verdict.py --since` calls `judge again`, the tip is refused, a verdict on the head the tip moved past is refused, and the
  approved head, named by a short sha, lands without the fix; a document fix it calls `merge` carries the approval to the tip, a rewritten tip is refused,
  and the rebased tip lands; with its branch deleted, a verdict and a merge exit 1 naming why; a verdict on a merged change exits 1 printing
  nothing; a tip whose hunk is the approved one at other lines is refused
- approval-base: `--since` on a change of another base, rebased onto `main`, calls `judge again` and refuses `--ref main`, while a document fix on that base keeps
  the approval, named by a short sha; an approval older than a `fix` at the tip or before it is not carried, nor one of a head no judge read, a newer one is; a tag named like the base hides no code, a head with two merge bases is refused, the merge refuses a rebased tip sent back, reworded or not, and takes one approved after that `fix`, an approved head with two merge bases is refused too, and the approved head itself lands under or after a rejected later commit and the merge refuses a rebase that kept a file the base deleted
- staged-under: a merge adding a path above or beneath a file staged only in the base checkout's index, sparse or not, is refused naming it with nothing moved,
  and one beneath a staged file listed after a rename the worktree's column marks, while one beside a staged file or beside such a rename merges; a rename the index marks,
  a status git cannot make, a submodule told to be overlooked, a staged copy, `merge.autoStash` and names of any byte lose nothing staged
- moved-while-judged: a verdict naming the base as it was read is refused, nothing kept, once the base was moved back or rewritten past where the head left it,
  as is one naming the base by branch, by six digits of its sha (seven are taken), by an unknown sha, by the head or by a commit of another history; a base moved on is kept and merges, and one moved back after the verdict refuses the merge, also under a head rebased onto its advance during the judging;
  a commit dropped above where the head left the base refuses nothing, and a head that left it from two commits is refused once either is dropped
- since-held: `pick-verdict.py --since` refuses a `--ref` that is a commit of the head or a tag and takes a local or remote branch; once a stacked change's base
  is moved back, the merge of the approved head and the carrying of its approval are refused with nothing changed, also of an approved head under a later commit, over a verdict a newer base gave the head and beside a tag
  named like the base, forks that are no list of commit names, a head's either of two forks the base dropped and a verdict with no base are refused, the same head or a later tip judged again lands, and a verdict kept without its forks still merges
- since-kept: `pick-verdict.py --since` calls `judge again`, keeping nothing, on a rebased branch whose binary file or whose line endings alone changed, whose
  conflict was resolved, or whose manifest changed in more than its `version`, on code or a manifest committed after the approval and reverted in the work
  tree alone, on uncommitted or untracked code, on another JSON file's `version`, on code a `--ref` already holds, and names several files in order; it calls
  `merge`, keeping the approval, on a rebased branch with no fix, with an added document sorting after the unchanged code, or with a `version` fix of a manifest
  the base also edited, or beside an ignored file; it judges again a file the base deleted and the rebase kept, code renamed to a document, committed or staged,
  code beside a file named `HEAD` or after an approved head named like a folder, a submodule the settings hide, a base file a merge of the base dropped, a
  manifest's new file mode, its `0` turned `false`, its reordered keys, its edit a merge of the base dropped, its resolved conflict of `version`, a
  manifest or file the base deleted and a rebase or merge kept; an unknown
  approved head or `--ref`, a rebased branch against a `--ref` of no shared history and an index git cannot read exit 1 naming why"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
LANDING = SCRIPTS.parent / "references" / "adapters" / "landing-git" / "scripts" / "use-landing.py"
VERDICT = SCRIPTS / "pick-verdict.py"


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
    record = sandbox.repository / ".teamwork" / "changes" / f"{number}.json"
    base = json.loads(record.read_text()).get("base") if record.is_file() else None
    return base and rev(sandbox, sandbox.repository, f"refs/heads/{base}") or "0" * 40


def worker(sandbox, name="b.txt", text="work\n"):
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, name, text, "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    script(sandbox, VERDICT, "--gaps", "--change", "1", rev(sandbox, tree, "HEAD"), noted(sandbox, "1"), cwd=tree, check=True)
    return tree, rev(sandbox, tree, "HEAD")


def commit_in(sandbox, tree, name, text, message):
    replay_probe.write_text(tree, name, text)
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", message, cwd=tree)


def rev(sandbox, path, ref):
    return replay_probe.sh("git", "rev-parse", "--verify", "-q", ref, cwd=path, environment=sandbox.environment, check=False).stdout.strip()


def bases(sandbox):
    return rev(sandbox, sandbox.repository, "main"), rev(sandbox, sandbox.origin, "refs/heads/main")


def change_state(sandbox):
    file = sandbox.repository / ".teamwork" / "changes" / "1.json"
    return json.loads(file.read_text())["state"] if file.exists() else None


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
    removed = script(sandbox, SCRIPTS / "remove-worktree.py", "probe-worker")
    if sandbox.gh_calls():
        return replay_probe.fail(f"gh was called: {sandbox.gh_calls()} (remove-worktree exit {removed.returncode}: {removed.stderr.strip()[-200:]})")
    return 0


def case_no_origin(work):
    return case_no_gh(work, remote=False)


def case_swap_retired(work):
    sandbox = setup(work)
    old, _ = worker(sandbox)
    new = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-opus-worker", "probe-worker", check=True).stdout.strip())
    commit_in(sandbox, new, "c.txt", "more\n", "more")
    script(sandbox, LANDING, "change", "probe-opus-worker", "Successor change", work / "body.md", cwd=new, check=True)
    script(sandbox, VERDICT, "--gaps", "--change", "2", rev(sandbox, new, "HEAD"), noted(sandbox, "2"), cwd=new, check=True)
    run = merged(sandbox, new, rev(sandbox, new, "HEAD"), "2")
    if run.returncode:
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr.strip()}")
    script(sandbox, SCRIPTS / "remove-worktree.py", "probe-worker", "probe-opus-worker")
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


def case_conflict_marker(work):
    sandbox = setup(work / "marker")
    tree, head = worker(sandbox, text="work\n||||||| parent of 1234567 (work)\n<<<<<<< HEAD\n")
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "b.txt:2" not in run.stderr or before != bases(sandbox) or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"merge exited {run.returncode}: {run.stderr.strip()[-200:]}; the bases moved {before} -> {bases(sandbox)}")
    sandbox = setup(work / "underline")
    tree, head = worker(sandbox, name="b.md", text="Title\n=======\ntext\n")
    run = merged(sandbox, tree, head)
    if run.returncode:
        return replay_probe.fail(f"a Markdown heading underline was refused: {run.stderr.strip()[-200:]}")
    return 0


def case_marker_lines(work):
    sandbox = setup(work / "marker")
    tree, head = worker(sandbox, text="a\x0c=======\n=======\n<<<<<<< x\n")
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "b.txt:3" not in run.stderr or "b.txt:2" in run.stderr or before != bases(sandbox) or change_state(sandbox) != "OPEN":
        return replay_probe.fail(f"a marker after a form feed: merge exited {run.returncode}: {run.stderr.strip()[-300:]}; the bases moved {before} -> {bases(sandbox)}")
    sandbox = setup(work / "underline")
    tree, head = worker(sandbox, name="b.md", text="a\x0cb\rc\u2028d\nTitle\n=======\ntext\nOther\r\n=======\r\n")
    run = merged(sandbox, tree, head)
    if run.returncode:
        return replay_probe.fail(f"a heading underline after a form feed was refused: {run.stderr.strip()[-300:]}")
    sandbox = setup(work / "name")
    tree, _ = worker(sandbox, text="<<<<<<< x\n")
    # only the index holds the name, since some filesystems refuse it
    sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{rev(sandbox, tree, 'HEAD:b.txt')},odd\udcff.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "a marker under a name that is no UTF-8", cwd=tree)
    judge(sandbox, tree, "1")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode != 1 or "odd\\udcff.txt:1" not in run.stderr or "Traceback" in run.stderr:
        return replay_probe.fail(f"a marker under a name that is no UTF-8: merge exited {run.returncode}: {run.stderr.strip()[-300:]}")
    return 0


def case_merge_bytes(work):
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    held = b"caf\xe9 \nna\xefve\r\n"
    (tree / "latin.txt").write_bytes(held)
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "lines that are no UTF-8", cwd=tree)
    judge(sandbox, tree, "1")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode or rev(sandbox, sandbox.repository, "main:latin.txt") != rev(sandbox, tree, "HEAD:latin.txt") or (sandbox.repository / "latin.txt").read_bytes() != held:
        return replay_probe.fail(f"lines that are no UTF-8: merge exited {run.returncode}: {run.stderr.strip()[-300:]}")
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
                            f"import pathlib, sys, time\nopen({str(log)!r}, 'a').write(sys.argv[1] + '\\n')\ntime.sleep(4)\nprint(*(f'checked part {{n}}' for n in range(12)), sep='\\n')\n"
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
        tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", name, "main", check=True).stdout.strip())
        for path, text in files.items():
            replay_probe.write_text(tree, path, text)
        sandbox.git("add", "-A", cwd=tree)
        sandbox.git("commit", "-q", "-m", name, cwd=tree)
        replay_probe.write_text(sandbox.work, "body.md", f"Probe change. Closes #{number}.\n")
        script(sandbox, LANDING, "change", name, name, sandbox.work / "body.md", cwd=tree, check=True)
        script(sandbox, VERDICT, "--gaps", "--change", str(number), rev(sandbox, tree, "HEAD"), noted(sandbox, str(number)), cwd=tree, check=True)
        heads.append((tree, rev(sandbox, tree, "HEAD")))
    sandbox.environment["TEAMWORK_TOOL_TIMEOUT"] = "3"
    first = merged(sandbox, *heads[0], number="1")
    checked_first = log.read_text() if log.exists() else ""
    before = bases(sandbox)
    # the second change rebased onto the moved base, as after a refused push: the tip then holds the base, yet no judge read its tree
    sandbox.git("rebase", "-q", "main", cwd=heads[1][0])
    second = merged(sandbox, *heads[1], number="2")
    if first.returncode or checked_first:
        return replay_probe.fail(f"the first change, on an unmoved base, exited {first.returncode} with the check run {checked_first.count(chr(10))} times: {first.stderr.strip()[-300:]}")
    if (second.returncode != 1 or "check-merge.py" not in second.stderr or "undefined: old" not in second.stderr or "checked part 0\n" in second.stderr
            or "byte \ufffd" not in second.stderr or log.read_text().split() != [before[0]] or bases(sandbox) != before):
        return replay_probe.fail(f"the second change, onto the moved base, exited {second.returncode}, main {before} then {bases(sandbox)}: {second.stdout}{second.stderr.strip()[-400:]}")
    third = merged(sandbox, *heads[2], number="3")
    worktrees = sandbox.git("worktree", "list").count("\n")
    if third.returncode or log.read_text().count("\n") != 2 or not (sandbox.repository / "note.txt").exists() or worktrees != 4:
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
    out = script(sandbox, SCRIPTS / "remove-worktree.py", "probe-worker").stdout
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
    for title in ("Part (task 7)", "Other part"):
        script(sandbox, LANDING, "change", "probe-worker", title, sandbox.work / "cites.md", cwd=tree, check=True)
    for tasks, numbers in ((("7",), [2]), (("8",), [3]), (("7", "8"), [2, 3]), (("1",), [])):
        found = script(sandbox, LANDING, "find", *tasks, cwd=tree)
        listed = [int(pathlib.Path(line).stem) for line in found.stdout.split()]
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
    entry = json.loads((sandbox.repository / ".teamwork" / "changes" / "1.json").read_text())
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


def case_strategy(work):
    sandbox = setup(work, remote=False)
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "tool.py", "print(1)\n" * 8, "tool")
    sandbox.init(tree / "lib" / "nested")
    (tree / "gone").symlink_to(work / "missing")
    locked = tree / "locked.py"
    for tier in ("medium", "high"):
        if tier == "high":
            replay_probe.write_text(tree, locked.name, "print(2)\n").chmod(0)
        run = script(sandbox, SCRIPTS / "pick-check-strategy.py", cwd=tree)
        if run.returncode or "Strategy: check/code.md." not in run.stdout or f"start the judge at `mid`, `{tier}`." not in run.stdout:
            locked.unlink(missing_ok=True)
            return replay_probe.fail(f"the pick at the {tier} tier exited {run.returncode}: {run.stdout}{run.stderr}")
    locked.unlink()
    return 0


def judge(sandbox, tree, change, *gaps, head=None, check=True):
    """The judge's `pick-verdict.py` call keeping its verdict on CHANGE at HEAD, by default the tree's."""
    return script(sandbox, VERDICT, "--gaps", *gaps, "--change", change, head or rev(sandbox, tree, "HEAD"), noted(sandbox, change), cwd=tree, check=check)


def case_approved(work):
    sandbox = setup(work)
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    approved, before = rev(sandbox, tree, "HEAD"), bases(sandbox)
    unkept = script(sandbox, VERDICT, "--gaps", cwd=tree)
    malformed = [script(sandbox, VERDICT, "--gaps", *tail, cwd=tree).returncode for tail in (["--change"], ["--change", "1"], ["--change", "1", approved], ["--change", "one", approved, approved])]
    run, unknown = merged(sandbox, tree, approved), merged(sandbox, tree, "0123456")
    if unkept.returncode or "Kept" in unkept.stdout or malformed != [2, 2, 2, 2] or unknown.returncode != 1 or run.returncode != 1 or "no judge approved" not in run.stderr \
            or bases(sandbox) != before:
        return replay_probe.fail(f"a merge no judge approved exited {run.returncode}: {run.stdout}{run.stderr}; a malformed call exited {malformed};"
                                 f" the bases moved {before} -> {bases(sandbox)}")
    judge(sandbox, tree, "1")
    sent_back = judge(sandbox, tree, "1", "code-fault")  # the newest verdict at a head counts
    run = merged(sandbox, tree, approved)
    if f"Kept on change 1 at {approved}." not in sent_back.stdout or run.returncode != 1 or "no judge approved" not in run.stderr:
        return replay_probe.fail(f"a head sent back: pick-verdict said {sent_back.stdout!r}, its merge exited {run.returncode}: {run.stderr}")
    judge(sandbox, tree, "1", "form")
    commit_in(sandbox, tree, "b.txt", "work, fixed\n", "a fix a judge must read")
    fixed = rev(sandbox, tree, "HEAD")
    again = script(sandbox, VERDICT, "--since", approved, "--change", "1", cwd=tree, check=True)
    run = merged(sandbox, tree, fixed)
    stale = judge(sandbox, tree, "1", head=approved, check=False)  # a verdict on a head the tip has moved past
    judge(sandbox, tree, "1", "code-fault")
    carried = script(sandbox, VERDICT, "--since", fixed, "--change", "1", cwd=tree)
    if not again.stdout.startswith("judge again") or run.returncode != 1 or "no judge approved" not in run.stderr or stale.returncode != 1 or carried.returncode != 1:
        return replay_probe.fail(f"the unjudged fix: pick-verdict said {again.stdout!r}, its merge exited {run.returncode}: {run.stderr};"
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
    elsewhere = script(sandbox, VERDICT, "--since", judged, "--change", "2", cwd=tree)  # read at the judged head, not at the tip it would carry to
    sandbox.git("checkout", "-q", "probe-worker", cwd=tree)
    carried = script(sandbox, VERDICT, "--since", judged, "--change", "2", cwd=tree, check=True)
    replay_probe.write_text(tree, "b.txt", "work, rewritten\n")
    sandbox.git("commit", "-q", "-a", "--amend", "--no-edit", cwd=tree)
    rewritten = merged(sandbox, tree, noted, "2")  # the tip neither follows the approved head nor has its diff
    sandbox.git("reset", "-q", "--hard", noted, cwd=tree)
    commit_in(sandbox, sandbox.repository, "c.txt", "the base moves\n", "base")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    rebased = rev(sandbox, tree, "HEAD")
    run = merged(sandbox, tree, noted, "2")  # the rebased tip has the approved diff
    took = json.loads((sandbox.repository / ".teamwork" / "changes" / "2.json").read_text()).get("headRefOid")
    if elsewhere.returncode != 1 or not carried.stdout.startswith("merge") or rewritten.returncode != 1 or "judge the tip again" not in rewritten.stderr \
            or run.returncode or took != rebased:
        return replay_probe.fail(f"the document fix: read elsewhere exited {elsewhere.returncode}, pick-verdict said {carried.stdout!r}, a rewritten tip's merge"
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
    shifted = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-lines", "main", check=True).stdout.strip())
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


def case_since_bytes(work):
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    latin = tree / "latin.txt"
    latin.write_bytes(b"caf\xe9\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "a line that is no UTF-8", cwd=tree)
    approved = rev(sandbox, tree, "HEAD")
    commit_in(sandbox, sandbox.repository, "c.txt", "base moved\n", "moved")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    same = script(sandbox, VERDICT, "--since", approved, cwd=tree)
    latin.write_bytes(b"caf\\xe9\n")  # the byte's own escaped spelling, as text
    sandbox.git("commit", "-q", "-a", "--amend", "--no-edit", cwd=tree)
    spelled = script(sandbox, VERDICT, "--since", approved, cwd=tree)
    latin.write_bytes(b"caf\xe8\n")
    (tree / "more.py").write_text("MORE = 1\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "--amend", "--no-edit", cwd=tree)
    other = script(sandbox, VERDICT, "--since", approved, cwd=tree)
    # only the index holds the name, since some filesystems refuse it
    sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{rev(sandbox, tree, 'HEAD:b.txt')},odd\udcff.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "an odd name", cwd=tree)
    named = rev(sandbox, tree, "HEAD")
    sandbox.git("rm", "-q", "--cached", "odd\udcff.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "the odd name goes", cwd=tree)
    gone = script(sandbox, VERDICT, "--since", named, cwd=tree)
    said = [(run.returncode, run.stdout, run.stderr[-300:]) for run in (same, spelled, other, gone)]
    if [run.returncode for run in (same, spelled, other, gone)] != [0, 0, 0, 0] or not same.stdout.startswith("merge") \
            or "no judge read: latin.txt." not in spelled.stdout or "no judge read: latin.txt, more.py." not in other.stdout or f"Last judged: {approved}" not in other.stdout or "no judge read: odd\\xff.txt." not in gone.stdout:
        return replay_probe.fail(f"a diff that is no UTF-8: {said}")
    return 0


def case_fix_count(work):
    sandbox = setup(work)
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "main", check=True).stdout.strip())
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change.\n")
    for title in ("Part (task 7)", "Part again (task 7)", "Other part (task 8)"):
        script(sandbox, LANDING, "change", "probe-worker", title, sandbox.work / "body.md", cwd=tree, check=True)
    said = []
    # each round judges a new head, except one the judge keeps twice
    for round_, (change, gap) in enumerate((("1", "code-fault"), ("3", "code-fault"), ("1", "not-run"), ("1", "not-run"), ("3", "code-fault"),
                                            ("2", "form"), ("2", "failed-scenario"), ("2", "form"), ("2", "code-fault"))):
        if round_ != 3:
            commit_in(sandbox, tree, "b.txt", f"work {round_}\n", f"round {round_}")
        said.append(judge(sandbox, tree, change, gap).stdout)
        if round_ == 4:  # a closed change's verdicts still count
            script(sandbox, LANDING, "abandon", "1", "refiled", cwd=tree, claude=["--name", "probe-worker"], check=True)
    due = [[line for line in out.splitlines() if line.startswith("BLOCKED due")] for out in said]
    asked = [[f"BLOCKED due: a judge returned fix {count} times on #7; ask your manager by BLOCKED:"] for count in (3, 4)]
    if due != [[], [], [], [], [], [], asked[0], [], asked[1]]:
        return replay_probe.fail(f"the BLOCKED due lines of each verdict were {due}")
    # a change citing two tasks counts for each, and a head one of them already counts, on another of its changes, counts once
    script(sandbox, LANDING, "change", "probe-worker", "Joint part (task 7) (task 8)", sandbox.work / "body.md", cwd=tree, check=True)
    joint = sorted(line for line in judge(sandbox, tree, "4", "code-fault").stdout.splitlines() if line.startswith("BLOCKED due"))
    if joint != [f"BLOCKED due: a judge returned fix {count} times on #{task}; ask your manager by BLOCKED:" for count, task in ((3, 8), (4, 7))]:
        return replay_probe.fail(f"the BLOCKED due lines of a change citing two tasks were {joint}")
    broken = sandbox.repository / ".teamwork" / "changes" / "9.json"
    for text in ("{}", "[]", "{", None):  # a record with no title, of another shape, cut short, or a folder in its place
        broken.mkdir() if text is None else broken.write_text(text)
        done = judge(sandbox, tree, "2", "code-fault", check=False)
        broken.rmdir() if text is None else broken.unlink()
        if done.returncode or not done.stdout.startswith("fix\n") or "Kept on change 2" not in done.stdout or f"not counted: cannot read {broken.resolve()}" not in done.stdout:
            return replay_probe.fail(f"beside the unreadable record {text!r}, the verdict exited {done.returncode}: {done.stdout}{done.stderr}")
    return 0


def case_finder(work):
    sandbox = setup(work)
    tree, _ = worker(sandbox)
    urls = "git+file:///x/refs/teamwork-blackboard/team/"
    for number, joint in ((2, ";"), (3, ",")):
        replay_probe.write_text(sandbox.work, "joined.md", f"Task: {urls}{number}{joint}{urls}9\n")
        script(sandbox, LANDING, "change", "probe-worker", "Joined urls", sandbox.work / "joined.md", cwd=tree, check=True)
    found = [[int(pathlib.Path(line).stem) for line in script(sandbox, LANDING, "find", task, cwd=tree, check=True).stdout.split()] for task in ("2", "3", "9")]
    if found != [[2], [3], []]:
        return replay_probe.fail(f"`find` of 2, 3 and 9 over urls joined by `;` and `,` listed {found}")
    for _ in range(4, 11):  # change 10's file name sorts before change 2's
        script(sandbox, LANDING, "change", "probe-worker", "Later part (task 2)", sandbox.work / "joined.md", cwd=tree, check=True)
    listed = [int(pathlib.Path(line).stem) for line in script(sandbox, LANDING, "find", "2", cwd=tree, check=True).stdout.split()]
    if listed != [2, 4, 5, 6, 7, 8, 9, 10]:
        return replay_probe.fail(f"`find 2` listed {listed}, not in the changes' order")
    outside = work / "outside"
    outside.mkdir()
    run = script(sandbox, LANDING, "find", "2", cwd=outside)
    if run.returncode != 1 or run.stdout or "inside the repository" not in run.stderr:
        return replay_probe.fail(f"`find` outside a repository exited {run.returncode}: {run.stdout}{run.stderr}")
    return 0


def case_named_causes(work):
    sandbox = setup(work)
    tree, head = worker(sandbox)

    def refused(code, said, *argv):
        run = script(sandbox, LANDING, *argv, cwd=tree)
        if run.returncode != code or said not in run.stderr or "Traceback" in run.stderr:
            return f"`{' '.join(map(str, argv))}` exited {run.returncode}: {run.stdout}{run.stderr}"

    superscript = refused(2, "usage:", "find", "\u00b2") or refused(2, "usage:", "find", "9" * 5000) or refused(1, "no change \u00b2", "merge", "\u00b2", head) or refused(2, "usage:", "xfind", "1")
    if superscript:
        return replay_probe.fail(superscript)
    (sandbox.work / "latin.md").write_bytes(b"caf\xe9\n")
    body = refused(1, f"cannot read {sandbox.work / 'latin.md'}", "change", "probe-worker", "Latin body", sandbox.work / "latin.md")
    outside = work / "outside"
    outside.mkdir()
    run = script(sandbox, LANDING, "merge", "1", head, cwd=outside)
    if run.returncode != 1 or "no change 1" not in run.stderr or "Traceback" in run.stderr:
        return replay_probe.fail(f"`merge` outside a repository exited {run.returncode}: {run.stdout}{run.stderr}")
    if body:
        return replay_probe.fail(body)
    file = sandbox.repository / ".teamwork" / "changes" / "1.json"
    entry = json.loads(file.read_text())
    broken = ("{", "[]", *(json.dumps({**entry, name: None}) for name in ("title", "body", "headRefName", "base", "state", "updatedAt")),
              json.dumps({key: value for key, value in entry.items() if key != "state"}),
              json.dumps({**entry, "number": 7}), json.dumps({**entry, "verdicts": [{}]}), json.dumps({**entry, "verdicts": [1]}),
              json.dumps({**entry, "number": "1"}), json.dumps({**entry, "verdicts": [{"sha": [], "verdict": "fix"}]}), json.dumps({**entry, "verdicts": [{"sha": head, "verdict": 1}]}),
              *(json.dumps({**entry, name: 1}) for name in ("mergedAt", "mergeOid", "baseOid", "headRefOid")),
              json.dumps({**entry, "mergeOid": head, "headRefOid": head}), json.dumps({**entry, "mergeOid": head, "baseOid": head, "headRefOid": None}),
              json.dumps({**entry, "mergeOid": 1, "baseOid": head, "headRefOid": head}),
              "[" * 100000)
    for text in broken:
        file.write_text(text)
        for argv in (("find", "1"), ("merge", "1", head), ("abandon", "1", "why"), ("change", "probe-worker", "Another", sandbox.work / "body.md")):
            run = refused(1, f"cannot read {file}", *argv)
            if run:
                return replay_probe.fail(f"a record of {text[:60]!r}: {run}")
    file.write_text(json.dumps(entry))
    other = file.with_name("9.json")
    other.mkdir()
    run = refused(1, f"cannot read {other}", "find", "1")
    if run:
        return replay_probe.fail(f"a record that cannot be opened: {run}")
    # the reads a monitor polls leave such a record out, and a verdict is still printed
    polled = f"import sys; sys.path.insert(0, {str(SCRIPTS.parents[2] / 'lib')!r}); import landing_git; found = landing_git.pulls('open'); print(found and [pull['number'] for pull in found], landing_git.starts(), landing_git.changed_since('0'))"
    away = sandbox.python("-c", polled, cwd=outside)
    if away.stdout.strip() != "None {} False":
        return replay_probe.fail(f"the polled reads outside a repository: {away.stdout}{away.stderr}")
    listed = sandbox.python("-c", polled, cwd=tree)
    if listed.stdout.strip() != "[1] {} True" or f"left out, cannot read {other}" not in listed.stderr:
        return replay_probe.fail(f"the polled reads over a broken record: {listed.stdout}{listed.stderr}")
    kept = script(sandbox, VERDICT, "--gaps", "code-fault", "--change", "1", head, noted(sandbox, "1"), cwd=tree)
    if kept.returncode or not kept.stdout.startswith("fix") or f"not counted: cannot read {other}" not in kept.stdout:
        return replay_probe.fail(f"a verdict beside a broken record exited {kept.returncode}: {kept.stdout}{kept.stderr}")
    other.rmdir()
    file.parent.chmod(0)
    unlisted = refused(1, f"cannot list {file.parent}", "find", "1") or refused(1, f"cannot list {file.parent}", "merge", "1", head)
    quiet = sandbox.python("-c", polled, cwd=tree)
    file.parent.chmod(0o755)
    if unlisted or quiet.stdout.strip() != "[] {} False" or "left out, cannot list" not in quiet.stderr:
        return replay_probe.fail(unlisted or f"the polled reads over an unlistable folder: {quiet.stdout}{quiet.stderr}")
    unnamed = refused(1, "is not UTF-8", "abandon", "1", "r\udcff")
    odd = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", b"r\xff"])
    beside = script(sandbox, LANDING, "abandon", "1", " ", cwd=tree)
    odd.kill()
    odd.wait()
    if unnamed or beside.returncode != 1 or "names its reason" not in beside.stderr:
        return replay_probe.fail(unnamed or f"an abandon beside a command line that is not UTF-8 exited {beside.returncode}: {beside.stderr[-600:]}")
    file.write_text(json.dumps({**entry, "base": "gone"}))
    gone = refused(1, "no branch gone", "merge", "1", head)
    file.write_text(json.dumps(entry))
    sandbox.git("checkout", "-q", "--detach", cwd=sandbox.repository)
    detached = refused(1, "is not a symbolic ref; name the base", "change", "probe-worker", "Detached", sandbox.work / "body.md")
    based_detached = refused(1, "no branch nobase", "change", "probe-worker", "Detached", sandbox.work / "body.md", "nobase")
    sandbox.git("checkout", "-q", "main", cwd=sandbox.repository)
    # a repository whose git folder sits elsewhere has no checkout beside it, which is not a detached HEAD
    (work / "stores").mkdir()
    apart = work / "apart"
    sandbox.git("init", "-q", f"--separate-git-dir={work / 'stores' / 'apart.git'}", apart, cwd=work)
    sandbox.git("commit", "-q", "--allow-empty", "-m", "start", cwd=apart)
    unplaced = script(sandbox, LANDING, "change", "probe-worker", "Apart", sandbox.work / "body.md", cwd=apart)
    if unplaced.returncode != 1 or f"HEAD of {(work / 'stores').resolve()}:" not in unplaced.stderr or "not a git repository" not in unplaced.stderr or "detached" in unplaced.stderr:
        return replay_probe.fail(f"a change beside a separate git folder exited {unplaced.returncode}: {unplaced.stdout}{unplaced.stderr}")
    # a reftable repository's HEAD file names no branch, so the base comes from git
    tabled = work / "tabled"
    sandbox.git("init", "-q", "--ref-format=reftable", "-b", "main", tabled, cwd=work)
    sandbox.git("commit", "-q", "--allow-empty", "-m", "start", cwd=tabled)
    sandbox.git("branch", "probe-tabled", cwd=tabled)
    listed = script(sandbox, LANDING, "change", "probe-tabled", "Tabled", sandbox.work / "body.md", cwd=tabled)
    if listed.returncode or json.loads(pathlib.Path(listed.stdout.strip().removeprefix("file://")).read_text())["base"] != "main":
        return replay_probe.fail(f"a change in a reftable repository exited {listed.returncode}: {listed.stdout}{listed.stderr}")
    # a record is a `.json` whose name a digit opens
    note, copied = file.with_name("notes.json"), file.with_name("1 copy.json")
    note.write_text("{")
    ignored = script(sandbox, LANDING, "find", "1", cwd=tree)
    copied.write_text(json.dumps(entry))
    taken = refused(1, f"cannot read {copied}", "find", "1")
    note.unlink()
    copied.unlink()
    if ignored.returncode or taken:
        return replay_probe.fail(taken or f"`find` beside a file that is no record exited {ignored.returncode}: {ignored.stderr}")
    fresh = work / "fresh"
    fresh.mkdir()
    sandbox.git("init", "-q", cwd=fresh)
    none = script(sandbox, LANDING, "find", "1", cwd=fresh)
    if none.returncode or none.stdout or based_detached:
        return replay_probe.fail(based_detached or f"`find` before the first change exited {none.returncode}: {none.stdout}{none.stderr}")
    if gone or detached:
        return replay_probe.fail(gone or detached)
    based = refused(1, "no branch nobase", "change", "probe-worker", "Based", sandbox.work / "body.md", "nobase")
    file.write_text(json.dumps({**entry, "headRefName": "a\0b"}))
    nul = refused(1, f"cannot read {file}: wrong headRefName", "merge", "1", head)
    file.write_text(json.dumps(entry))
    # a title citing a number too long to read cites no task
    file.write_text(json.dumps({**entry, "title": "Long (task " + "9" * 5000 + ")"}))
    long = script(sandbox, LANDING, "find", "1", cwd=tree)
    file.write_text(json.dumps(entry))
    file.write_text(json.dumps({**entry, "title": "No task", "body": "refs/teamwork-blackboard/teamwork/" + "9" * 5000}))
    url = script(sandbox, LANDING, "find", "1", cwd=tree)
    file.write_text(json.dumps(entry))
    if url.returncode:
        return replay_probe.fail(f"`find` over a very long task url exited {url.returncode}: {url.stderr[-600:]}")
    if long.returncode:
        return replay_probe.fail(f"`find` over a very long task number exited {long.returncode}: {long.stderr[-600:]}")
    if based or nul:
        return replay_probe.fail(based or nul)
    commit_in(sandbox, tree, "latin.txt", "x\n", "latin")
    (tree / "latin.txt").write_bytes(b"<<<<<<< caf\xe9\n")
    sandbox.git("commit", "-q", "-am", "marker", cwd=tree)
    marked = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", marked, noted(sandbox, "1"), cwd=tree, check=True)
    undecoded = refused(1, "leftover merge conflict marker at latin.txt:1", "merge", "1", marked)
    if undecoded:
        return replay_probe.fail(undecoded)
    hook = tree / ".github" / "plan-release.py"
    hook.parent.mkdir()
    hook.write_text("import sys\nsys.stderr.buffer.write(b'no tag caf\\xe9')\nsys.exit(1)\n")
    (tree / "latin.txt").write_text("x\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "hook", cwd=tree)
    hooked = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", hooked, noted(sandbox, "1"), cwd=tree, check=True)
    release = refused(1, "use-landing: UnicodeDecodeError", "merge", "1", hooked)
    if release:
        return replay_probe.fail(release)
    hook.write_bytes(b"# caf\xe9\n")
    sandbox.git("commit", "-q", "-am", "latin hook", cwd=tree)
    latin = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", latin, noted(sandbox, "1"), cwd=tree, check=True)
    before = rev(sandbox, sandbox.repository, "main")
    altered = refused(1, "use-landing: UnicodeDecodeError", "merge", "1", latin)
    if altered or rev(sandbox, sandbox.repository, "main") != before:
        return replay_probe.fail(altered or "a release hook that is not UTF-8 moved main")
    return 0


def ignoring(work, added, pattern, kept, source=".git/info/exclude", link=False):
    """The merge of a change adding the files ADDED, or a submodule entry there when LINK, into a checkout that holds the files KEPT, ignored by PATTERN in SOURCE;
    its run, its sandbox and whether the base stayed."""
    sandbox = setup(work)
    tree, head = worker(sandbox)
    for name in added:
        if link:
            sandbox.git("update-index", "--add", "--cacheinfo", f"160000,{head},{name}", cwd=tree)
            sandbox.git("commit", "-q", "-m", "link", cwd=tree)
        else:
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            commit_in(sandbox, tree, name, "branch\n", "add")
    # a removal in the same move excuses no other file
    sandbox.git("rm", "-q", "a b.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "remove", cwd=tree)
    head = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=tree, check=True)
    if source == "global":
        replay_probe.write_text(sandbox.work, "excludes", f"{pattern}\n")
        sandbox.git("config", "core.excludesFile", sandbox.work / "excludes")
    else:
        with (sandbox.repository / source).open("a") as lines:
            lines.write(f"{pattern}\n")
    for name in kept:
        (sandbox.repository / name).parent.mkdir(parents=True, exist_ok=True)
        # a name ending in `/.git` makes the folder above it a repository of its own
        if name.endswith("!"):
            (sandbox.repository / name[:-1]).mkdir(mode=0)
        elif name.endswith("@"):
            (sandbox.repository / name[:-1]).symlink_to(sandbox.work)
        elif name.endswith("/.git"):
            sandbox.git("init", "-q", cwd=(sandbox.repository / name).parent)
        else:
            replay_probe.write_text(sandbox.repository, name, "mine\n")
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    for name in kept:
        if name.endswith("!"):
            (sandbox.repository / name[:-1]).chmod(0o700)
    return run, sandbox, bases(sandbox) == before


def case_keeps_ignored(work):
    # what the branch adds, the pattern and its source, the local files git ignores, and the ones the refusal names
    lost = [
        (["local.env"], "*.env", ".git/info/exclude", ["local.env"], "local.env"),
        (["conf/a.env"], "/conf", ".gitignore", ["conf"], "conf"),
        (["conf"], "/conf", "global", ["conf/a.env"], "conf"),
        (["b.env", "a.env"], "*.env", ".git/info/exclude", ["b.env", "a.env"], "a.env, b.env"),
        (["vendor/lib/x.txt"], "/vendor", ".git/info/exclude", ["vendor/lib/.git", "vendor/lib/x.txt"], "vendor/lib/x.txt"),
        (["vendor/lib"], "/vendor", ".git/info/exclude", ["vendor/lib/.git"], "vendor/lib"),
        # a repository nested there that nothing ignores
        (["nested/a.env"], "*.env", ".git/info/exclude", ["nested/.git", "nested/a.env"], "nested/a.env"),
        # a link to a folder, written `<name>@`, where the move writes a folder
        (["link/x.env"], "/link", ".git/info/exclude", ["link@"], "link"),
        # a folder that cannot be listed, written `<name>!`, where the move writes a file over its parent
        (["conf"], "/conf", ".git/info/exclude", ["conf/sub!"], "conf"),
    ]
    # only a filesystem that ignores case makes these one file
    if (SCRIPTS / "USE-BOARD.PY").exists():
        lost += [(["local.env"], "*.env", ".git/info/exclude", ["Local.env"], "local.env"),
                 (["conf/a.env"], "/Conf", ".git/info/exclude", ["Conf"], "conf"),
                 (["conf"], "/Conf", ".git/info/exclude", ["Conf/a.env"], "conf")]
    for number, (added, pattern, source, kept, named) in enumerate(lost):
        run, sandbox, stayed = ignoring(work / str(number), added, pattern, kept, source)
        held = all((sandbox.repository / name.rstrip("@!")).exists() for name in kept)
        if run.returncode != 1 or f"ignored files, {named}," not in run.stderr or not stayed or not held:
            return replay_probe.fail(f"a merge adding {added} over the ignored {kept} exited {run.returncode}: {run.stdout}{run.stderr}; kept {held}, base stayed {stayed}")
    # an ignored file the merge leaves alone refuses nothing: one beside what it adds, or one in the folder of a submodule entry it adds
    for name, added, pattern, kept, link in (("beside", "conf/a.txt", "*.env", "conf/mine.env", False), ("link", "build", "/build", "build/x", True)):
        run, sandbox, _ = ignoring(work / name, [added], pattern, [kept], link=link)
        if run.returncode or not (sandbox.repository / kept).exists():
            return replay_probe.fail(f"a merge adding {added} beside the ignored {kept} exited {run.returncode}: {run.stderr}")
    # the move's own files stand in no way: a rename to another case, and a folder of tracked files replaced by a file
    sandbox = setup(work / "own")
    tree, _ = worker(sandbox, "c.txt")
    commit_in(sandbox, tree, "d.txt", "work\n", "add")
    sandbox.git("mv", "a.txt", "A.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "case", cwd=tree)
    (sandbox.repository / "e").mkdir()
    commit_in(sandbox, sandbox.repository, "e/f.txt", "base\n", "folder")
    sandbox.git("push", "-q", "origin", "main")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    sandbox.git("rm", "-q", "-r", "e", cwd=tree)
    commit_in(sandbox, tree, "e", "work\n", "file")
    head = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=tree, check=True)
    run = merged(sandbox, tree, head)
    if run.returncode:
        return replay_probe.fail(f"a merge of a case rename and a folder turned file exited {run.returncode}: {run.stderr}")
    # nor do a tracked link turned into a folder, whose target stays, and a dropped submodule entry, whose folder stays
    sandbox = setup(work / "dropped")
    (sandbox.work / "target").mkdir()
    replay_probe.write_text(sandbox.work / "target", "f", "mine\n")
    (sandbox.repository / "l").symlink_to(sandbox.work / "target")
    sandbox.git("add", "l")
    sandbox.git("update-index", "--add", "--cacheinfo", f"160000,{rev(sandbox, sandbox.repository, 'HEAD')},sub")
    sandbox.git("commit", "-q", "-m", "link and submodule")
    sandbox.git("push", "-q", "origin", "main")
    (sandbox.repository / "sub").mkdir()
    replay_probe.write_text(sandbox.repository / "sub", "held", "mine\n")
    tree, _ = worker(sandbox)
    sandbox.git("rm", "-q", "--cached", "l", "sub", cwd=tree)
    (tree / "l").unlink()
    (tree / "l").mkdir()
    replay_probe.write_text(tree / "l", "f", "branch\n")
    sandbox.git("add", "l/f", cwd=tree)
    sandbox.git("commit", "-q", "-m", "drop", cwd=tree)
    head = rev(sandbox, tree, "HEAD")
    script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=tree, check=True)
    run = merged(sandbox, tree, head)
    held = all(path.exists() for path in (sandbox.work / "target" / "f", sandbox.repository / "sub" / "held"))
    return replay_probe.fail(f"a merge of a link turned folder and a dropped submodule exited {run.returncode}: {run.stderr}") if run.returncode or not held else 0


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


def case_hung_merge(work):
    """A merge whose git hangs in a hook: before origin takes the push it leaves no tag and the change open; after origin or the base moved it closes the change."""
    environment = {"TEAMWORK_TOOL_TIMEOUT": "3"}
    for place, hook, taken in (("repository", "pre-push", False), ("origin", "post-receive", True), ("repository", "post-merge", True)):
        sandbox = setup(work / hook)
        tree, head = worker(sandbox)
        folder = sandbox.origin / "hooks" if place == "origin" else sandbox.repository / ".git" / "hooks"
        replay_probe.write_text(folder, hook, "#!/bin/sh\nexec sleep 8\n").chmod(0o755)
        sandbox.environment.update(environment)
        run = merged(sandbox, tree, head)
        here, there = bases(sandbox)
        state, tags = change_state(sandbox), sandbox.git("tag").split()
        if taken and (run.returncode or here != there or state != "CLOSED"):
            return replay_probe.fail(f"a hung {hook}: exit {run.returncode}: {run.stderr[-300:]}; bases {here[:9]} {there[:9]}, change {state}")
        if not taken and (not run.returncode or "check the state" not in run.stderr or "nothing was merged" in run.stderr or state != "OPEN" or tags or "Traceback" in run.stderr):
            return replay_probe.fail(f"a hung {hook}: exit {run.returncode}: {run.stderr[-300:]}; change {state}, tags {tags}")
    return 0


def case_hung_cleanup(work):
    """A merge stopped inside git leaves no lock file and no tag of its own, and a push git answered is not read back."""
    trials = (("a hung move of the base", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exec sleep 8', None, False),
              ("a hung tag", "reference-transaction", '[ "$1" = committed ] && grep -q refs/tags/ && exec sleep 8', None, False),
              ("a hung look for origin", None, None, "remote get-url", False),
              ("an unanswering read of origin", None, None, "ls-remote", True),
              ("a hung move of the base with no origin", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exec sleep 8', None, False),
              ("another's tag of that name", None, None, None, False),
              ("a hung push and read of origin", "pre-push", "exec sleep 8", "ls-remote", False),
              ("a refused move of the base", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exit 1', None, False),
              ("a hung move of a base no worktree holds", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exec sleep 8', None, False),
              ("a refused move of a base no worktree holds", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exit 1', None, False),
              ("a refused move of the base with no origin", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exit 1', None, False),
              ("a refused move of a base no worktree holds, with no origin", "reference-transaction", '[ "$1" = prepared ] && grep -q "refs/heads/main$" && exit 1', None, False),
              ("a refused move of the base a new file blocks", "pre-push", 'touch "$(git worktree list --porcelain | sed -n "1s/^worktree //p")/b.txt"', None, False),
              ("a hung read after a hung move with no origin", "reference-transaction", f'[ "$1" = committed ] && grep -q "refs/heads/main$" && touch {work}/both && exec sleep 8', "rev-parse --verify --quiet refs/heads/main", False),
              ("a hung read after a refused move with no origin", "reference-transaction", f'[ "$1" = prepared ] && grep -q "refs/heads/main$" && touch {work}/refused && exit 1', "rev-parse --verify --quiet refs/heads/main", False),
              ("a hung read after the base moved", "reference-transaction", f'[ "$1" = committed ] && grep -q "refs/heads/main$" && touch {work}/moved', "rev-parse --verify --quiet refs/heads/main", True))
    for number, (name, hook, body, stalled, lands) in enumerate(trials):
        remote = "no origin" not in name
        sandbox = setup(work / str(number), remote)
        (sandbox.repository / ".github").mkdir()
        replay_probe.write_text(sandbox.repository, ".github/plan-release.py", "print('probe-v1')\n")
        sandbox.git("add", "-A")
        sandbox.git("commit", "-q", "-m", "a release hook")
        if remote:
            sandbox.git("push", "-q", "origin", "main")
        if name.startswith("another's"):
            sandbox.git("tag", "probe-v1")
        tree, head = worker(sandbox)
        judge(sandbox, tree, "1")
        if "no worktree holds" in name:
            sandbox.git("switch", "-q", "-c", "aside")
        if hook:
            replay_probe.write_text(sandbox.repository / ".git" / "hooks", hook, f"#!/bin/sh\n{body}\nexit 0\n").chmod(0o755)
        if stalled:
            folder = work / f"stuck-{number}"
            folder.mkdir()
            real = shutil.which("git", path=sandbox.environment["PATH"])
            flag = "both" if "hung move" in name else "refused" if "refused move" in name else "moved"
            gate = f"[ -e {work}/{flag} ] && " if "after" in name else ""
            replay_probe.write_text(folder, "git", f'#!/bin/sh\ncase " $* " in *"{stalled}"*) {gate}exec sleep 8;; esac\nexec "{real}" "$@"\n').chmod(0o755)
            sandbox.environment["PATH"] = f"{folder}:{sandbox.environment['PATH']}"
        sandbox.environment["TEAMWORK_TOOL_TIMEOUT"] = "3"
        run = script(sandbox, LANDING, "merge", "1", head, cwd=tree)
        locks = [path.name for path in (sandbox.repository / ".git").rglob("*.lock")]
        tags = sandbox.git("tag").split()
        # a failed move keeps its tags; another's tag is not this merge's to drop
        moved = "move" in name
        kept = ["probe-v1"] if lands or moved or name.startswith("another's") else []
        # a timed-out write claims nothing; a failed move prints git's error and which base to read, and claims nothing of it
        said = "read main before you retry" if moved and not lands else "check the state" if name in ("a hung tag", "a hung push and read of origin") else ""
        unsaid = (("nothing was merged", "did not take", "pull --rebase", "merged as") if moved else ("nothing was merged", "was not made", "refused the push") if "hung" in name else ())
        if bool(run.returncode) == lands or locks or tags != kept or "Traceback" in run.stderr or said not in run.stderr or any(claim in run.stderr for claim in unsaid):
            return replay_probe.fail(f"{name}: exit {run.returncode}: {run.stderr[-300:]}; locks {locks}, tags {tags}")
        # with no origin a failed move leaves the change open
        if moved and not remote and not lands and (state := change_state(sandbox)) != "OPEN":
            return replay_probe.fail(f"{name}: the change is {state} after a failed move with no origin")
    return 0


def released_sandbox(work, remote=True):
    """A sandbox whose release hook asks for the tag `probe-v1` and writes the merge's count of commits, so a second merge of one change would differ."""
    sandbox = setup(work, remote)
    (sandbox.repository / ".github").mkdir()
    replay_probe.write_text(sandbox.repository, ".github/plan-release.py",
                            "import pathlib, subprocess, sys\ncount = subprocess.run(['git', 'rev-list', '--count', sys.argv[1]], capture_output=True, text=True).stdout\n"
                            "pathlib.Path(sys.argv[3], 'version.txt').write_text(count)\nprint(f'probe-v{count}')\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "a release hook")
    if remote:
        sandbox.git("push", "-q", "origin", "main")
    return sandbox


def case_retried_merge(work):
    """A merge that landed while its change stayed open, merged again after a pull, adds no commit and closes the change as merged."""
    trials = (("an unsaved record", True, False), ("an unsaved record with no origin", False, False), ("a hung move and read with no origin", False, False),
              ("a push origin finished after the limit", True, False), ("a branch that went on", True, True))
    for number, (name, remote, further) in enumerate(trials):
        sandbox = released_sandbox(work / str(number), remote)
        # a tag elsewhere is none of the merge's
        sandbox.git("tag", "older")
        tree, head = worker(sandbox)
        record = sandbox.repository / ".teamwork" / "changes" / "1.json"
        path, hooks = sandbox.environment["PATH"], []
        if "hung move" in name or "after the limit" in name:
            hung = "hung move" in name
            folder = sandbox.repository / ".git" / "hooks" if hung else sandbox.origin / "hooks"
            body = f'[ "$1" = committed ] && grep -q "refs/heads/main$" && touch {work}/{number}/moved && exec sleep 8\nexit 0' if hung else f"touch {work}/{number}/moved\nexec sleep 8"
            hooks.append(replay_probe.write_text(folder, "reference-transaction" if hung else "post-receive", f"#!/bin/sh\n{body}\n"))
            hooks[0].chmod(0o755)
            (stuck := work / str(number) / "stuck").mkdir()
            real = shutil.which("git", path=path)
            stalled = "rev-parse --verify --quiet refs/heads/main" if hung else "ls-remote"
            replay_probe.write_text(stuck, "git", f'#!/bin/sh\ncase " $* " in *"{stalled}"*) [ -e {work}/{number}/moved ] && exec sleep 8;; esac\nexec "{real}" "$@"\n').chmod(0o755)
            sandbox.environment.update(PATH=f"{stuck}:{path}", TEAMWORK_TOOL_TIMEOUT="3")
        else:
            record.parent.chmod(0o555)
        try:
            first = merged(sandbox, tree, head)
        finally:
            record.parent.chmod(0o755)
        sandbox.environment["PATH"] = path
        sandbox.environment.pop("TEAMWORK_TOOL_TIMEOUT", None)
        for hook in hooks:
            hook.unlink()
        if not first.returncode or change_state(sandbox) != "OPEN":
            return replay_probe.fail(f"{name}: the first merge exited {first.returncode} with the change {change_state(sandbox)}: {first.stderr[-300:]}")
        if remote:
            sandbox.git("pull", "-q", "--ff-only", "--tags", "origin", "main")
        landed = rev(sandbox, sandbox.repository, "main")
        again = head
        if further:
            # a later commit taking the change back, which no judge read
            sandbox.git("rm", "-q", "b.txt", cwd=tree)
            sandbox.git("commit", "-q", "-m", "take it back", cwd=tree)
            again = rev(sandbox, tree, "HEAD")
        before = bases(sandbox) if remote else None
        record.parent.chmod(0o555)
        try:
            unsaved = merged(sandbox, tree, again)
        finally:
            record.parent.chmod(0o755)
        if unsaved.returncode != 1 or "do not merge it again: " not in unsaved.stderr or "Traceback" in unsaved.stderr:
            return replay_probe.fail(f"{name}: a retry that cannot save exited {unsaved.returncode}: {unsaved.stderr[-300:]}")
        run = merged(sandbox, tree, again)
        subjects = sandbox.git("log", "--format=%s", "main").splitlines()
        if run.returncode != 1 or f"already holds it as {landed[:9]}" not in run.stderr or "Traceback" in run.stderr or rev(sandbox, sandbox.repository, "main") != landed or (remote and bases(sandbox) != before):
            return replay_probe.fail(f"{name}: the retry exited {run.returncode}: {run.stdout}{run.stderr[-300:]}; main {landed[:9]} -> {rev(sandbox, sandbox.repository, 'main')[:9]}")
        kept = json.loads(record.read_text())
        made = sandbox.git("tag", "--points-at", landed).split()
        found = (subjects.count("Probe change (change 1)"), kept["state"], kept.get("mergeOid"), kept.get("baseOid"), kept.get("headRefOid"), kept.get("tags"))
        if found != (1, "CLOSED", landed, rev(sandbox, sandbox.repository, f"{landed}^"), head, made) or len(made) != 1:
            return replay_probe.fail(f"{name}: commits of the change, state, merge, base, head and tags are {found}")
        if f"with the tags here on that commit: {made[0]}" not in run.stderr:
            return replay_probe.fail(f"{name}: the retry does not name the tag {made}: {run.stderr[-300:]}")
    # a tip rebased since the approval is what landed, and a repository with no release hook has no tag to name
    sandbox = setup(work / "rebased")
    tree, head = worker(sandbox)
    commit_in(sandbox, sandbox.repository, "on.txt", "on\n", "base moved")
    sandbox.git("push", "-q", "origin", "main")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    tip = rev(sandbox, tree, "HEAD")
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    record.parent.chmod(0o555)
    try:
        merged(sandbox, tree, head)
    finally:
        record.parent.chmod(0o755)
    landed = rev(sandbox, sandbox.repository, "main")
    # a later commit that only quotes such a line hides no landing below it
    sandbox.git("commit", "-q", "--allow-empty", "-m", f"Follow up\n\nTeamwork-Merge: 1 {tip} {head}\n\nquoted above")
    run = merged(sandbox, tree, head)
    kept = json.loads(record.read_text())
    if f"closed as merged at {tip[:9]}, with the tags here on that commit: none" not in run.stderr or (kept.get("mergeOid"), kept.get("headRefOid")) != (landed, tip):
        return replay_probe.fail(f"a rebased tip merged again: exit {run.returncode}: {run.stderr[-300:]}")
    # no commit on the base is this change's landing unless its last line names a sha this record keeps a verdict at: not another clone's change of the
    # number, a line quoted above the end, one cut short, bytes that are no UTF-8, or a landing the base does not hold
    sandbox = setup(work / "namesake")
    tree, head = worker(sandbox)
    other = "0" * 40
    for number, said in enumerate((f"Teamwork-Merge: 1 {other} {other}".encode(), f"Teamwork-Merge: 1 {head} {head}\n\nquoted above".encode(),
                                   f"Teamwork-Merge: 1 {head}".encode(), f"Teamwork-Merge: 1 \u00ff".encode("latin-1"), f"Teamwork-Merge: 1 {head} {head}\n\nTeamwork-Merge: 2 {head} {head}".encode())):
        (message := sandbox.work / f"message-{number}").write_bytes(b"Probe change (change 1)\n\n" + said + b"\n")
        sandbox.git("-c", "i18n.commitEncoding=x-none", "commit", "-q", "--allow-empty", "-F", message)
    sandbox.git("switch", "-q", "-c", "aside")
    (message := sandbox.work / "aside").write_text(f"Probe change (change 1)\n\nTeamwork-Merge: 1 {head} {head}\n")
    sandbox.git("commit", "-q", "--allow-empty", "-F", message)
    sandbox.git("switch", "-q", "main")
    sandbox.git("push", "-q", "origin", "main")
    path = sandbox.environment["PATH"]
    (broken := work / "broken").mkdir()
    replay_probe.write_text(broken, "git", f'#!/bin/sh\ncase " $* " in *--grep=*) echo "no log today" >&2; exit 1;; esac\nexec "{shutil.which("git", path=path)}" "$@"\n').chmod(0o755)
    sandbox.environment["PATH"] = f"{broken}:{path}"
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "was not searched for an earlier merge of it: no log today" not in run.stderr or bases(sandbox) != before:
        return replay_probe.fail(f"a base git does not search: exit {run.returncode}: {run.stderr[-300:]}")
    sandbox.environment["PATH"] = path
    run = merged(sandbox, tree, head)
    if run.returncode or change_state(sandbox) != "CLOSED":
        return replay_probe.fail(f"a change beside commits that only look like its landing: exit {run.returncode}: {run.stderr[-300:]}")
    return 0


def case_refused_move(work):
    """A base move a hook refuses leaves the checkout that holds the base as it was, the person's own changes with it, and the retry merges."""
    sandbox = released_sandbox(work, remote=False)
    tree, _ = worker(sandbox)
    commit_in(sandbox, tree, "a.txt", "changed\n", "edit")
    sandbox.git("rm", "-q", "a b.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "remove", cwd=tree)
    judge(sandbox, tree, "1")
    head = rev(sandbox, tree, "HEAD")
    replay_probe.write_text(sandbox.repository, "mine.txt", "mine\n")
    sandbox.git("add", "mine.txt")
    replay_probe.write_text(sandbox.repository, "untracked.txt", "mine\n")
    hook_body = '#!/bin/sh\n[ "$1" = prepared ] && grep -q "refs/heads/main$" && exit 1\nexit 0\n'
    hook = replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction", hook_body)
    hook.chmod(0o755)
    before = sandbox.git("status", "--porcelain"), rev(sandbox, sandbox.repository, "main")
    for attempt in ("the merge", "the retry"):
        run = merged(sandbox, tree, head)
        after = sandbox.git("status", "--porcelain"), rev(sandbox, sandbox.repository, "main")
        if run.returncode != 1 or after != before or "move your own edits" in run.stderr or "do not commit" in run.stderr or "read main before you retry" not in run.stderr:
            return replay_probe.fail(f"{attempt}: exit {run.returncode}: {run.stderr[-300:]}; status and main {before} -> {after}")
        sandbox.git("tag", "-d", *sandbox.git("tag").split())
    hook.unlink()
    run = merged(sandbox, tree, head)
    if run.returncode or (sandbox.repository / "mine.txt").read_text() != "mine\n":
        return replay_probe.fail(f"the merge once the hook is gone: exit {run.returncode}: {run.stderr[-300:]}")
    # a file the hook only touched is taken back with the rest
    sandbox = released_sandbox(work / "touched", remote=False)
    tree, head = worker(sandbox)
    replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction",
                            f'#!/bin/sh\n[ "$1" = prepared ] && grep -q "refs/heads/main$" && touch -t 200001010000 "{sandbox.repository}/b.txt" && exit 1\nexit 0\n').chmod(0o755)
    before = sandbox.git("status", "--porcelain")
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "do not commit" in run.stderr or sandbox.git("status", "--porcelain") != before:
        return replay_probe.fail(f"a file touched while the move was refused: exit {run.returncode}: {run.stderr[-300:]}")
    # a checkout that fails partway leaves a file the failure names, and no retry asks to commit it
    sandbox = setup(work / "partway", remote=False)
    (locked := sandbox.repository / "sub").mkdir()
    replay_probe.write_text(locked, "x.txt", "base\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "sub")
    tree, _ = worker(sandbox, "a.txt", "changed\n")
    commit_in(sandbox, tree, "sub/x.txt", "changed\n", "sub")
    judge(sandbox, tree, "1")
    head = rev(sandbox, tree, "HEAD")
    locked.chmod(0o555)
    try:
        runs = [merged(sandbox, tree, head), merged(sandbox, tree, head)]
    finally:
        locked.chmod(0o755)
    if runs[0].returncode != 1 or "may still hold the merge's files, so do not commit them: a.txt" not in runs[0].stderr \
            or runs[1].returncode != 1 or "commit none of what a failed merge left there" not in runs[1].stderr:
        return replay_probe.fail(f"a checkout that failed partway: exits {[run.returncode for run in runs]}: {runs[0].stderr[-300:]} {runs[1].stderr[-300:]}")
    # a listing of what is left that fails or hangs still warns
    for name, answer, said in (("unlisted", 'echo "no status today" >&2 && exit 1', "no status today"), ("unanswered", "exec sleep 8", "check the state")):
        sandbox = released_sandbox(work / name, remote=False)
        tree, head = worker(sandbox)
        flag = work / f"{name}-refused"
        replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction", f'#!/bin/sh\n[ "$1" = prepared ] && grep -q "refs/heads/main$" && touch {flag} && exit 1\nexit 0\n').chmod(0o755)
        (failing := work / f"{name}-git").mkdir()
        replay_probe.write_text(failing, "git", f'#!/bin/sh\ncase " $* " in *" status "*) [ -e {flag} ] && {answer};; esac\nexec "{shutil.which("git", path=sandbox.environment["PATH"])}" "$@"\n').chmod(0o755)
        sandbox.environment.update(PATH=f"{failing}:{sandbox.environment['PATH']}", TEAMWORK_TOOL_TIMEOUT="3")
        run = merged(sandbox, tree, head)
        if run.returncode != 1 or "do not commit them: " not in run.stderr or said not in run.stderr or "read main before you retry" not in run.stderr or "Traceback" in run.stderr:
            return replay_probe.fail(f"a refused move whose leftovers are {name}: exit {run.returncode}: {run.stderr[-300:]}")
    # a merge `origin` took takes its files back out of the checkout too
    sandbox = released_sandbox(work / "pushed")
    tree, head = worker(sandbox)
    replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction", hook_body).chmod(0o755)
    before = sandbox.git("status", "--porcelain"), rev(sandbox, sandbox.repository, "main")
    run = merged(sandbox, tree, head)
    after = sandbox.git("status", "--porcelain"), rev(sandbox, sandbox.repository, "main")
    if run.returncode != 1 or after != before or "do not commit" in run.stderr or change_state(sandbox) != "CLOSED" or bases(sandbox)[1] == before[1]:
        return replay_probe.fail(f"a refused move after the push: exit {run.returncode}: {run.stderr[-300:]}; status and main {before} -> {after}")
    # a base no worktree holds leaves the folder the merge runs in as it was
    sandbox = released_sandbox(work / "unheld", remote=False)
    tree, head = worker(sandbox)
    sandbox.git("switch", "-q", "-c", "aside")
    replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction", hook_body).chmod(0o755)
    before = sandbox.git("status", "--porcelain", cwd=tree), sandbox.git("status", "--porcelain")
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "do not commit" in run.stderr or (sandbox.git("status", "--porcelain", cwd=tree), sandbox.git("status", "--porcelain")) != before:
        return replay_probe.fail(f"a refused move of a base no worktree holds: exit {run.returncode}: {run.stderr[-300:]}")
    # a base that is not read after the refusal is claimed nothing of, so its checkout is left and the failure warns against committing
    sandbox = released_sandbox(work / "unread", remote=False)
    tree, head = worker(sandbox)
    flag = work / "refused"
    replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction", f'#!/bin/sh\n[ "$1" = prepared ] && grep -q "refs/heads/main$" && touch {flag} && exit 1\nexit 0\n').chmod(0o755)
    (stuck := work / "stuck").mkdir()
    replay_probe.write_text(stuck, "git", f'#!/bin/sh\ncase " $* " in *"rev-parse --verify --quiet refs/heads/main"*) [ -e {flag} ] && exec sleep 8;; esac\nexec "{shutil.which("git", path=sandbox.environment["PATH"])}" "$@"\n').chmod(0o755)
    sandbox.environment.update(PATH=f"{stuck}:{sandbox.environment['PATH']}", TEAMWORK_TOOL_TIMEOUT="3")
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "do not commit them" not in run.stderr or not (sandbox.repository / "b.txt").exists():
        return replay_probe.fail(f"a refused move of a base then not read: exit {run.returncode}: {run.stderr[-300:]}")
    # a hook that also edits a file the merge wrote keeps its edit, and the failure warns against committing
    sandbox = released_sandbox(work / "edited", remote=False)
    tree, head = worker(sandbox)
    replay_probe.write_text(sandbox.repository / ".git" / "hooks", "reference-transaction",
                            f'#!/bin/sh\n[ "$1" = prepared ] && grep -q "refs/heads/main$" && echo person > "{sandbox.repository}/b.txt" && exit 1\nexit 0\n').chmod(0o755)
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "do not commit them: " not in run.stderr or (sandbox.repository / "b.txt").read_text() != "person\n":
        return replay_probe.fail(f"a file edited while the move was refused: exit {run.returncode}: {run.stderr[-300:]}")
    return 0


def case_half_done(work):
    loud = "#!/bin/sh\nprintf 'hook says \\377\\n' >&2\n"

    def hook(folder, name, body):
        replay_probe.write_text(folder, name, body).chmod(0o755)

    def released(name):
        sandbox = setup(work / name)
        (sandbox.repository / ".github").mkdir()
        replay_probe.write_text(sandbox.repository, ".github/plan-release.py", "print('probe-v1')\n")
        sandbox.git("add", "-A")
        sandbox.git("commit", "-q", "-m", "a release hook")
        sandbox.git("push", "-q", "origin", "main")
        return sandbox

    def failed(run, *said):
        return run.returncode != 1 or "Traceback" in run.stderr or any(word not in run.stderr for word in said)

    # a checkout on the base moves by `merge --ff-only`, one elsewhere by `update-ref`
    for name, held in (("held", True), ("unheld", False)):
        sandbox = released(name)
        tree, head = worker(sandbox)
        if not held:
            sandbox.git("switch", "-q", "-c", "elsewhere")
        for each in ("pre-push", "reference-transaction", "post-merge"):
            hook(sandbox.repository / ".git" / "hooks", each, loud)
        run = merged(sandbox, tree, head)
        if run.returncode or bases(sandbox) != (run.stdout.strip(),) * 2 or change_state(sandbox) != "CLOSED":
            return replay_probe.fail(f"{name}: a merge under loud hooks exited {run.returncode}: {run.stderr.strip()[-300:]}")
    sandbox = released("refused")
    tree, head = worker(sandbox)
    hook(sandbox.origin / "hooks", "pre-receive", loud + "exit 1\n")
    # the tag is dropped under a loud hook too
    hook(sandbox.repository / ".git" / "hooks", "reference-transaction", loud)
    before = bases(sandbox)
    run = merged(sandbox, tree, head)
    if failed(run, "origin refused the push", "hook says \\xff") or bases(sandbox) != before or sandbox.git("tag").split():
        return replay_probe.fail(f"a push a loud hook refused: exit {run.returncode}: {run.stderr.strip()[-300:]}")

    line = b"/.teamwork/changes/\n"
    for name, old, new in (("absent", None, line), ("ended", b"x\n", b"x\n" + line), ("record", b"\xff", b"\xff\n" + line)):
        sandbox = setup(work / name)
        exclude = sandbox.repository / ".git" / "info" / "exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.unlink(missing_ok=True) if old is None else exclude.write_bytes(old)
        tree, head = worker(sandbox)
        if exclude.read_bytes() != new:
            return replay_probe.fail(f"{name}: info/exclude holds {exclude.read_bytes()!r}")
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    kept = record.read_text()
    polled = (f"import sys; sys.path.insert(0, {str(SCRIPTS.parents[2] / 'lib')!r}); import landing_git; "
              "print(landing_git.starts(), landing_git.pulls('all'))")
    broken = [(name, "\udfff") for name in ("title", "body", "headRefName", "base", "state", "updatedAt", "mergedAt", "mergeOid", "baseOid", "headRefOid")]
    for field, value in [*broken, ("mergedAt", "\ud800"), *((name, "a\0b") for name in ("headRefName", "base", "mergeOid", "baseOid", "headRefOid"))]:
        record.write_text(json.dumps({**json.loads(kept), "mergeOid": head, "headRefOid": head, "baseOid": head, field: value}))
        run = merged(sandbox, sandbox.repository, head)
        read = sandbox.python("-c", polled)
        if failed(run, "cannot read", f"wrong {field}") or read.returncode or read.stdout.strip() != "{} []" or "left out" not in read.stderr:
            return replay_probe.fail(f"a record with a broken {field}: merge exit {run.returncode}: {run.stderr.strip()[-200:]}; polled exit {read.returncode}: {read.stdout}{read.stderr[-200:]}")
    record.write_text(kept)
    # a body holding a NUL is filed, so it is read
    (sandbox.work / "nul.md").write_bytes(b"a\0b\n")
    filed = script(sandbox, LANDING, "change", "probe-worker", "Nul (task 1)", sandbox.work / "nul.md", cwd=tree)
    found = script(sandbox, LANDING, "find", "1", cwd=tree)
    if filed.returncode or found.returncode or "2.json" not in found.stdout:
        return replay_probe.fail(f"a body holding a NUL: change exit {filed.returncode}; find exit {found.returncode}: {found.stdout}{found.stderr[-300:]}")

    before = bases(sandbox)
    record.parent.chmod(0o555)
    try:
        said = script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=tree)
        run = merged(sandbox, tree, head)
    finally:
        record.parent.chmod(0o755)
    if failed(said, "pick-verdict: ", "Permission denied") or said.stdout:
        return replay_probe.fail(f"a verdict in a read-only folder: exit {said.returncode}: {said.stdout}{said.stderr[-300:]}")
    after = bases(sandbox)
    if after == before or failed(run, f"merged as {after[0][:9]} on origin, so do not merge it again", "Permission denied"):
        return replay_probe.fail(f"a merge in a read-only folder: exit {run.returncode}: {run.stderr.strip()[-300:]}; the bases moved {before} -> {after}")

    # an unsaved merge says where it landed; one whose checkout did not move says only git's error, the base to read and the failed save
    for name, remote in (("alone", False), ("locked", True)):
        sandbox = setup(work / name, remote)
        tree, head = worker(sandbox)
        records = sandbox.repository / ".teamwork" / "changes"
        if remote:
            (sandbox.repository / ".git" / "index.lock").write_text("")
        records.chmod(0o555)
        try:
            run = merged(sandbox, tree, head)
        finally:
            records.chmod(0o755)
        landed = rev(sandbox, sandbox.origin, "refs/heads/main") if remote else rev(sandbox, sandbox.repository, "main")
        said = ("index.lock", "read main before you retry", "Permission denied") if remote else (f"merged as {landed[:9]}, so do not merge it again", "Permission denied")
        if failed(run, *said):
            return replay_probe.fail(f"{name}: an unsaved merge exited {run.returncode}: {run.stderr.strip()[-500:]}")

    sandbox = setup(work / "deleted", remote=False)
    tree, head = worker(sandbox)
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    sandbox.git("update-ref", "-d", "refs/heads/probe-worker")
    for run in (script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=sandbox.repository), merged(sandbox, sandbox.repository, head)):
        if failed(run, "change 1: no branch probe-worker in this repository"):
            return replay_probe.fail(f"with the branch deleted: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")
    return 0


def case_manifest_bytes(work):
    manifest, good = "probe/.claude-plugin/plugin.json", b'{"name": "probe", "version": "0.1.0"}\n'
    hook = (SCRIPTS.parents[3] / ".github" / "plan-release.py").read_text()

    def landing(name, base, changed, path=manifest):
        sandbox = setup(work / name)
        (sandbox.repository / ".github").mkdir()
        replay_probe.write_text(sandbox.repository, ".github/plan-release.py", hook)
        (sandbox.repository / manifest).parent.mkdir(parents=True)
        (sandbox.repository / manifest).write_bytes(base)
        sandbox.git("add", "-A")
        sandbox.git("commit", "-q", "-m", "a plugin")
        sandbox.git("push", "-q", "origin", "main")
        tree, _ = worker(sandbox)
        (tree / path).parent.mkdir(exist_ok=True)
        (tree / path).write_bytes(changed)
        sandbox.git("commit", "-q", "-am", "the manifest", cwd=tree) if path == manifest else commit_in(sandbox, tree, path, changed.decode(), "beside")
        head = rev(sandbox, tree, "HEAD")
        script(sandbox, VERDICT, "--gaps", "--change", "1", head, noted(sandbox, "1"), cwd=tree, check=True)
        before = bases(sandbox)
        return sandbox, merged(sandbox, tree, head), before

    for name, text in (("latin", b'{"name": "probe", "version": "0.1.0", "description": "caf\xe9"}\n'), ("wide", good.decode().encode("utf-16")), ("marked", b"\xef\xbb\xbf" + good),
                       ("cut", b"{"), ("deep", b"[" * 100000), ("list", b"[]\n"), ("null", b"null\n"), ("scalar", b"1\n")):
        sandbox, run, before = landing(name, good, text)
        if run.returncode != 1 or "Traceback" in run.stderr or f"{manifest}: it " not in run.stderr or bases(sandbox) != before:
            return replay_probe.fail(f"{name}: a merge leaving a broken manifest exited {run.returncode}: {run.stderr.strip()[-400:]}")
    sandbox, run, _ = landing("set", good, b'{"name": "probe", "version": "0.1.0", "description": "x"}\n')
    if run.returncode or sandbox.git("tag", cwd=sandbox.origin).split() != ["probe-v0.1.1"]:
        return replay_probe.fail(f"a version set in place: exit {run.returncode}: {run.stderr.strip()[-400:]}")
    sandbox, run, before = landing("twice", good, b'{"name": "probe", "version": "0.1.0", "version": "0.1.0"}\n')
    if run.returncode != 1 or "could not be set to 0.1.1" not in run.stderr or bases(sandbox) != before:
        return replay_probe.fail(f"a version that cannot be set in place: exit {run.returncode}: {run.stderr.strip()[-400:]}")
    # every broken manifest is named in one refusal
    sandbox, run, _ = landing("both", good, b"{")
    tree = sandbox.repository / ".claude" / "worktrees" / "probe-worker"
    replay_probe.write_text(tree, "probe/other.txt", "x\n")
    (tree / "second" / ".claude-plugin").mkdir(parents=True)
    replay_probe.write_text(tree, "second/.claude-plugin/plugin.json", "{")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "a second", cwd=tree)
    said = sandbox.python(sandbox.repository / ".github" / "plan-release.py", "main", "probe-worker", cwd=sandbox.repository)
    if said.returncode != 1 or any(f"{plugin}/.claude-plugin/plugin.json: it " not in said.stderr for plugin in ("probe", "second")):
        return replay_probe.fail(f"two broken manifests: exit {said.returncode}: {said.stderr[-400:]}")
    replay_probe.write_text(tree, "probe/.claude-plugin/plugin.json", good.decode())
    sandbox.git("rm", "-qr", "--cached", "second", cwd=tree)
    sandbox.git("add", "probe", cwd=tree)
    # a name no filesystem here takes, listed as it is
    sandbox.git("config", "core.quotePath", "false")
    blob = sandbox.git("rev-parse", "main:a.txt").strip()
    subprocess.run(["git", "update-index", "--add", "--cacheinfo", b"100644," + blob.encode() + b",probe/-caf\xe9"], cwd=tree, env=sandbox.environment, check=True)
    sandbox.git("commit", "-q", "-m", "a name", cwd=tree)
    said = sandbox.python(sandbox.repository / ".github" / "plan-release.py", "main", "probe-worker", cwd=sandbox.repository)
    if said.returncode != 1 or "Traceback" in said.stderr or "(first: probe/-caf\\udce9)" not in said.stderr:
        return replay_probe.fail(f"a file name that is no UTF-8: exit {said.returncode}: {said.stderr[-400:]}")
    # a folder no filesystem here takes, so its set version has nowhere to be written
    blob = sandbox.git("rev-parse", "main:probe/.claude-plugin/plugin.json").strip()
    subprocess.run(["git", "update-index", "--add", "--cacheinfo", b"100644," + blob.encode() + b",odd\xe9/.claude-plugin/plugin.json"], cwd=tree, env=sandbox.environment, check=True)
    sandbox.git("commit", "-q", "-m", "an odd folder", cwd=tree)
    sandbox.git("tag", "probe-v0.1.0", "main")
    said = sandbox.python(sandbox.repository / ".github" / "plan-release.py", "main~0", "probe-worker", work / "written", cwd=sandbox.repository)
    if said.returncode != 1 or "Traceback" in said.stderr or "odd\\udce9: its manifest" not in said.stderr:
        return replay_probe.fail(f"a plugin folder no filesystem takes: exit {said.returncode}: {said.stdout}{said.stderr[-400:]}")
    sandbox, run, _ = landing("repaired", b"{", good)
    if run.returncode or sandbox.git("tag", cwd=sandbox.origin).split() != ["probe-v0.1.0"]:
        return replay_probe.fail(f"a merge repairing the base's manifest exited {run.returncode}: {run.stderr.strip()[-400:]}")
    sandbox, run, _ = landing("beside", b"{", b"beside\n", path="docs/c.txt")
    if run.returncode:
        return replay_probe.fail(f"a merge beside a broken manifest exited {run.returncode}: {run.stderr.strip()[-400:]}")
    return 0


def case_multiline_process(work):
    sandbox = setup(work)
    session = "probe-session"
    mark = f" CLAUDE_CODE_SESSION_ID={session}"
    # rows shaped as `ps` pads them, a CR, form feed, U+2028 or byte that is no UTF-8 inside a command line, and rests of a command line holding newlines, each no process
    parents = f"  500     1 /usr/local/bin/claude --name probe\fformfeed\rrow\udcff\nb\".encode()),' tail\nx 5 y\n5 x y\n\u00b2 \u00b2 tail\nz 500 1 /usr/bin/claude --name middle\n\u0665\u0660\u0660 1 /usr/bin/claude --name arabic\n9\n"
    timed = f"  600    00:10 python3 probe\fformfeed\rrow{mark}\n601 1:00:10 python3 hour{mark}\n602 00:10 other CLAUDE_CODE_SESSION_ID=probe\udcff-session\nz 603 00:10 middle{mark}\nrest of the line{mark}\n"
    watched = (f"  700     1   700    00:10   0:00.10 python3 probe\rformfeed{mark}\n\u00b2 \u00b2 \u00b2 00:10 0:00.10 tail{mark}\n702 1 702 00:10 0:00.10 other CLAUDE_CODE_SESSION_ID=probe\udcff-session\n"
               f"703 1 703 00:10 cpu{mark}\n703 1 703 00:10 none tail{mark}\n704 1 704 none 0:00.10 tail{mark}\n705 1 \u00b2 00:10 0:00.10 tail{mark}\n9\n")
    beating = (f"800 python3 probe\r\f/x/monitors/print-team-gaps.py \u2028{mark}\n801 python3 other.py CLAUDE_CODE_SESSION_ID=idle-session\n"
               "900 x\u2028901 /probe-folder/run\n\u00b2 /probe-folder/rest\n9\udcff02 /probe-folder/byte\n"
               "803 python3 /x/monitors/print-team-gaps.py CLAUDE_CODE_SESSION_ID=other\udcff-session\n")
    stand_in = sandbox.bin / "ps"
    stand_in.write_text(f"#!/usr/bin/env python3\nimport os, sys\nform = ' '.join(sys.argv[1:])\nown = f'{{os.getppid()}} /probe-folder/own\\n'\nsys.stdout.buffer.write({{'-A -o pid=,ppid=,command=': {parents!r}, '-E -ww -A -o pid=,etime=,command=': {timed!r}, "
                        f"'-E -ww -A -o pid=,ppid=,pgid=,etime=,time=,command=': {watched!r}, '-E -ww -A -o pid=,command=': {beating!r}, '-A -o pid=,command=': {beating!r} + own}}[form].encode(errors='surrogateescape'))\n")
    stand_in.chmod(0o755)
    read = (f"import importlib.util, json, os, sys; sys.path.insert(0, {str(SCRIPTS.parents[2] / 'lib')!r}); import agent_claude, background_work; os.getppid = lambda: 500; "
            f"spec = importlib.util.spec_from_file_location('criteria', {str(SCRIPTS / 'run-criteria.py')!r}); criteria = importlib.util.module_from_spec(spec); spec.loader.exec_module(criteria); criteria.call_limit = criteria.run_limit = 60; "
            f"killed = []; os.kill = lambda pid, sent: killed.append(pid); criteria.end_strays('/probe-folder'); "
            f"print(json.dumps([agent_claude.nearest_claude(), background_work.running_commands({session!r}), [root for root, *_ in background_work.runs([{session!r}])[{session!r}]], "
            f"*map(background_work.heartbeat_running, [{session!r}, 'idle-session', 'other-session']), killed]))")
    run = sandbox.python("-c", read)
    expected = [["/usr/local/bin/claude", "--name", "probe", "formfeed", "row\ufffd"], [600, 601], [700], True, False, False, [900]]
    if run.returncode or json.loads(run.stdout) != expected:
        return replay_probe.fail(f"a command line holding a break was misread: exit {run.returncode}, {run.stdout}{run.stderr[-300:]}")


MANIFEST = "probe/.claude-plugin/plugin.json"


def manifest(version, name="probe", note="a"):
    # the filler keeps `version` and `note` in separate hunks, so edits of the two merge cleanly
    return json.dumps({"name": name, "version": version, **{f"gap{n}": n for n in range(8)}, "note": note}, indent=2) + "\n"


SYMLINK = object()  # in the files of a base or a change, a file turned into a link


def put(folder, name, text):
    if text is SYMLINK:
        (folder / name).unlink(missing_ok=True)
        (folder / name).symlink_to("a.txt")
    else:
        replay_probe.write_text(folder, name, text)


def since(work, rebase, fix, base=None, ref=(), of=None, own=None, change=True, within="."):
    """`pick-verdict.py --since` on an approved change of a binary file, `code.py` and `b.txt`, after the base moved, by the files BASE too, and the branch was
    rebased when REBASE, and after FIX of its tree; the run, the files it names and whether change 1 kept a second verdict."""
    sandbox = setup(work)
    (sandbox.repository / MANIFEST).parent.mkdir(parents=True)
    replay_probe.write_text(sandbox.repository, MANIFEST, manifest("1.0.0"))
    replay_probe.write_text(sandbox.repository, "probe/plugin.json", manifest("1.0.0"))
    replay_probe.write_text(sandbox.repository, "notes.md", "base\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "a manifest")
    tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "main", check=True).stdout.strip())
    (tree / "data.bin").write_bytes(b"\0approved")
    (tree / "code.py").write_bytes(b"first = 1\nsecond = 2\n")
    (tree / "a.txt").write_text("worked on\n")
    for name, text in (own or {}).items():
        put(tree, name, text)
    commit_in(sandbox, tree, "b.txt", "work\n", "work")
    replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
    script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", cwd=tree, check=True)
    judge(sandbox, tree, "1")
    approved = rev(sandbox, tree, "HEAD")
    sandbox.git("tag", "probe", approved, cwd=tree)  # a name that is also a folder
    if rebase:
        for name, text in {"c.txt": "base moved\n", **(base or {})}.items():
            if text is None:
                (sandbox.repository / name).unlink()
            else:
                put(sandbox.repository, name, text)
        sandbox.git("add", "-A")
        sandbox.git("commit", "-q", "-m", "moved")
        try:
            sandbox.git("rebase", "-q", "main", cwd=tree)
        except RuntimeError:
            if "b.txt" in (base or {}):  # a file the base deleted is kept as the change had it
                replay_probe.write_text(tree, "b.txt", "resolved\n")
            for name, text in (own or {}).items():
                for left in tree.glob(f"{name}*"):  # git leaves each side of a conflict of two types under a name of its own
                    left.unlink()
                put(tree, name, text)
            sandbox.git("add", "-A", cwd=tree)
            sandbox.git("-c", "core.editor=true", "rebase", "--continue", cwd=tree)
    fix(sandbox, tree)
    (tree / within).mkdir(exist_ok=True)
    run = script(sandbox, VERDICT, "--since", of or approved, *(["--ref", *ref] if ref else []), *(["--change", "1"] if change else []), cwd=tree / within)
    named = re.search(r"no judge read: (.*?)\. Brief", run.stdout)
    record = json.loads((sandbox.repository / ".teamwork" / "changes" / "1.json").read_text())
    return run, named[1].split(", ") if named else [], len(record["verdicts"]) > 1


def committed(name, data):
    def fix(sandbox, tree):
        (tree / name).write_bytes(data)
        sandbox.git("add", "-A", cwd=tree)
        sandbox.git("commit", "-q", "-m", f"fix {name}", cwd=tree)
    return fix


def reverted(name, data):
    """A commit of DATA to NAME, its work tree file then put back."""
    def fix(sandbox, tree):
        before = (tree / name).read_bytes()
        committed(name, data)(sandbox, tree)
        (tree / name).write_bytes(before)
    return fix


def several(sandbox, tree):
    for name in ("f.py", "e.py", "data.bin", "code.py", "b.txt", "a.txt"):
        (tree / name).write_text("unjudged\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "fix several", cwd=tree)


def renamed(commit):
    def fix(sandbox, tree):
        sandbox.git("mv", "code.py", "code.md", cwd=tree)
        if commit:
            sandbox.git("commit", "-q", "-m", "code becomes a document", cwd=tree)
    return fix


def head_named(sandbox, tree):
    (tree / "HEAD").write_text("a file named like the head\n")
    committed("code.py", b"unjudged = 1\n")(sandbox, tree)


def submodule(sandbox, tree):
    sandbox.git("config", "diff.ignoreSubmodules", "all", cwd=tree)
    sandbox.git("update-index", "--add", "--cacheinfo", f"160000,{rev(sandbox, tree, 'HEAD')},sub", cwd=tree)
    sandbox.git("commit", "-q", "-m", "a submodule", cwd=tree)


def ignored(sandbox, tree):
    (sandbox.repository / ".git" / "info" / "exclude").write_text("*.log\n")
    (tree / "run.log").write_text("ignored\n")


def broken_index(sandbox, tree):
    pathlib.Path(sandbox.git("rev-parse", "--git-path", "index", cwd=tree).strip()).write_bytes(b"no index")


def ours(sandbox, tree):
    """The base moves, and the branch merges it keeping its own tree, which drops the base's file."""
    replay_probe.write_text(sandbox.repository, "m.py", "the base's\n")
    sandbox.git("add", "m.py")  # not the worktrees beneath the checkout
    sandbox.git("commit", "-q", "-m", "moved")
    sandbox.git("merge", "-q", "-s", "ours", "-m", "keep ours", "main", cwd=tree)


def merging(name, text, *how):
    """The base writes TEXT to NAME, or deletes NAME for no TEXT, and the branch merges it by the options HOW, keeping its own NAME in a conflict."""
    def fix(sandbox, tree):
        path = sandbox.repository / name
        path.unlink() if text is None else path.write_text(text)
        sandbox.git("add", name)  # not the worktrees beneath the checkout
        sandbox.git("commit", "-q", "-m", "moved")
        try:
            sandbox.git("merge", "-q", "-m", "merge the base", *how, "main", cwd=tree)
        except RuntimeError:
            sandbox.git("add", name, cwd=tree)
            sandbox.git("-c", "core.editor=true", "merge", "--continue", cwd=tree)
    return fix


def executable(commit):
    def fix(sandbox, tree):
        (tree / MANIFEST).chmod(0o755)
        if commit:
            sandbox.git("commit", "-q", "-a", "-m", "an executable manifest", cwd=tree)
            (tree / MANIFEST).chmod(0o644)
    return fix


def orphan(sandbox, tree):
    sandbox.git("branch", "lone", sandbox.git("commit-tree", "-m", "lone", "HEAD^{tree}", cwd=tree).strip(), cwd=tree)


def leftover(commit, link=False):
    """A file under a name git invents for a side of a conflict, holding code, or with LINK a link to nothing; when COMMIT, committed and then gone from the work
    tree."""
    def fix(sandbox, tree):
        path = tree / f"tool.md~{rev(sandbox, tree, 'HEAD')}"
        if commit:
            committed(path.name, b"unjudged = 1\n")(sandbox, tree)
            path.unlink()
        elif link:
            path.symlink_to("nowhere")
        else:
            path.write_text("unjudged = 1\n")
    return fix


def case_since_kept(work):
    unfixed = lambda sandbox, tree: None
    noted = {MANIFEST: manifest("1.0.0", note="b")}
    judged = {"binary": (True, committed("data.bin", b"\0other"), None, "data.bin"),
              "endings": (True, committed("code.py", b"first = 1\r\nsecond = 2\r\n"), None, "code.py"),
              "resolved": (True, unfixed, {"b.txt": "the base's\n"}, "b.txt"),
              "renamed-manifest": (True, committed(MANIFEST, manifest("1.0.1", "other", "b").encode()), noted, MANIFEST),
              "reverted-code": (False, reverted("code.py", b"unjudged = 1\n"), None, "code.py"),
              "reverted-rebased": (True, reverted("code.py", b"unjudged = 1\n"), None, "code.py"),
              "reverted-manifest": (False, reverted(MANIFEST, manifest("1.0.0", "other").encode()), None, MANIFEST),
              "uncommitted": (True, lambda sandbox, tree: (tree / "code.py").write_text("unjudged = 1\n"), None, "code.py"),
              "untracked": (False, lambda sandbox, tree: (tree / "new.py").write_text("unjudged = 1\n"), None, "new.py"),
              "edited-manifest": (False, lambda sandbox, tree: (tree / MANIFEST).write_text(manifest("1.0.0", "other")), None, MANIFEST),
              "other-json": (False, committed("probe/plugin.json", manifest("1.0.1").encode()), None, "probe/plugin.json"),
              "several": (False, several, None, "a.txt, b.txt, code.py, data.bin, e.py, f.py"),
              "kept-deleted": (True, unfixed, {"a.txt": None}, "a.txt"),
              "renamed": (False, renamed(True), None, "code.py"),
              "renamed-staged": (False, renamed(False), None, "code.py"),
              "head-named": (False, head_named, None, "HEAD, code.py"),
              "submodule": (False, submodule, None, "sub"),
              "merged-dropping": (False, ours, None, "m.py"),
              "dropped-manifest": (False, merging(MANIFEST, manifest("1.0.0", note="b"), "-s", "ours"), None, MANIFEST),
              "merged-kept-deleted": (False, merging("a.txt", None), None, "a.txt"),
              "reordered-manifest": (False, committed(MANIFEST, json.dumps(dict(reversed(json.loads(manifest("1.0.0")).items()))).encode()), None, MANIFEST),
              "mode": (False, executable(True), None, MANIFEST),
              "mode-uncommitted": (False, executable(False), None, MANIFEST),
              "typed-manifest": (False, committed(MANIFEST, manifest("1.0.0").replace('"gap0": 0', '"gap0": false').encode()), None, MANIFEST)}
    for name, (rebase, fix, base, expected) in judged.items():
        run, named, kept = since(work / name, rebase, fix, base)
        if run.returncode or not run.stdout.startswith("judge again") or "the Filing bar of worker.md" not in run.stdout or named != expected.split(", ") or kept:
            return replay_probe.fail(f"{name}: exit {run.returncode}, kept {kept}, expected {expected} judged again: {run.stdout}{run.stderr[-300:]}")
    sandbox = setup(work / "odd-conflict")
    tree, _ = worker(sandbox)

    def odd(path, blob, message):
        # only the index holds the name, since some filesystems refuse it
        sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{rev(sandbox, path, blob)},odd\udcff.txt", cwd=path)
        sandbox.git("commit", "-q", "-m", message, cwd=path)

    odd(tree, "HEAD:b.txt", "the odd name")
    approved = rev(sandbox, tree, "HEAD")
    odd(sandbox.repository, "HEAD:a.txt", "the base's odd name")
    sandbox.git("reset", "-q", "--soft", "main", cwd=tree)
    sandbox.git("read-tree", "main", cwd=tree)
    sandbox.git("add", "b.txt", cwd=tree)
    odd(tree, f"{approved}:b.txt", "rebased")
    run = script(sandbox, VERDICT, "--since", approved, cwd=tree)
    if run.returncode or "no judge read: odd\\xff.txt." not in run.stdout:
        return replay_probe.fail(f"a conflict on a name that is no UTF-8: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")
    for name, fix in (("leftover-committed", leftover(True)), ("leftover-untracked", leftover(False)), ("leftover-link", leftover(False, True))):
        run, named, kept = since(work / name, False, fix)
        if run.returncode or len(named) != 1 or not named[0].startswith("tool.md~") or kept:
            return replay_probe.fail(f"{name}: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "folder-named", False, committed("code.py", b"unjudged = 1\n"), of="probe")
    if run.returncode or named != ["code.py"] or kept:
        return replay_probe.fail(f"an approved head named like a folder: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    bumped = manifest("1.0.1")
    run, named, kept = since(work / "version-conflict", True, unfixed, {MANIFEST: manifest("1.0.2")}, own={MANIFEST: bumped})
    if run.returncode or named != [MANIFEST] or kept:
        return replay_probe.fail(f"a resolved conflict of the version: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "deleted-manifest", True, unfixed, {MANIFEST: None}, own={MANIFEST: bumped})
    if run.returncode or named != [MANIFEST] or kept:
        return replay_probe.fail(f"a manifest the base deleted and the rebase kept: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "within", False, lambda sandbox, tree: (tree / MANIFEST).write_text(manifest("1.0.0", "other")), within="probe")
    if run.returncode or named != [MANIFEST] or kept:
        return replay_probe.fail(f"an uncommitted manifest read from a subfolder: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "beside-conflict", True, committed(MANIFEST, manifest("1.0.1").encode()), {"a.txt": None, "notes.md": "theirs\n"}, own={"a.txt": "mine\n", "notes.md": "mine\n"})
    if run.returncode or named != ["a.txt"] or kept:
        return replay_probe.fail(f"a version fix beside a conflicted file: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "linked-document", True, unfixed, {"notes.md": SYMLINK}, own={"notes.md": "mine\n"})
    if run.returncode or not run.stdout.startswith("merge") or not kept:
        return replay_probe.fail(f"a document the base made a symlink: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, named, kept = since(work / "document-linked", True, unfixed, {"notes.md": "theirs\n"}, own={"notes.md": SYMLINK})
    if run.returncode or not run.stdout.startswith("merge") or not kept:
        return replay_probe.fail(f"a document the change made a symlink: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    merges = {"untouched": (unfixed, None), "ignored": (ignored, None), "document": (committed("z.md", b"a note\n"), None),
              "merged-base": (merging("m.py", "the base's\n"), None),
              "version": (committed(MANIFEST, manifest("1.0.1", note="b").encode()), noted)}
    for name, (fix, base) in merges.items():
        run, named, kept = since(work / name, True, fix, base)
        if run.returncode or not run.stdout.startswith("merge") or not kept:
            return replay_probe.fail(f"{name}: exit {run.returncode}, kept {kept}, expected merge: {run.stdout}{run.stderr[-300:]}")
    refused = {"no-head": (False, orphan, "nosuch", [], "cannot read nosuch"), "no-ref": (False, orphan, None, ["nosuch"], "cannot read nosuch"),
               "no-base": (True, orphan, None, ["lone"], "cannot replay"), "no-listing": (False, broken_index, None, [], "cannot list"),
               "contained": (False, committed("code.py", b"unjudged = 1\n"), None, ["probe-worker"], "holds the head")}
    for name, (rebase, fix, of, ref, cause) in refused.items():
        run, _, kept = since(work / name, rebase, fix, ref=ref, of=of, change=name not in ("no-ref", "no-base", "contained"))
        if run.returncode != 1 or cause not in run.stderr or "Traceback" in run.stderr or kept:
            return replay_probe.fail(f"{name}: exit {run.returncode}, kept {kept}, expected {cause!r}: {run.stdout}{run.stderr[-300:]}")
    return 0


def case_since_held(work):
    def own(sandbox, tree):
        """A code commit, tagged, and a document commit after it, so `HEAD~1` and `own` each name the code."""
        committed("code.py", b"unjudged = 1\n")(sandbox, tree)
        sandbox.git("tag", "own", cwd=tree)
        sandbox.git("update-ref", "ORIG_HEAD", "HEAD", cwd=tree)
        committed("z.md", b"a note\n")(sandbox, tree)

    for name, rebase, ref in (("own-commit", False, "HEAD~1"), ("own-commit-rebased", True, "HEAD~1"), ("own-tag", True, "own"), ("own-pseudo-ref", True, "ORIG_HEAD"),
                              ("own-full-tag", True, "refs/tags/own"),
                              ("own-below-branch", True, "probe-worker~1")):
        run, _, kept = since(work / name, rebase, own, ref=[ref], change=False)
        if run.returncode != 1 or "as a branch" not in run.stderr or run.stdout or kept:
            return replay_probe.fail(f"{name}: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    def shadowed(sandbox, tree):
        own(sandbox, tree)
        sandbox.git("update-ref", "refs/remotes/main", "HEAD~1", cwd=tree)

    run, _, kept = since(work / "shadowed", False, shadowed, change=False)
    if run.returncode or not run.stdout.startswith("judge again"):
        return replay_probe.fail(f"a remote ref named like the base: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    def remote(sandbox, tree):
        sandbox.git("update-ref", "refs/remotes/origin/main", "main")

    for ref in ("origin/main", "refs/remotes/origin/main", "refs/heads/main"):
        run, _, _ = since(work / ref.replace("/", "-"), True, remote, ref=[ref], change=False)
        if run.returncode or not run.stdout.startswith("merge"):
            return replay_probe.fail(f"--ref {ref}: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    def stacked(name, before=lambda sandbox: None):
        sandbox = setup(work / name)
        sandbox.git("switch", "-q", "-c", "side")
        commit_in(sandbox, sandbox.repository, "under.py", "dropped later\n", "under")
        sandbox.git("switch", "-q", "main")
        tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "side", check=True).stdout.strip())
        commit_in(sandbox, tree, "b.txt", "work\n", "work")
        replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
        script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", "side", cwd=tree, check=True)
        before(sandbox)
        judge(sandbox, tree, "1")
        approved = rev(sandbox, tree, "HEAD")
        under = rev(sandbox, sandbox.repository, "refs/heads/side")
        sandbox.git("branch", "-f", "side", f"{under}~1")
        return sandbox, tree, approved, under

    def refused(sandbox, run, record, cause):
        before = rev(sandbox, sandbox.repository, "side"), record.read_text()
        if run.returncode != 1 or cause not in run.stderr or "Traceback" in run.stderr:
            return f"exit {run.returncode}: {run.stdout}{run.stderr[-600:]}"
        return "" if (rev(sandbox, sandbox.repository, "side"), record.read_text()) == before else "the base or the record moved"

    sandbox, tree, approved, under = stacked("moved-back")
    cause = f"side was moved back or rewritten since the verdict at {approved[:9]}, no longer holding {under[:9]}"
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    if failed := refused(sandbox, merged(sandbox, tree, approved), record, cause):
        return replay_probe.fail(f"a merge onto a base moved back: {failed}")
    commit_in(sandbox, tree, "z.md", "a note\n", "a note")
    if failed := refused(sandbox, script(sandbox, VERDICT, "--since", approved, "--change", "1", cwd=tree), record, cause):
        return replay_probe.fail(f"an approval carried on a base moved back: {failed}")
    # a judge who reads the tip against the base as it is now may approve it
    judge(sandbox, tree, "1")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode:
        return replay_probe.fail(f"a tip judged again: exit {run.returncode}: {run.stderr[-600:]}")
    # an approved head under a later commit
    sandbox, tree, approved, under = stacked("under-later")
    commit_in(sandbox, tree, "late.py", "later\n", "later")
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    if failed := refused(sandbox, merged(sandbox, tree, approved), record, f"no longer holding {under[:9]}"):
        return replay_probe.fail(f"a merge of an approved head under a later commit: {failed}")
    # a carry onto a head that already keeps a verdict from a newer base, which then moves back
    sandbox, tree, approved, under = stacked("carried-over")
    sandbox.git("branch", "-f", "side", under)
    sandbox.git("switch", "-q", "side")
    (sandbox.repository / "fixtures").mkdir()
    replay_probe.write_text(sandbox.repository, "fixtures/replay.py", "of the base\n")
    sandbox.git("add", "fixtures")  # not the worktrees beneath the checkout
    sandbox.git("commit", "-q", "-m", "a fixture")
    sandbox.git("switch", "-q", "main")
    sandbox.git("merge", "-q", "-m", "merge the base", "side", cwd=tree)
    judge(sandbox, tree, "1")
    sandbox.git("branch", "-f", "side", under)
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    if failed := refused(sandbox, script(sandbox, VERDICT, "--since", approved, "--change", "1", cwd=tree), record, "no longer holding"):
        return replay_probe.fail(f"a carry over a verdict from a newer base: {failed}")
    # a tag named like the base, at the commit moved back to when judged and at the one dropped afterwards
    sandbox, tree, approved, under = stacked("tagged", lambda sandbox: sandbox.git("tag", "side", "main"))
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    if json.loads(record.read_text())["verdicts"][-1]["forks"] != [under]:
        return replay_probe.fail(f"a tag named like the base at the judge: {record.read_text()}")
    sandbox.git("tag", "-f", "side", under)
    run = merged(sandbox, tree, approved)
    if run.returncode != 1 or f"no longer holding {under[:9]}" not in run.stderr:
        return replay_probe.fail(f"a tag named like the base at the merge: exit {run.returncode}: {run.stderr[-600:]}")
    sandbox, tree, approved, _ = stacked("odd-forks")
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    entry = json.loads(record.read_text())
    for forked in (None, "abc", [1], ["a\0"], ["main"], [""]):
        record.write_text(json.dumps({**entry, "verdicts": [{**kept, "forks": forked} for kept in entry["verdicts"]]}))
        run = merged(sandbox, tree, approved)
        if run.returncode != 1 or "wrong verdicts" not in run.stderr or "Traceback" in run.stderr:
            return replay_probe.fail(f"forks {forked!r}: exit {run.returncode}: {run.stderr[-600:]}")
    record.write_text(json.dumps(entry))
    sandbox.git("branch", "-D", "side")
    sandbox.git("tag", "side", "main")  # no branch, whatever else has its name
    run = judge(sandbox, tree, "1", check=False)
    if run.returncode != 1 or "no branch side" not in run.stderr or json.loads(record.read_text()) != entry:
        return replay_probe.fail(f"a verdict with no base: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a head with two commits it left the base from, of which the base then keeps either one
    for held in (0, 1):
        sandbox, tree, _, _ = stacked(f"two-forks-{held}")
        sandbox.git("switch", "-q", "side")
        replay_probe.write_text(sandbox.repository, "s.py", "the base's\n")
        sandbox.git("add", "s.py")  # not the worktrees beneath the checkout
        sandbox.git("commit", "-q", "-m", "the base's own")
        left = rev(sandbox, sandbox.repository, "HEAD"), rev(sandbox, tree, "HEAD")
        sandbox.git("merge", "-q", "-m", "take the branch", left[1])
        sandbox.git("switch", "-q", "main")
        sandbox.git("merge", "-q", "-m", "take the base", left[0], cwd=tree)
        judge(sandbox, tree, "1")
        approved = rev(sandbox, tree, "HEAD")
        sandbox.git("branch", "-f", "side", left[held])
        record = sandbox.repository / ".teamwork" / "changes" / "1.json"
        if failed := refused(sandbox, merged(sandbox, tree, approved), record, f"no longer holding {left[1 - held][:9]}"):
            return replay_probe.fail(f"two forks, keeping {held}: {failed}")
    sandbox, tree, approved, _ = stacked("same-head")
    judge(sandbox, tree, "1")
    run = merged(sandbox, tree, approved)
    if run.returncode:
        return replay_probe.fail(f"the same head judged again: exit {run.returncode}: {run.stderr[-600:]}")
    # a verdict kept before forks were recorded still merges
    sandbox, tree, approved, _ = stacked("unrecorded")
    sandbox.git("branch", "-f", "side", rev(sandbox, tree, "HEAD~1"))
    record = sandbox.repository / ".teamwork" / "changes" / "1.json"
    entry = json.loads(record.read_text())
    record.write_text(json.dumps({**entry, "verdicts": [{name: value for name, value in kept.items() if name != "forks"} for kept in entry["verdicts"]]}))
    run = merged(sandbox, tree, approved)
    if run.returncode:
        return replay_probe.fail(f"a verdict with no forks: exit {run.returncode}: {run.stderr[-600:]}")
    return 0


def case_staged_under(work):
    def staged(name, held, added, sparse=False):
        """The merge of a change adding ADDED, with HELD staged in the base's checkout and gone from its disk; the run, the bases around it and the index's HELD."""
        sandbox = setup(work / name)
        tree, _ = worker(sandbox)
        (tree / added).parent.mkdir(parents=True, exist_ok=True)
        commit_in(sandbox, tree, added, "added\n", "add")
        judge(sandbox, tree, "1")
        if sparse:
            sandbox.git("sparse-checkout", "set", "--no-cone", "/a.txt")
        blob = sandbox.git("rev-parse", "HEAD:a.txt").strip()
        sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{held}")
        before = rev(sandbox, sandbox.repository, "main")
        run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
        return run, (before, rev(sandbox, sandbox.repository, "main")), sandbox.git("ls-files", "--", f":(literal){held}").splitlines()

    for name, held, added, sparse in (("file-above", "x", "x/y", True), ("file-far-above", "x", "x/y/z", False), ("file-beneath", "d/mine", "d", False),
                                      ("file-far-beneath", "d/e/mine", "d", False)):
        run, (before, after), kept = staged(name, held, added, sparse)
        if run.returncode != 1 or f"files, {held}, which the merge would overwrite" not in run.stderr or before != after or kept != [held]:
            return replay_probe.fail(f"{name}: exit {run.returncode}, main {before[:9]} to {after[:9]}, index {kept}: {run.stdout}{run.stderr[-600:]}")
    # a rename only the worktree's column marks lists its old name as a field of its own, whatever letters that name starts with
    for name, old, added, held in (("rename-short", "ab", "b.txt", None), ("rename-tail", "xyzd", "d/new", None), ("rename-before", "README", "x/y", "x")):
        sandbox = setup(work / name)
        commit_in(sandbox, sandbox.repository, old, "tracked\n" * 3, "track")
        sandbox.git("push", "-q", "origin", "main")
        tree, _ = worker(sandbox)
        (tree / added).parent.mkdir(parents=True, exist_ok=True)
        commit_in(sandbox, tree, added, "added\n", "add")
        judge(sandbox, tree, "1")
        (sandbox.repository / old).rename(sandbox.repository / "A-moved")
        sandbox.git("add", "-N", "A-moved")
        if held:
            blob = sandbox.git("rev-parse", "HEAD:a.txt").strip()
            sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{held}")
        run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
        wanted = f"files, {held}, which the merge would overwrite" if held else ""
        if run.returncode != (1 if held else 0) or wanted not in run.stderr:
            return replay_probe.fail(f"{name}: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a rename the index's column marks lists its old name too, and either name is lost to a move over it
    for name, changed, lost in (("index-rename-before", "x/y", "x"), ("index-rename-old", "README", "README")):
        sandbox = setup(work / name)
        commit_in(sandbox, sandbox.repository, "README", "tracked\n" * 3, "track")
        sandbox.git("push", "-q", "origin", "main")
        tree, _ = worker(sandbox)
        (tree / changed).parent.mkdir(parents=True, exist_ok=True)
        commit_in(sandbox, tree, changed, "changed\n", "change")
        judge(sandbox, tree, "1")
        sandbox.git("mv", "README", "A-moved")
        blob = sandbox.git("rev-parse", "HEAD:a.txt").strip()
        sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{blob},x")
        run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
        if run.returncode != 1 or lost not in run.stderr.partition("files, ")[2].partition(", which the merge")[0].split(", "):
            return replay_probe.fail(f"{name}: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    sandbox = setup(work / "no-status")
    tree, _ = worker(sandbox)
    (tree / "x").mkdir()
    commit_in(sandbox, tree, "x/y", "added\n", "add")
    judge(sandbox, tree, "1")
    sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{sandbox.git('rev-parse', 'HEAD:a.txt').strip()},x")
    sandbox.git("config", "status.renames", "bogus")  # a status git cannot make
    before = rev(sandbox, sandbox.repository, "main")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    sandbox.git("config", "--unset", "status.renames")
    if run.returncode != 1 or "no list of what" not in run.stderr or before != rev(sandbox, sandbox.repository, "main") or sandbox.git("ls-files", "--", "x").split() != ["x"]:
        return replay_probe.fail(f"no-status: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a submodule told to be overlooked: the change adds one beneath a staged file, or moves one whose other commit is staged
    for name, moved, held in (("ignored-added", "x/y", "x"), ("ignored-moved", "s", "s")):
        sandbox = setup(work / name)
        first = rev(sandbox, sandbox.repository, "HEAD")
        replay_probe.write_text(sandbox.repository, ".gitmodules",
                                "".join(f'[submodule "{path}"]\n\tpath = {path}\n\turl = ./none\n\tignore = all\n' for path in ("x/y", "s")))
        (sandbox.repository / "s").mkdir()
        sandbox.git("add", ".gitmodules")
        sandbox.git("update-index", "--add", "--cacheinfo", f"160000,{first},s")
        sandbox.git("commit", "-q", "-m", "submodules")
        sandbox.git("push", "-q", "origin", "main")
        tree, _ = worker(sandbox)
        (tree / moved).mkdir(parents=True, exist_ok=True)
        sandbox.git("update-index", "--add", "--cacheinfo", f"160000,{rev(sandbox, tree, 'HEAD')},{moved}", cwd=tree)
        sandbox.git("commit", "-q", "-m", "move the submodule", cwd=tree)
        judge(sandbox, tree, "1")
        staged_as = f"160000,{rev(sandbox, sandbox.repository, 'HEAD')},s" if held == "s" else f"100644,{sandbox.git('rev-parse', 'HEAD:a.txt').strip()},x"
        sandbox.git("update-index", "--add", "--cacheinfo", staged_as)
        index, before = sandbox.git("ls-files", "--stage"), rev(sandbox, sandbox.repository, "main")
        run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
        if run.returncode != 1 or f"files, {held}, which the merge would overwrite" not in run.stderr or before != rev(sandbox, sandbox.origin, "main") or index != sandbox.git("ls-files", "--stage"):
            return replay_probe.fail(f"{name}: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a staged copy lists its source too, whose letters would read as a rename and take the entry listed after it
    sandbox = setup(work / "copy")
    commit_in(sandbox, sandbox.repository, "README", "tracked\n" * 9, "track")
    sandbox.git("push", "-q", "origin", "main")
    tree, _ = worker(sandbox)
    (tree / "x").mkdir()
    commit_in(sandbox, tree, "x/y", "added\n", "add")
    judge(sandbox, tree, "1")
    replay_probe.write_text(sandbox.repository, "w-copy", "tracked\n" * 9)
    replay_probe.write_text(sandbox.repository, "README", "tracked\n" * 9 + "more\n")
    sandbox.git("add", "README", "w-copy")
    sandbox.git("update-index", "--add", "--cacheinfo", f"100644,{sandbox.git('rev-parse', 'HEAD:a.txt').strip()},x")
    sandbox.git("config", "status.renames", "copies")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode != 1 or "files, x, which the merge would overwrite" not in run.stderr:
        return replay_probe.fail(f"copy: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    sandbox = setup(work / "autostash")
    tree, _ = worker(sandbox)
    for text in ("staged\n", "unstaged\n"):
        replay_probe.write_text(sandbox.repository, "a.txt", text)
        if text == "staged\n":
            sandbox.git("add", "a.txt")
    sandbox.git("config", "merge.autoStash", "true")
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode or sandbox.git("show", ":a.txt") != "staged\n" or (sandbox.repository / "a.txt").read_text() != "unstaged\n":
        return replay_probe.fail(f"autostash: exit {run.returncode}, index {sandbox.git('show', ':a.txt')!r}: {run.stderr[-600:]}")
    # names holding any byte: a carriage return is no newline, and bytes that are no UTF-8 are a name like any other
    for name, held, added, lost in (("return-beside", "a\n/x", "a\r", False), ("bytes-beside", "other\udce9", "x/y", False), ("bytes-above", "x/\udce9", "x", True)):
        run, (before, after), kept = staged(name, held, added)
        if run.returncode != int(lost) or (before == after) != lost or len(kept) != 1 or lost and "which the merge would overwrite" not in run.stderr:
            return replay_probe.fail(f"{name}: exit {run.returncode}, index {kept}: {run.stderr[-600:]}")
    for name, held, added in (("beside", "xy", "x/y"), ("sibling", "d/mine", "d/other"), ("longer-name", "xy", "x"), ("longer-leaf", "x/yz", "x/y")):
        run, (before, after), kept = staged(name, held, added)
        if run.returncode or before == after or kept != [held]:
            return replay_probe.fail(f"{name}: exit {run.returncode}, index {kept}: {run.stderr[-600:]}")
    return 0


def case_moved_while_judged(work):
    def stacked(name):
        """A change judged on `side`, which holds a commit beneath it; the sandbox, its tree, its head and `side` as a judge notes it."""
        sandbox = setup(work / name)
        sandbox.git("switch", "-q", "-c", "side")
        commit_in(sandbox, sandbox.repository, "under.py", "dropped later\n", "under")
        sandbox.git("switch", "-q", "main")
        tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", "side", check=True).stdout.strip())
        commit_in(sandbox, tree, "b.txt", "work\n", "work")
        replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
        script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", "side", cwd=tree, check=True)
        return sandbox, tree, rev(sandbox, tree, "HEAD"), rev(sandbox, sandbox.repository, "refs/heads/side")

    def kept(sandbox, tree, head, base):
        return script(sandbox, VERDICT, "--gaps", "--change", "1", head, base, cwd=tree)

    def said_otherwise(sandbox, under):
        """UNDER made again under another message, so the base holds its files but not the commit."""
        return sandbox.git("commit-tree", f"{under}^{{tree}}", "-p", f"{under}~1", "-m", "under, said otherwise").strip()

    for name, moved, base_of, said in (("moved-back", lambda sandbox, under: ("branch", "-f", "side", f"{under}~1"), None, "while the head was judged, no longer holding {under}"),
                                       ("rewritten", lambda sandbox, under: ("branch", "-f", "side", said_otherwise(sandbox, under)), None, "while the head was judged, no longer holding {under}"),
                                       ("by-name", None, "side", "name the sha side was at"),
                                       ("unknown", None, "0" * 40, "name the sha side was at"),
                                       ("the-head", None, "head", "while the head was judged"),
                                       ("unrelated", None, "orphan", "share no commit"),
                                       ("six-digits", None, "short", "name the sha side was at")):
        sandbox, tree, head, under = stacked(name)
        if moved:
            sandbox.git(*moved(sandbox, under))
        record = sandbox.repository / ".teamwork" / "changes" / "1.json"
        if base_of == "orphan":
            base_of = sandbox.git("commit-tree", f"{head}^{{tree}}", "-m", "a history of its own").strip()
        elif base_of == "short":
            base_of = under[:6]
        run = kept(sandbox, tree, head, head if base_of == "head" else base_of or under)
        if run.returncode != 1 or said.format(under=under[:9]) not in run.stderr or json.loads(record.read_text())["verdicts"]:
            return replay_probe.fail(f"{name}: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    sandbox, tree, head, under = stacked("moved-on")
    sandbox.git("switch", "-q", "side")
    commit_in_place = replay_probe.write_text(sandbox.repository, "more.py", "the base's\n")
    sandbox.git("add", commit_in_place)
    sandbox.git("commit", "-q", "-m", "the base moves on")
    sandbox.git("switch", "-q", "main")
    for run in (kept(sandbox, tree, head, under[:7]), merged(sandbox, tree, head)):
        if run.returncode:
            return replay_probe.fail(f"moved-on: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # the base moves on and the head is rebased onto it during the judging, then the base goes back to what the judge noted
    sandbox, tree, head, under = stacked("rebased-while-judged")
    sandbox.git("switch", "-q", "side")
    commit_in(sandbox, sandbox.repository, "more.py", "the base's\n", "the base moves on")
    sandbox.git("switch", "-q", "main")
    sandbox.git("-C", str(tree), "rebase", "-q", "side")
    run = kept(sandbox, tree, rev(sandbox, tree, "HEAD"), under)
    if run.returncode:
        return replay_probe.fail(f"rebased-while-judged: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    sandbox.git("branch", "-f", "side", under)
    run = merged(sandbox, tree, rev(sandbox, tree, "HEAD"))
    if run.returncode != 1 or "no longer holding" not in run.stderr:
        return replay_probe.fail(f"rebased-while-judged: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a commit above where the head left the base is dropped during the judging, so what the judge read still starts in the base
    sandbox, tree, head, under = stacked("rewritten-above")
    sandbox.git("switch", "-q", "side")
    commit_in(sandbox, sandbox.repository, "more.py", "the base's\n", "dropped above the fork")
    sandbox.git("switch", "-q", "main")
    above = rev(sandbox, sandbox.repository, "refs/heads/side")
    sandbox.git("branch", "-f", "side", under)
    run = kept(sandbox, tree, head, above)
    if run.returncode:
        return replay_probe.fail(f"rewritten-above: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # a head that left the noted base from two commits, of which the base drops the one listed second during the judging
    sandbox, tree, head, under = stacked("two-forks")
    one, two = (sandbox.git("commit-tree", f"{under}^{{tree}}", "-p", under, "-m", name).strip() for name in ("one", "two"))
    noted_at, left_at = (sandbox.git("commit-tree", f"{under}^{{tree}}", "-p", first, "-p", second, "-m", "both").strip() for first, second in ((one, two), (two, one)))
    sandbox.git("branch", "-f", "side", noted_at)
    sandbox.git("-C", str(tree), "reset", "-q", "--hard", left_at)
    forks = sandbox.git("merge-base", "--all", noted_at, left_at).split()
    sandbox.git("branch", "-f", "side", forks[0])
    run = kept(sandbox, tree, left_at, noted_at)
    if len(forks) != 2 or run.returncode != 1 or f"no longer holding {forks[1][:9]}" not in run.stderr:
        return replay_probe.fail(f"two-forks {forks}: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    # moved back after the verdict, which noted the base as it was
    sandbox, tree, head, under = stacked("moved-after")
    kept(sandbox, tree, head, under)
    sandbox.git("branch", "-f", "side", f"{under}~1")
    run = merged(sandbox, tree, head)
    if run.returncode != 1 or "no longer holding" not in run.stderr:
        return replay_probe.fail(f"moved-after: exit {run.returncode}: {run.stdout}{run.stderr[-600:]}")
    return 0


def case_approval_base(work):
    def probe(name, base="main"):
        sandbox = setup(work / name)
        if base != "main":
            sandbox.git("switch", "-q", "-c", base)
            commit_in(sandbox, sandbox.repository, "other.py", "of the other base\n", "other")
            sandbox.git("switch", "-q", "main")
        tree = pathlib.Path(script(sandbox, SCRIPTS / "add-worktree.py", "probe-worker", base, check=True).stdout.strip())
        commit_in(sandbox, tree, "b.txt", "work\n", "work")
        replay_probe.write_text(sandbox.work, "body.md", "Probe change. Closes #1.\n")
        script(sandbox, LANDING, "change", "probe-worker", "Probe change", sandbox.work / "body.md", base, cwd=tree, check=True)
        judge(sandbox, tree, "1")
        return sandbox, tree, rev(sandbox, tree, "HEAD")

    def carry(sandbox, tree, approved, *ref):
        run = script(sandbox, VERDICT, "--since", approved, *ref, "--change", "1", cwd=tree)
        record = json.loads((sandbox.repository / ".teamwork" / "changes" / "1.json").read_text())
        return run, record["verdicts"][-1]["sha"] == rev(sandbox, tree, "HEAD") and record["verdicts"][-1]["verdict"] == "approve"

    sandbox, tree, approved = probe("based", "side")
    commit_in(sandbox, sandbox.repository, "c.txt", "main moved\n", "moved")
    sandbox.git("rebase", "-q", "--onto", "main", "side", cwd=tree)
    run, kept = carry(sandbox, tree, approved)
    if run.returncode or not run.stdout.startswith("judge again") or "c.txt" not in run.stdout or kept:
        return replay_probe.fail(f"a branch of another base rebased onto main: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run, kept = carry(sandbox, tree, approved, "--ref", "main")
    if run.returncode != 1 or "merges into side" not in run.stderr or kept:
        return replay_probe.fail(f"a ref that is not the base: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("own-base", "side")
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    run, kept = carry(sandbox, tree, approved[:12], "--ref", "side")  # the base itself may be named
    if run.returncode or not run.stdout.startswith("merge") or not kept:
        return replay_probe.fail(f"a document fix on another base: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("rejected")
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    judge(sandbox, tree, "1", "code-fault")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode != 1 or "newest verdict holds" not in run.stderr or kept:
        return replay_probe.fail(f"an approval older than a fix at the head: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    judge(sandbox, tree, "1")
    approved = rev(sandbox, tree, "HEAD")
    commit_in(sandbox, tree, "y.md", "a note\n", "second note")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode or not kept:
        return replay_probe.fail(f"an approval newer than the fix: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    commit_in(sandbox, tree, "x.md", "a note\n", "third note")
    unjudged = rev(sandbox, tree, "HEAD")
    commit_in(sandbox, tree, "w.md", "a note\n", "fourth note")
    run, kept = carry(sandbox, tree, unjudged)
    if run.returncode != 1 or "no judge approved" not in run.stderr or kept:
        return replay_probe.fail(f"a carry from a head no judge read: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("between")
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    judge(sandbox, tree, "1", "code-fault")
    commit_in(sandbox, tree, "y.md", "a note\n", "second note")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode != 1 or "newest verdict holds" not in run.stderr or kept:
        return replay_probe.fail(f"a fix at a head before the tip: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("rejected-rebase")
    commit_in(sandbox, sandbox.repository, "c.txt", "base moved\n", "moved")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    judge(sandbox, tree, "1")
    judge(sandbox, tree, "1", "code-fault")
    run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
    if run.returncode != 1 or "newest verdict holds" not in run.stderr:
        return replay_probe.fail(f"a merge of a rebased tip sent back: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")
    sandbox.git("commit", "-q", "--amend", "-m", "reworded", cwd=tree)
    run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
    if run.returncode != 1 or "newest verdict holds" not in run.stderr:
        return replay_probe.fail(f"a merge of a rejected tip reworded: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")
    judge(sandbox, tree, "1")
    approved = rev(sandbox, tree, "HEAD")
    commit_in(sandbox, sandbox.repository, "d.txt", "base moved again\n", "moved again")
    sandbox.git("rebase", "-q", "main", cwd=tree)
    run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
    if run.returncode:
        return replay_probe.fail(f"a merge of a rebased head approved after a fix: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    for name, back in (("rejected-above", False), ("rejected-dropped", True)):
        sandbox, tree, approved = probe(name)
        commit_in(sandbox, tree, "z.md", "a note\n", "note")
        judge(sandbox, tree, "1", "code-fault")
        if back:
            sandbox.git("reset", "-q", "--hard", approved, cwd=tree)
        run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
        if run.returncode:
            return replay_probe.fail(f"{name}: a merge of an approved head under a later fix: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("reapproved")
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    judge(sandbox, tree, "1", "code-fault")
    commit_in(sandbox, tree, "y.md", "a note\n", "second note")
    judge(sandbox, tree, "1")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode != 1 or "newest verdict holds" not in run.stderr:
        return replay_probe.fail(f"an approval older than a fix a later approval follows: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, first = probe("crossed-approval")
    commit_in(sandbox, sandbox.repository, "c.txt", "base moved\n", "moved")
    sandbox.git("merge", "-q", "--no-edit", "main", cwd=tree)
    sandbox.git("merge", "-q", "--no-ff", "--no-edit", first)
    judge(sandbox, tree, "1")
    approved = rev(sandbox, tree, "HEAD")
    sandbox.git("reset", "-q", "--hard", "main", cwd=tree)
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode != 1 or "more than one commit" not in run.stderr or kept:
        return replay_probe.fail(f"an approved head that left the base from two commits: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("tagged")
    commit_in(sandbox, tree, "code.py", "unjudged = 1\n", "code")
    sandbox.git("tag", "main", "HEAD", cwd=tree)  # shadows the base under its bare name
    commit_in(sandbox, tree, "z.md", "a note\n", "note")
    run, kept = carry(sandbox, tree, approved)
    if run.returncode or "no judge read: code.py." not in run.stdout or kept:
        return replay_probe.fail(f"a tag named like the base: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("crossed")
    commit_in(sandbox, sandbox.repository, "c.txt", "base moved\n", "moved")
    sandbox.git("merge", "-q", "--no-edit", "main", cwd=tree)
    sandbox.git("merge", "-q", "--no-ff", "--no-edit", approved)
    sandbox.git("rm", "-q", "b.txt", cwd=tree)
    sandbox.git("commit", "-q", "-m", "the judged file goes", cwd=tree)
    run, kept = carry(sandbox, tree, approved)
    if run.returncode != 1 or "more than one commit" not in run.stderr or kept:
        return replay_probe.fail(f"a head that left the base from two commits: exit {run.returncode}, kept {kept}: {run.stdout}{run.stderr[-300:]}")
    run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
    if "Traceback" in run.stderr or "Error:" in run.stderr:
        return replay_probe.fail(f"a merge of a head with two merge bases: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")

    sandbox, tree, approved = probe("deleted")
    sandbox.git("rm", "-q", "a.txt")
    sandbox.git("commit", "-q", "-m", "the base drops a file")
    commit_in(sandbox, tree, "a.txt", "mine\n", "edit")
    judge(sandbox, tree, "1")
    approved = rev(sandbox, tree, "HEAD")
    try:
        sandbox.git("rebase", "-q", "main", cwd=tree)
    except RuntimeError:
        sandbox.git("add", "a.txt", cwd=tree)
        sandbox.git("-c", "core.editor=true", "rebase", "--continue", cwd=tree)
    run = script(sandbox, LANDING, "merge", "1", approved, cwd=tree)
    if run.returncode != 1 or "judge the tip again" not in run.stderr:
        return replay_probe.fail(f"a rebase that kept a file the base deleted: exit {run.returncode}: {run.stdout}{run.stderr[-300:]}")
    return 0


CASES = {"approval-base": case_approval_base, "staged-under": case_staged_under, "moved-while-judged": case_moved_while_judged, "since-held": case_since_held, "since-kept": case_since_kept, "multiline-process": case_multiline_process, "half-done": case_half_done, "manifest-bytes": case_manifest_bytes, "keeps-ignored": case_keeps_ignored, "release": case_release, "hung-merge": case_hung_merge, "hung-cleanup": case_hung_cleanup, "retried-merge": case_retried_merge, "refused-move": case_refused_move, "finder": case_finder, "fix-count": case_fix_count, "pushes": case_pushes, "push-refused": case_push_refused, "no-gh": case_no_gh, "no-origin": case_no_origin, "swap-retired": case_swap_retired, "rebased": case_rebased, "merged-base": case_merged_base,
         "conflict-marker": case_conflict_marker, "marker-lines": case_marker_lines, "merge-bytes": case_merge_bytes, "dirty-base": case_dirty_base, "owned-branches": case_owned_branches,
         "moved-base-breaks": case_moved_base_breaks, "closed": case_closed, "named-causes": case_named_causes, "since-bytes": case_since_bytes, "strategy": case_strategy, "approved": case_approved}


def main(args):
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    if len(args) == 2 and args[0] == "--case" and args[1] not in CASES:
        return replay_probe.fail(f"no case {args[1]!r}; the cases are {', '.join(CASES)}")
    if len(args) != 2 or args[0] != "--case":
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args) if args[0] != "--case" else usage_parser.misfit(args[2:]) if len(args) > 2 else "--case: wants a name")
    with replay_probe.scratch("local-landing-") as work:
        try:
            if CASES[args[1]](work):
                return 1
        except RuntimeError as e:
            return replay_probe.fail(str(e)[-400:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
