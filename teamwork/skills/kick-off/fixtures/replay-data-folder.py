#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that teamwork keeps a repository's data in the one folder `<git common dir>/teamwork`, in scratch repositories, and print
`PASS` as the last line when the case holds, else `FAIL: <what differed>` and exit 1.

usage: replay-data-folder.py [--case <name>]   (no argument: every one in turn)
- one-folder: a task, a change judged and merged, a live check and a close, then git's own gc, fsck and worktree beside the store, in a plain and a bare
  repository, leave no name of teamwork's once the folder is deleted, and the next task filed is #1 of an empty board
- own-store: a call on the store, a draft or a copy of it, by `--repository` or from a folder inside it, is refused by exit 2, reads and writes alike, naming the
  repository of a store in its place, and writes nothing; the board still takes writes, in a plain and a bare repository, also one with no branch, and one
  process looks at a repository once
- older: in a repository with an older teamwork's board or change records, plain and bare, every call names the version that moves them and changes nothing
- foreign-url: another repository's change url is refused, and this repository's reads its change, one an older teamwork printed too, as an older task url its task
- race: ten first calls at once on a repository teamwork never wrote keep every task under its own number
- history: a change filed, its verdict and its merge each add one commit, signed by its writer, to the store's `refs/teamwork-changes`"""
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import compatibility  # noqa: E402
import replay_probe  # noqa: E402
import store  # noqa: E402

BOARD, LANDING, SESSION, CRITERIA = (HERE.parent / "scripts" / name for name in ("use-board.py", "use-landing.py", "use-session.py", "run-criteria.py"))
REF = "refs/teamwork-blackboard"
LIVE = "# Live\n\n## Definition of done\n\n1. [check] **A live run prints its verdict**: `claude -p hi | grep -c PASS && echo PASS` prints `PASS`; on base `FAIL`; watches: a.txt; covers: `a.txt`.\n"
# git's own files a case's commands leave beside those of a new repository
GIT_OWN = {"COMMIT_EDITMSG", "FETCH_HEAD", "ORIG_HEAD", "MERGE_RR", "rr-cache", "packed-refs", "worktrees", "logs", "index", "gc.log", "gc.pid"}


class Differs(Exception):
    """What a case found that should not be."""


def expect(holds, *why):
    if not holds:
        raise Differs(" ".join(map(str, why)))


def use(sandbox, script, *argv, cwd=None, name="probe-worker", check=True):
    done = sandbox.python(script, *argv, cwd=cwd, claude=["--name", name])
    if check and done.returncode:
        raise Differs(f"{script.name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
    return done if not check else done.stdout.strip()


def common(sandbox):
    return sandbox.repository / ".git"


def setup(work):
    sandbox = replay_probe.Sandbox(work, commit=False)
    replay_probe.write_text(sandbox.repository, "a.txt", "base\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "base")
    replay_probe.write_text(sandbox.work, "body.md", "Probe the store.\n")
    return sandbox


def file(sandbox, title="Probe the store", cwd=None):
    return use(sandbox, BOARD, "file", "--title", title, "--body", sandbox.work / "body.md", cwd=cwd)


def judged(sandbox):
    """A change #1 of `probe-worker`, approved at its tip; the tip."""
    tree = pathlib.Path(use(sandbox, LANDING, "add", "probe-worker", "main"))
    replay_probe.write_text(tree, "b.txt", "work\n")
    sandbox.git("add", "-A", cwd=tree)
    sandbox.git("commit", "-q", "-m", "work", cwd=tree)
    use(sandbox, LANDING, "change", "probe-worker", "Probe change", replay_probe.write_text(sandbox.work, "change.md", "Probe change (task 1).\n"))
    head = sandbox.git("rev-parse", "probe-worker").strip()
    use(sandbox, LANDING, "verdict", "--change", "1", "--head", head, "--base", sandbox.git("rev-parse", "main").strip())
    return head


def live_run(sandbox):
    replay_probe.write_text(sandbox.bin, "claude", "#!/bin/sh\necho PASS\n").chmod(0o755)
    return use(sandbox, CRITERIA, "run", replay_probe.write_text(sandbox.work, "live.md", LIVE), check=False)


def records(sandbox, cwd=None):
    """What the board and the changes hold, each task without its url, which names the place."""
    return sandbox.evaluate("import board, landing, json; print(json.dumps([[{**task, 'url': '', 'comments': [{**one, 'url': ''} for one in task['comments']]}"
                            " for task in board.tasks('all')], landing.records()]))", cwd=cwd)


def names_left(folder):
    """Each path under the repository or git folder FOLDER that names teamwork, and each line of git's settings that does."""
    git = folder / ".git" if (folder / ".git").is_dir() else folder
    lines = [line for path in (git / "config", git / "info" / "exclude", git / "packed-refs") if path.is_file() for line in path.read_text().splitlines() if "teamwork" in line]
    return [str(path.relative_to(folder)) for path in folder.rglob("*teamwork*")] + lines


def case_one_folder(work):
    sandbox = setup(work)
    git = common(sandbox)
    before = {path.name for path in git.iterdir()}
    file(sandbox)
    use(sandbox, LANDING, "merge", "1", judged(sandbox))
    ran = live_run(sandbox)
    expect("1 of 4 started" in ran.stdout, "the live check:", ran.stdout, ran.stderr)
    expect(any((git / "teamwork" / "live").iterdir()) and (git / "teamwork" / "live-runs" / ".git").is_file(), "the live run is not in the folder")
    counted = git / "teamwork" / "live-runs" / "probe-worker"
    counted.write_text("0123\n")  # as a live check run in that worktree leaves it
    use(sandbox, SESSION, "close", "probe-worker", "--remove-worktree", name="probe-manager")
    expect(not counted.exists(), "a removed worktree keeps its count of live runs")
    kept = records(sandbox)
    sandbox.git("gc", "-q", "--prune=now")
    expect("error" not in replay_probe.sh("git", "fsck", cwd=sandbox.repository, environment=sandbox.environment).stderr, "git fsck found an error")
    sandbox.git("worktree", "add", "-q", work / "beside", "-b", "beside")
    file(sandbox, "Probe from a worktree", cwd=work / "beside")
    expect(records(sandbox)[0][1:] == kept[0] and records(sandbox)[1] == kept[1], "gc or a worktree changed the records")
    status = [line for line in sandbox.git("status", "--porcelain", "--ignored").splitlines() if not line.endswith(" .claude/")]
    expect(not status, "git status shows", status)
    shutil.rmtree(git / "teamwork")
    expect(not (left := names_left(sandbox.repository)), "left behind:", left)
    expect(not (left := {path.name for path in git.iterdir()} - before - GIT_OWN), "left in the git folder:", left)
    expect(file(sandbox).endswith(f"/.git/teamwork/store.git/{REF}/1"), "the next board is not empty")

    bare = work / "bare.git"
    sandbox.git("clone", "-q", "--bare", sandbox.repository, bare)
    before = {path.name for path in bare.iterdir()}
    for _ in range(2):
        url = file(sandbox, cwd=bare)
    expect(url.endswith(f"/bare.git/teamwork/store.git/{REF}/2") and "Probe the store" in use(sandbox, BOARD, "read", "2", cwd=bare), "the bare repository's board:", url)
    sandbox.git("gc", "-q", "--prune=now", cwd=bare)
    sandbox.git("fsck", cwd=bare)
    sandbox.git("worktree", "add", "-q", work / "from-bare", "-b", "from-bare", cwd=bare)
    expect("Probe the store" in use(sandbox, BOARD, "read", "2", cwd=work / "from-bare"), "a worktree of the bare repository reads another board")
    shutil.rmtree(bare / "teamwork")
    left = names_left(bare) + sorted({path.name for path in bare.iterdir()} - before - GIT_OWN)
    expect(not left, "left in the bare repository:", left)


def case_own_store(work):
    sandbox = setup(work)
    judged(sandbox)
    bare = sandbox.work / "bare.git"
    sandbox.git("clone", "-q", "--bare", sandbox.repository, bare)

    def state(folder):
        return {str(path.relative_to(folder)): path.read_bytes() if path.is_file() else None for path in folder.rglob("*")}

    verbs = ((BOARD, "read", "1"), (BOARD, "comment", "1", "--reported", "Probe the store"), (LANDING, "add", "probe-worker-two", "main"),
             (LANDING, "remove", "probe-worker"), (SESSION, "close", "probe-worker", "--force"))
    for repository, folder in ((sandbox.repository, common(sandbox)), (bare, bare)):
        file(sandbox, cwd=repository)
        held, draft, copied = folder / "teamwork" / "store.git", folder / "teamwork" / "store.git.7", sandbox.work / f"copy-{repository.name}"
        mirror = sandbox.work / "mirror"
        shutil.copytree(held, copied)  # the first holds a change, the second a board alone, as a new project's
        sandbox.git("init", "-q", "--bare", "--template=", draft)
        if not mirror.exists():
            sandbox.git("clone", "-q", "--mirror", held, mirror)  # of the first, which holds a change
        for place, named in ((held, f"name the repository, {repository}\n"), (draft, f"name the repository, {repository}\n"), (copied, "a copy of a teamwork store"),
                             (mirror, "a copy of a teamwork store")):
            before = state(folder), state(copied), state(mirror)
            for script, *argv in verbs:
                for flag, cwd in ((("--repository", place), repository), ((), place / "refs")):
                    done = use(sandbox, script, *argv, *flag, cwd=cwd, check=False)
                    expect(done.returncode == 2 and named in done.stderr, place, argv, flag, "answered", done.returncode, done.stdout, done.stderr)
                    expect((state(folder), state(copied), state(mirror)) == before, place, argv, flag, "wrote")
            settled = sandbox.run([sys.executable, "-c", "import store; store.home()"], cwd=place, PYTHONPATH=HERE.parents[2] / "lib")
            expect(settled.returncode and named in settled.stderr and (state(folder), state(copied), state(mirror)) == before, place, "was taken by a hook's call:", settled.stderr)
        shutil.rmtree(draft)
        file(sandbox, "Probe the store again", cwd=repository)
    empty, plain = work / "teamwork" / "store.git", work / "plain.git"  # a repository that only bears the name, with no branch, and one made with no template
    sandbox.git("init", "-q", "--bare", empty)
    sandbox.git("clone", "-q", "--bare", "--template=", sandbox.repository, plain)
    for other in (empty, plain):
        file(sandbox, cwd=other)
        expect(len(records(sandbox, other)[0]) == 1, "no board in", other)
    spawned = sandbox.evaluate("import sys, store; store.home(); calls = []; sys.addaudithook(lambda event, args: event == 'subprocess.Popen' and calls.append(1)); "
                               "[store.home() for _ in range(5)]; print(len(calls))")
    expect(spawned == 0, "each later look at the folder starts git again:", spawned)


def case_older(work):
    for bare in (False, True):
        for kind in ("board", "changes"):
            sandbox = setup(work / f"{kind}-{bare}")
            root = common(sandbox)
            if bare:
                sandbox.git("clone", "-q", "--bare", sandbox.repository, root := work / f"{kind}.git")
            place = root if bare else sandbox.repository
            if kind == "board":
                sandbox.git("--git-dir", root, "update-ref", REF, "main")
            else:
                old = root / "teamwork" / "changes" if bare else place / ".teamwork" / "changes"
                old.mkdir(parents=True)
                (old / "1.json").write_text("{}")
            before = sorted(root.rglob("*")), sandbox.git("--git-dir", root, "for-each-ref")
            for script, *argv in ((BOARD, "status"), (BOARD, "file", "--title", "Probe the store", "--body", sandbox.work / "body.md"), (LANDING, "read", "1")):
                done = use(sandbox, script, *argv, cwd=place, check=False)
                expect(done.returncode and f"with teamwork {compatibility.MOVER}" in done.stderr and "nothing changed" in done.stderr, kind, bare, argv, "answered", done.returncode, done.stdout, done.stderr)
            expect((sorted(root.rglob("*")), sandbox.git("--git-dir", root, "for-each-ref")) == before, kind, bare, "changed")


def case_foreign_url(work):
    sandbox = setup(work)
    judged(sandbox)
    for foreign in (f"git+file://{work}/other/.git/teamwork/store.git/refs/teamwork-changes/1", f"file://{work}/other/.teamwork/changes/1.json", "1.json"):
        refused = use(sandbox, LANDING, "abandon", foreign, "a probe", check=False)
        expect(refused.returncode == 2 and "nor its url in this repository" in refused.stderr and sandbox.change(1)["state"] == "OPEN", foreign, "was taken:", refused.stderr[-300:])
    for own in (f"git+file://{common(sandbox)}/teamwork/store.git/refs/teamwork-changes/1", f"file://{sandbox.repository}/.teamwork/changes/1.json", "1"):
        expect("branch: probe-worker" in use(sandbox, LANDING, "read", own), own, "reads no change")
    old_url = file(sandbox).replace("/teamwork/store.git/", "/")
    expect("Probe the store" in use(sandbox, BOARD, "read", old_url), "an older url opens no task:", old_url)
    use(sandbox, BOARD, "comment", "1", "--blocked", "which way?")
    use(sandbox, BOARD, "decide", "1", "--decision", "this way", "--answers", f"{old_url}#comment-1", name="probe-manager")
    expect("open questions: 0" in use(sandbox, BOARD, "read", "1"), "an answer by the older url left the question open")


def case_race(work):
    sandbox = setup(work)
    filers = [sandbox.start([sys.executable, BOARD, "file", "--title", f"Probe racer {n}", "--body", sandbox.work / "body.md"], sandbox.work / f"{n}.log") for n in range(10)]
    codes = [replay_probe.ended(filer) for filer in filers]
    tasks = {task["number"]: task["title"] for task in records(sandbox)[0]}
    expect(not any(codes) and sorted(tasks) == list(range(1, 11)) and len(set(tasks.values())) == 10, codes, tasks, *[(sandbox.work / f"{n}.log").read_text() for n in range(10)])
    expect([path.name for path in (common(sandbox) / "teamwork").glob("store.git*")] == ["store.git"], "a draft of the store stays")


def case_history(work):
    sandbox = setup(work)
    file(sandbox)
    use(sandbox, LANDING, "merge", "1", judged(sandbox))
    log = sandbox.store("log", "--reverse", "--format=%an %s", store.CHANGES).splitlines()
    states = [json.loads(sandbox.store("show", f"{sha}:1.json")) for sha in sandbox.store("rev-list", "--reverse", store.CHANGES).split()]
    expect(log == ["probe-worker write 1.json"] * 3, "the commits are", log)
    expect([(len(entry["verdicts"]), entry["state"]) for entry in states] == [(0, "OPEN"), (1, "OPEN"), (1, "CLOSED")], "the records are", states)


CASES = {"one-folder": case_one_folder, "own-store": case_own_store, "older": case_older, "foreign-url": case_foreign_url, "race": case_race, "history": case_history}


def main():
    name = replay_probe.one_case(__doc__, CASES)
    with replay_probe.scratch("data-folder-") as work:
        try:
            CASES[name](work)
        except (Differs, RuntimeError, subprocess.TimeoutExpired) as e:
            return replay_probe.fail(str(e)[-1500:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main())
