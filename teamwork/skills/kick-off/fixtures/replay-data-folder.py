#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that teamwork keeps a repository's data in the one folder `<git common dir>/teamwork` and moves an older layout there whole, in scratch repositories, and print
`PASS` as the last line when the case holds, else `FAIL: <what differed>` and exit 1.

usage: replay-data-folder.py [--case <name>]   (no argument: every one in turn)
- one-folder: a task, a change judged and merged, a live check and a close, then git's own gc, fsck and worktree beside the store, in a plain and a bare
  repository, leave no name of teamwork's once the folder is deleted, and the next task filed is #1 of an empty board
- carry-over: a board, its backup, change records, hand-off, log and live runs of the older layout, the move killed at each step it takes and begun again, read
  back equal; an old url opens its task, numbers go on, and an approval given before the move merges after it
- unequal: a move whose copy of the board lacks a ref names no store, and the old places stay
- cleared: a day after the move the next call removes the old places, never a file of the person's; it removes nothing when an older session wrote there since,
  appending late log text whole to the copy and naming a late record
- broken-off: that removal killed at each step it takes, or run by ten calls at once, ends at the next call with every record and no old place
- frozen: from the move on git refuses an older session's board write and the folder its record write, while both still read, and a write in flight is moved too;
  a repository with no change yet refuses its first record the same way
- bare: a bare repository's older records, kept inside the folder itself, move over and refuse an older save, also after a move killed at each step and begun again,
  and the folder still deletes at once
- in-flight: a merge by the older code that pushed its commit while another call moved the records fails to write its own, and the next `merge` of that change by this code
  records it as merged with that commit, adding no second one
- stray: a board, its ref packed too, or a record an older session starts after the old places went stops the next call by name
- own-store: a call on the store, a draft or a copy of it, by `--repository` or from a folder inside it, is refused by exit 2, reads and writes alike, naming the
  repository of a store in its place, and writes nothing; the board still takes writes, in a plain and a bare repository, an older board of a repository with no
  branch still moves over, and one process settles a repository once
- foreign-url: another repository's change url is refused, and this repository's reads its change
- race: ten first calls at once, on an older layout and on a repository teamwork never wrote, keep every task under its own number
- history: a change filed, its verdict and its merge each add one commit, signed by its writer, to the store's `refs/teamwork-changes`"""
import concurrent.futures
import fcntl
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402
import store  # noqa: E402

BOARD, LANDING, SESSION, CRITERIA = (HERE.parent / "scripts" / name for name in ("use-board.py", "use-landing.py", "use-session.py", "run-criteria.py"))
REF = "refs/teamwork-blackboard"
LIVE = "# Live\n\n## Definition of done\n\n1. [check] **A live run prints its verdict**: `claude -p hi | grep -c PASS && echo PASS` prints `PASS`; on base `FAIL`; watches: a.txt; covers: `a.txt`.\n"
# git's own files a case's commands leave beside those of a new repository
GIT_OWN = {"COMMIT_EDITMSG", "FETCH_HEAD", "ORIG_HEAD", "MERGE_RR", "rr-cache", "packed-refs", "worktrees", "logs", "index", "gc.log", "gc.pid"}
KILLED = """import os, sys
import store
left = int(sys.argv[1])
def step(event, args):
    global left
    writes = event in ("subprocess.Popen", "os.rename", "os.remove", "os.chmod", "os.rmdir", "os.mkdir", "fcntl.flock") or event == "open" and set(str(args[1])) & set("wxa")
    left -= bool(writes)
    if left < 0:
        os._exit(9)
sys.addaudithook(step)
store.home()"""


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


def old_layout(sandbox):
    """The records of SANDBOX kept as an older teamwork kept them: refs of the repository, `.teamwork`, `info/exclude` lines and loose files; what they hold."""
    kept, git, folder = records(sandbox), common(sandbox), sandbox.repository / ".teamwork"
    sandbox.git("fetch", "-q", git / "teamwork" / "store.git", f"{REF}:{REF}")
    sandbox.git("update-ref", f"{REF}-backup/4", sandbox.git("rev-list", "--max-parents=0", REF).strip())
    for path, text in {**{f"changes/{entry['number']}.json": json.dumps(entry) for entry in kept[1]}, "changes/.lock": "", "heartbeat/x.json": "{}", "own-reports/urls": "x\n",
                       "close-session/closed.log": "first close\n", "succession/probe-manager-next.md": "# Hand-off\n"}.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text)
    (folder / "board").mkdir()
    names = ("changes", "board", "own-reports", "heartbeat", "close-session", "succession")
    replay_probe.write_text(git / "info", "exclude", "*.mine\n" + "".join(f"/.teamwork/{name}/\n" for name in names))
    (git / "teamwork-live").mkdir()
    for path in (git / "teamwork-tasks-changed", git / "teamwork-live" / "0123", git / "teamwork-live-runs", *(tree / "teamwork-live-runs" for tree in git.glob("worktrees/*"))):
        path.write_text("0123\n")
    shutil.rmtree(git / "teamwork")
    return kept


def age(sandbox):
    """As if the day after the move had passed."""
    then = time.time() - 2 * store.GRACE
    os.utime(common(sandbox) / "teamwork" / store.NOTE, (then, then))


def killed_at_each_step(sandbox, kept, wrong_with, repository=None):
    """The next call in a copy of REPOSITORY, by default SANDBOX's own, killed at each step it takes, each time followed by a whole one that must read the records KEPT; WRONG_WITH
    says what is wrong with a copy, asked after the kill and, its second argument true, after the next call."""
    def attempt(step):
        copy = sandbox.work / f"killed-{step}"
        shutil.copytree(repository or sandbox.repository, copy, symlinks=True)
        done = sandbox.run([sys.executable, "-c", KILLED, step], cwd=copy, PYTHONPATH=replay_probe.PLUGIN / "lib")
        wrong = wrong_with(copy, False) if done.returncode == 9 else ""
        try:
            wrong = wrong or ("" if records(sandbox, copy) == kept else "the records differ") or wrong_with(copy, True)
        except RuntimeError as e:
            wrong = f"the next call failed: {e}"
        for folder in copy.glob(".teamwork/changes"):
            folder.chmod(0o755)
        shutil.rmtree(copy)
        expect(not wrong, f"killed at step {step}:", wrong)
        return done.returncode, done.stderr
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        ends = list(pool.map(attempt, range(70)))
    expect(ends[8][0] == 9 and ends[-1][0] == 0 and {code for code, _ in ends} == {0, 9}, "the kills ended", ends[-1])


def move_ref(sandbox, sha):
    """The old board's ref moved to SHA past the lock file, as an older session does once somebody removed it."""
    lock, aside = common(sandbox) / f"{REF}.lock", common(sandbox) / "aside"
    lock.rename(aside)
    sandbox.git("update-ref", REF, sha)
    aside.rename(lock)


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
    use(sandbox, SESSION, "close", "probe-worker", "--remove-worktree", name="probe-manager")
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


def case_carry_over(work):
    sandbox = setup(work)
    old_url = file(sandbox).replace("/teamwork/store.git/", "/")
    use(sandbox, BOARD, "comment", "1", "--blocked", "which way?")
    use(sandbox, BOARD, "hold", "1", "--holders", "probe-worker", name="probe-manager")
    head = judged(sandbox)
    git, kept = common(sandbox), old_layout(sandbox)
    refs = {name: sandbox.git("rev-parse", name) for name in (REF, f"{REF}-backup/4")}
    killed_at_each_step(sandbox, kept, lambda copy, _: "" if all(sandbox.git("rev-parse", name, cwd=copy) == sha for name, sha in refs.items())
                        and len(list(copy.glob(".teamwork/changes/*.json"))) == 1 else "an old place is lost")
    expect(records(sandbox) == kept, "the records differ after the move")
    expect(all(sandbox.store("rev-parse", name) == sha for name, sha in refs.items()), "a ref names another commit after the move")
    folder = git / "teamwork"
    plain = {str(path.relative_to(folder)): path.read_text() for name in ("close-session", "succession", "live", "live-runs") for path in (folder / name).rglob("*")}
    expect(plain == {"close-session/closed.log": "first close\n", "succession/probe-manager-next.md": "# Hand-off\n", "live/0123": "0123\n", "live-runs/.git": "0123\n",
                     "live-runs/probe-worker": "0123\n"}, "the plain files after the move:", plain)
    expect("Probe the store" in use(sandbox, BOARD, "read", old_url), "the old url opens no task")
    use(sandbox, BOARD, "decide", "1", "--decision", "this way", "--answers", f"{old_url}#comment-1", name="probe-manager")
    expect("open questions: 0" in use(sandbox, BOARD, "read", "1"), "an answer by the old url left the question open")
    expect("branch: probe-worker" in use(sandbox, LANDING, "read", f"file://{sandbox.repository}/.teamwork/changes/1.json"), "an old change url reads no change")
    use(sandbox, LANDING, "merge", "1", head)
    expect(sandbox.change(1)["state"] == "CLOSED" and (sandbox.repository / "b.txt").exists(), "the approval given before the move did not merge")
    sandbox.git("branch", "probe-worker-two", "main")
    use(sandbox, LANDING, "remove", "probe-worker", name="probe-manager")
    expect(not (folder / "live-runs" / "probe-worker").exists() and (folder / "live-runs" / ".git").exists(), "a removed worktree keeps its count of live runs")
    second = use(sandbox, LANDING, "change", "probe-worker-two", "Probe more", sandbox.work / "change.md")
    expect(file(sandbox).endswith("/2") and second.endswith("/2"), "a number repeats:", second)


def case_unequal(work):
    sandbox = setup(work)
    file(sandbox)
    kept = old_layout(sandbox)
    shim = replay_probe.write_text(sandbox.bin, "git", f'#!/bin/sh\ncase "$*" in *" fetch "*) exit 0;; esac\nexec "{shutil.which("git")}" "$@"\n')
    shim.chmod(0o755)
    refused = use(sandbox, BOARD, "read", "1", check=False)
    expect(refused.returncode == 1 and "nothing moved" in refused.stderr and not (common(sandbox) / "teamwork" / "store.git").exists(), "a copy with no board:", refused.stderr)
    shim.unlink()
    expect(records(sandbox) == kept, "the records differ after the next move")


def case_cleared(work):
    sandbox = setup(work)
    file(sandbox)
    judged(sandbox)
    kept, git, folder = old_layout(sandbox), common(sandbox), sandbox.repository / ".teamwork"
    own = replay_probe.write_text(folder, "own.txt", "the person's\n")
    expect(records(sandbox) == kept, "the records differ after the move")
    log, copy = folder / "close-session" / "closed.log", git / "teamwork" / "close-session" / "closed.log"
    copy.write_text(copy.read_text() + "later close\n")
    expect(records(sandbox) == kept and log.exists(), "an old place went within the day")
    age(sandbox)
    log.write_text(log.read_text() + "late close\n")
    records(sandbox)
    expect(copy.read_text() == "first close\nlater close\nlate close\n", "the log after a late write:", copy.read_text())
    records(sandbox)
    expect(log.exists() and (folder / "changes" / "1.json").exists() and sandbox.git("rev-parse", REF), "an old place went beside a late write")
    age(sandbox)
    late = folder / "changes" / "1.json"
    moved = late.read_text()
    late.write_text(moved.replace('"OPEN"', '"SHUT"'))  # an older session's save of the same length, its folder opened again
    refused = use(sandbox, BOARD, "read", "1", check=False)
    expect(refused.returncode == 1 and str(late) in refused.stderr and log.exists(), "a late record:", refused.returncode, refused.stderr)
    late.write_text(moved)
    first = sandbox.git("rev-parse", REF).strip()
    move_ref(sandbox, sandbox.git("commit-tree", f"{first}^{{tree}}", "-p", first, "-m", "late").strip())
    refused = use(sandbox, BOARD, "read", "1", check=False)
    expect(refused.returncode == 1 and REF in refused.stderr and log.exists(), "a late board write:", refused.returncode, refused.stderr)
    move_ref(sandbox, first)
    expect(records(sandbox) == kept, "the records differ once the old places went")
    left = [name for name in names_left(sandbox.repository) if not name.startswith(".git/teamwork") and name != ".teamwork"]
    expect(not left and list(folder.iterdir()) == [own] and (git / "info" / "exclude").read_text() == "*.mine\n", "left behind:", left, list(folder.iterdir()))
    expect([path.name for path in git.glob("*teamwork*")] == ["teamwork"] and "teamwork" not in sandbox.git("for-each-ref"), "left in the git folder:", list(git.glob("*teamwork*")))
    expect(records(sandbox) == kept and copy.read_text().count("late close") == 1, "a call after the old places went differs")


def case_broken_off(work):
    sandbox = setup(work)
    file(sandbox)
    judged(sandbox)
    kept = old_layout(sandbox)
    records(sandbox)
    age(sandbox)

    def left(folder, whole):
        found = [name for name in names_left(folder) if not name.startswith(".git/teamwork/")]
        return f"left behind: {found}" if whole and found != [".git/teamwork"] else ""
    killed_at_each_step(sandbox, kept, left)
    calls = [sandbox.start([sys.executable, BOARD, "read", "1"], sandbox.work / f"{n}.log") for n in range(10)]
    codes = [call.wait(100) for call in calls]
    expect(not any(codes), "calls at once:", codes, *[(sandbox.work / f"{n}.log").read_text()[-300:] for n in range(10)])
    expect(records(sandbox) == kept and not left(sandbox.repository, True), "after calls at once:", left(sandbox.repository, True))


def case_frozen(work):
    sandbox = setup(work)
    file(sandbox)
    judged(sandbox)
    kept, git, changes = old_layout(sandbox), common(sandbox), sandbox.repository / ".teamwork" / "changes"
    old = sandbox.git("rev-parse", REF).strip()
    newer = sandbox.git("commit-tree", f"{old}^{{tree}}", "-p", old, "-m", "in flight").strip()
    lock = replay_probe.write_text(git / "refs", "teamwork-blackboard.lock", newer + "\n")  # an older write between git's lock and its rename
    with open(changes / ".lock", "a") as saving:
        fcntl.flock(saving, fcntl.LOCK_EX)  # an older save in flight
        first = sandbox.start([sys.executable, BOARD, "read", "1"], work / "first.log")
        time.sleep(1)
        lock.rename(git / REF)
        time.sleep(1)
        expect(first.poll() is None and not (git / "teamwork" / "store.git").exists(), "the move did not wait for the older save:", (work / "first.log").read_text())
        replay_probe.write_text(changes, "2.json", json.dumps({**kept[1][0], "number": 2, "headRefName": "other-worker"}))
    expect(first.wait(60) == 0, "the first call:", (work / "first.log").read_text())
    expect(sandbox.store("rev-parse", REF).strip() == newer and sandbox.change(2)["headRefName"] == "other-worker", "a write in flight was not moved")
    write = replay_probe.sh("git", "update-ref", REF, old, cwd=sandbox.repository, environment=sandbox.environment, check=False)
    expect(write.returncode and sandbox.git("rev-parse", REF).strip() == newer, "git took an older session's board write")
    try:
        (changes / ".3.1.draft").write_text("{}")
        raise Differs("the folder took an older session's record")
    except PermissionError:
        pass
    expect(sandbox.git("show", f"{REF}:1/body.md") == "Probe the store.\n" and (changes / "1.json").read_text(), "an older session cannot read")


    sandbox = setup(work / "no-change")
    file(sandbox)
    old_layout(sandbox)
    shutil.rmtree(sandbox.repository / ".teamwork")
    replay_probe.write_text(common(sandbox) / "info", "exclude", "")
    expect(len(records(sandbox)[0]) == 1, "the board with no change did not move")
    refused = older_save(sandbox, sandbox.repository / ".teamwork" / "changes")
    expect("PermissionError" in refused and not sandbox.git("status", "--porcelain"), "a first record after the move:", refused, sandbox.git("status", "--porcelain"))
    age(sandbox)
    records(sandbox)
    expect(not (sandbox.repository / ".teamwork").exists(), "the closed folder stays")


def older_save(sandbox, changes):
    """What an older teamwork's save of a record in CHANGES prints on stderr."""
    return sandbox.run([sys.executable, "-c", "import pathlib, sys; at = pathlib.Path(sys.argv[1]); at.mkdir(parents=True, exist_ok=True); open(at / '.lock', 'a');"
                        " (at / '.7.1.draft').write_text('{}'); (at / '.7.1.draft').replace(at / '7.json')", changes]).stderr


def case_bare(work):
    sandbox = setup(work)
    judged(sandbox)
    entry, bare = sandbox.change(1), work / "bare.git"
    sandbox.git("clone", "-q", "--bare", sandbox.repository, bare)
    file(sandbox, cwd=bare)
    kept = [records(sandbox, bare)[0], [entry]]
    sandbox.git("fetch", "-q", bare / "teamwork" / "store.git", f"{REF}:{REF}", cwd=bare)
    shutil.rmtree(bare / "teamwork")
    changes = bare / "teamwork" / "changes"
    changes.mkdir(parents=True)
    (changes / "1.json").write_text(json.dumps(entry))
    killed_at_each_step(sandbox, kept, lambda copy, whole: "an older save went through" if whole and not older_save(sandbox, copy / "teamwork" / "changes") else "", bare)
    expect(records(sandbox, bare) == kept, "the bare repository's records differ after the move")
    refused = older_save(sandbox, changes)
    expect("FileExistsError" in refused or "NotADirectoryError" in refused, "an older save after the move:", refused)
    changes.unlink()  # as a move killed after it named the store leaves the folder, then an older session's save
    changes.mkdir()
    (changes / "1.json").write_text(json.dumps(entry))
    expect(not older_save(sandbox, changes), "the older save failed")
    named = use(sandbox, BOARD, "read", "1", cwd=bare, check=False)
    expect(named.returncode == 1 and str(changes / "7.json") in named.stderr and (changes / "7.json").is_file(), "a save after a killed move:", named.returncode, named.stderr)
    (changes / "7.json").unlink()
    expect(records(sandbox, bare) == kept and changes.is_file(), "the folder is open after the next call")
    then = time.time() - 2 * store.GRACE
    os.utime(bare / "teamwork" / store.NOTE, (then, then))
    expect(records(sandbox, bare) == kept and not changes.exists() and REF not in sandbox.git("for-each-ref", cwd=bare), "a day later", list((bare / "teamwork").iterdir()))
    changes.mkdir()
    (changes / "1.json").write_text(json.dumps(entry))
    shutil.rmtree(bare / "teamwork" / "store.git")
    records(sandbox, bare)
    shutil.rmtree(bare / "teamwork")  # raises where a file in it cannot be removed


def case_in_flight(work):
    sandbox = setup(work)
    file(sandbox)
    head = judged(sandbox)
    kept, changes = old_layout(sandbox), sandbox.repository / ".teamwork" / "changes"
    # what an older merge does last: its commit is on the base, then its save writes aside in the folder and renames
    tree = sandbox.git("merge-tree", "--write-tree", "main", head).split()[0]
    commit = sandbox.git("commit-tree", tree, "-p", "main", "-m", f"Probe change (change 1)\n\nProbe change (task 1).\n\nTeamwork-Merge: 1 {head} {head}").strip()
    expect(records(sandbox) == kept, "the records differ after the move")
    sandbox.git("merge", "-q", "--ff-only", commit)
    save = sandbox.run([sys.executable, "-c", "import os, sys; open(sys.argv[1] + '/.1.9.draft', 'w').write('{}'); os.replace(sys.argv[1] + '/.1.9.draft', sys.argv[1] + '/1.json')", changes])
    expect("PermissionError" in save.stderr and sandbox.change(1)["state"] == "OPEN", "the older merge's save:", save.stderr)
    again = use(sandbox, LANDING, "merge", "1", head, check=False)
    entry = sandbox.change(1)
    expect("already holds it" in again.stderr and entry["state"] == "CLOSED" and entry["mergeOid"] == commit and entry["mergedAt"] and entry["verdicts"] == kept[1][0]["verdicts"], "the merge's record:", again.stderr, entry)
    expect(sandbox.git("rev-parse", "main").strip() == commit, "the base moved again")


def case_stray(work):
    sandbox = setup(work)
    file(sandbox)
    judged(sandbox)
    old_layout(sandbox)
    records(sandbox)
    age(sandbox)
    records(sandbox)
    expect(not (sandbox.repository / ".teamwork").exists(), "the old folder stays")
    sandbox.git("update-ref", REF, "main")
    board = use(sandbox, BOARD, "read", "1", check=False)
    sandbox.git("pack-refs", "--all")
    packed = use(sandbox, BOARD, "read", "1", check=False)
    sandbox.git("update-ref", "-d", REF)
    (sandbox.repository / ".teamwork" / "changes").mkdir(parents=True)
    record = use(sandbox, LANDING, "find", "1", check=False)
    expect(all(run.returncode == 1 and "an older teamwork wrote" in run.stderr for run in (board, packed, record)), "a second board:", board.stderr, packed.stderr, record.stderr)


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
            expect(settled.returncode and named in settled.stderr and (state(folder), state(copied), state(mirror)) == before, place, "was settled by a hook's call:", settled.stderr)
        shutil.rmtree(draft)
        file(sandbox, "Probe the store again", cwd=repository)
    empty, plain = work / "teamwork" / "store.git", work / "plain.git"  # a repository that only bears the name, with no branch, and one made with no template
    sandbox.git("init", "-q", "--bare", empty)
    sandbox.git("clone", "-q", "--bare", "--template=", sandbox.repository, plain)
    for older in (empty, plain):
        use(sandbox, BOARD, "status", cwd=older)
        sandbox.git("--git-dir", older, "fetch", "-q", bare / "teamwork" / "store.git", f"{REF}:{REF}")
        expect(len(records(sandbox, older)[0]) == 2, "an older board did not move over in", older)
    spawned = sandbox.evaluate("import sys, store; store.home(); calls = []; sys.addaudithook(lambda event, args: event == 'subprocess.Popen' and calls.append(1)); "
                               "[store.home() for _ in range(5)]; print(len(calls))")
    expect(spawned == 0, "each later look at the folder starts git again:", spawned)


def case_foreign_url(work):
    sandbox = setup(work)
    judged(sandbox)
    for foreign in (f"git+file://{work}/other/.git/teamwork/store.git/refs/teamwork-changes/1", f"file://{work}/other/.teamwork/changes/1.json", "1.json"):
        refused = use(sandbox, LANDING, "abandon", foreign, "a probe", check=False)
        expect(refused.returncode == 2 and "nor its url in this repository" in refused.stderr and sandbox.change(1)["state"] == "OPEN", foreign, "was taken:", refused.stderr[-300:])
    for own in (f"git+file://{common(sandbox)}/teamwork/store.git/refs/teamwork-changes/1", f"file://{sandbox.repository}/.teamwork/changes/1.json", "1"):
        expect("branch: probe-worker" in use(sandbox, LANDING, "read", own), own, "reads no change")


def case_race(work):
    for name, seeded in (("old", True), ("new", False)):
        sandbox = setup(work / name)
        if seeded:
            file(sandbox)
            judged(sandbox)
            old_layout(sandbox)
        filers = [sandbox.start([sys.executable, BOARD, "file", "--title", f"Probe racer {n}", "--body", sandbox.work / "body.md"], sandbox.work / f"{n}.log") for n in range(10)]
        codes = [filer.wait(100) for filer in filers]
        tasks = {task["number"]: task["title"] for task in records(sandbox)[0]}
        expect(not any(codes) and sorted(tasks) == list(range(1, 11 + seeded)) and len(set(tasks.values())) == 10 + seeded, name, codes, tasks,
               *[(sandbox.work / f"{n}.log").read_text() for n in range(10)])
        expect([path.name for path in (common(sandbox) / "teamwork").glob("store.git*")] == ["store.git"], "a draft of the store stays")


def case_history(work):
    sandbox = setup(work)
    file(sandbox)
    use(sandbox, LANDING, "merge", "1", judged(sandbox))
    log = sandbox.store("log", "--reverse", "--format=%an %s", store.CHANGES).splitlines()
    states = [json.loads(sandbox.store("show", f"{sha}:1.json")) for sha in sandbox.store("rev-list", "--reverse", store.CHANGES).split()]
    expect(log == ["probe-worker write 1.json"] * 3, "the commits are", log)
    expect([(len(entry["verdicts"]), entry["state"]) for entry in states] == [(0, "OPEN"), (1, "OPEN"), (1, "CLOSED")], "the records are", states)


CASES = {"one-folder": case_one_folder, "carry-over": case_carry_over, "unequal": case_unequal, "cleared": case_cleared, "broken-off": case_broken_off, "frozen": case_frozen, "bare": case_bare, "in-flight": case_in_flight, "stray": case_stray, "own-store": case_own_store, "foreign-url": case_foreign_url, "race": case_race, "history": case_history}


def main(args):
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    if len(args) == 2 and args[0] == "--case" and args[1] not in CASES:
        return replay_probe.fail(f"no case {args[1]!r}; the cases are {', '.join(CASES)}")
    if len(args) != 2 or args[0] != "--case":
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args) if args[0] != "--case" else replay_probe.misfit(args[2:]) if len(args) > 2 else "--case: wants a name")
    with replay_probe.scratch("data-folder-") as work:
        try:
            CASES[args[1]](work)
        except (Differs, RuntimeError, subprocess.TimeoutExpired) as e:
            return replay_probe.fail(str(e)[-1500:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
