#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that versions of teamwork share one store without losing a record, in scratch repositories, a later version being a copy of this plugin with two more
formats, and print `PASS` as the last line when the case holds, else `FAIL: <what differed>` and exit 1.

usage: replay-store-format.py [--case <name>]   (no argument: every one in turn)
- newer: where a later version moved the board, the changes or both, each read and write is refused, names the version needed and changes nothing, as do the hooks
  at a session's start and stop, the pane and the heartbeat, of a manager and a worker; a message naming a record of such a board passes; a forced close goes on;
  the mark of the format holds a byte that stops a version which knows no format; a merge is recorded though the board moves while it pushes, and a
  removal names what it holds though the changes move meanwhile
- move: a later version's read shows the moved records and writes nothing, its first write adds one commit for both formats and one for itself, its next one no
  move, and it reads and lists the changes it moved; the command it prints brings the state before back, on which this version works, and keeps what it takes
  back, also run twice, after a second move, and where a write between its steps stops it; a new store starts in the newest format, with a way back in the
  commit of the move, and this version writes no mark; all in a store of either hash, at a path with a space, with a record of CRLF lines where git is set to rewrite them
- killed: a move killed before or after any of its git calls leaves the old store or the whole new one, and the next write ends with every record
- together: writers of both versions at once on a store not moved yet keep each task whose write was not refused, with one move
- fields: a comment, an edit and a close keep a field of the task record this version does not know
- older: the older urls, an older change record and the version that moves the oldest records are read as the module says, also once it says otherwise;
  the heartbeat and a worker's hooks name the version that moves the oldest records"""
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
sys.path.insert(0, str(PLUGIN / "lib"))
import replay_probe  # noqa: E402

BOARD, LANDING, SESSION = (pathlib.PurePath("skills", "kick-off", "scripts", name) for name in ("use-board.py", "use-landing.py", "use-session.py"))
REFS = TASKS, CHANGES = "refs/teamwork-blackboard", "refs/teamwork-changes"
# what a later version would add: its first format adds a field to both kinds of record and turns a file into a folder, its second changes that field
LATER = '''

def renamed(ref, files):
    kept = {path: text for path, text in files.items() if path != "floor"}
    if "floor" in files:
        kept["floor/number"] = files["floor"]
    return {path: json.dumps({**json.loads(text), "form": "two"}) if path.endswith("task.json") or ref.endswith("changes") else text for path, text in kept.items()}


def widened(ref, files):
    return {path: text.replace('"form": "two"', '"form": "three"') for path, text in files.items()}


import json  # noqa: E402
FORMATS += [Format(2, "7.1.0", renamed), Format(3, "7.2.0", widened)]
'''
# a body whose criterion covers a file, which has `file` look for the open changes of that file once it filed the task
COVERS = "Probe the store.\n\n## Definition of done\n\n1. [check] **A probe prints its own verdict**: `./a.py` prints `PASS`; on base `FAIL`; covers: `a.py`.\n"
# a module that knows one more older form of each kind, so a caller that does not ask it shows
ELDER = '''

MOVER, known = "9.9.9", repository


def repository(folder):
    return known(folder).removesuffix("/elder")


def older_change(common, text):
    return "1" if text == "elder-1" else None


def change_record(entry):
    return {"verdicts": [], **entry, "title": "Elder title"}
'''
# a `git` that kills the script which called it before or after the call numbered in `kill-at`, counting only the calls that write
KILLER = '''#!/bin/sh
case " $* " in *" hash-object "*|*" read-tree "*|*" update-index "*|*" write-tree "*|*" commit-tree "*|*" update-ref "*) ;; *) exec {git} "$@" ;; esac
echo "$2" >> {work}/calls
now=$(wc -l < {work}/calls | tr -d ' ')
[ "before $now" = "$(cat {work}/kill-at)" ] && kill -9 $PPID && exit 1
{git} "$@"
code=$?
[ "after $now" = "$(cat {work}/kill-at)" ] && kill -9 $PPID
exit $code
'''


class Differs(Exception):
    """What a case found that should not be."""


def expect(holds, *why):
    if not holds:
        raise Differs(" ".join(map(str, why)))


class Team:
    """A repository whose store this version wrote, holding two tasks and a change, and the plugin of a later version in `later`."""

    def __init__(self, work, records=True, settings=""):
        agents = [replay_probe.agent("probe-manager", 1, "working"), replay_probe.agent("probe-worker", 2)]
        self.box, self.later = replay_probe.Sandbox(work, agents), work / "later"
        with open(work / "gitconfig", "a") as config:
            config.write(settings)
        shutil.copytree(PLUGIN, self.later, ignore=shutil.ignore_patterns("__pycache__"))
        with open(self.later / "lib" / "compatibility.py", "a") as module:
            module.write(LATER)
        self.body = replay_probe.write_text(work, "body.md", "Probe the store.\n")
        if records:
            self.file("one")
            self.file("two")
            self.box.put_change(1, {"number": 1, "title": "Probe change (task 1)", "body": "A probe.", "state": "OPEN", "headRefName": "probe-worker", "base": "main", "verdicts": []})
            self.box.evaluate("import store; ref = store.Ref(store.BOARD); ref.write(lambda: ref.stage('floor', '1')); print('null')")

    def use(self, plugin, script, *argv, check=True, **options):
        done = self.box.python(plugin / script, *argv, claude=["--name", "probe-worker"], **options)
        if check and done.returncode:
            raise Differs(f"{script.name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
        return done

    def file(self, title, plugin=PLUGIN, **options):
        return self.use(plugin, BOARD, "file", "--title", f"Probe {title}", "--body", self.body, **options)

    def tips(self):
        return self.box.store("for-each-ref", "--format=%(refname) %(objectname)")

    def commits(self, ref=TASKS):
        return self.box.store("log", "--reverse", "--format=%s", ref).splitlines()

    def blob(self, name):
        return subprocess.run(["git", f"--git-dir={self.box.repository}/.git/teamwork/store.git", "cat-file", "blob", name], capture_output=True, env=self.box.environment).stdout

    def records(self, ref=TASKS):
        """{path: text} of REF, the mark's odd byte replaced and each time left out."""
        found = {}
        for path in self.box.store("ls-tree", "-r", "--name-only", ref).split():
            text = self.blob(f"{ref}:{path}").decode(errors="replace")
            found[path] = {key: value for key, value in json.loads(text).items() if key not in ("createdAt", "updatedAt", "created")} if path.endswith(".json") else text
        return found


def stage(team, plugin, ref, path, text):
    """One write of TEXT to PATH of REF by the version in the folder PLUGIN."""
    team.box.evaluate("import sys; sys.path.insert(0, sys.argv[1]); import store; ref = store.Ref(sys.argv[2]); ref.write(lambda: ref.stage(sys.argv[3], sys.argv[4])); print('null')",
                      plugin / "lib", ref, path, text)


def refused(moved, call, done):
    expect("teamwork 7.2.0 and later" in done.stdout + done.stderr, moved, call, "answered", done.returncode, done.stdout, done.stderr)


def case_newer(work):
    for name, moved in (("both", REFS), ("board", (TASKS,)), ("changes", (CHANGES,))):
        team = Team(work / name)
        team.use(PLUGIN, BOARD, "hold", "1", "--holders", "probe-worker")
        link = team.file("three").stdout.split()[0]
        for ref in moved:
            stage(team, team.later, ref, *(("note", "a note") if ref == TASKS else ("2.json", "{}")))
        before = team.tips()
        covers = replay_probe.write_text(team.box.work, "covers.md", COVERS)
        calls = [(BOARD, "status"), (BOARD, "read", "1"), (LANDING, "read", "1"), (LANDING, "find", "1"), (BOARD, "file", "--title", "Probe late", "--body", covers), (BOARD, "comment", "1", "--reported", "late"), (BOARD, "resolve", "1", "--summary", "late"),
                 (LANDING, "abandon", "1", "late"), (LANDING, "verdict", "--change", "1", "--head", "0" * 40, "--base", "0" * 40), (SESSION, "close", "probe-worker")]
        for script, *argv in calls:
            done = team.use(PLUGIN, script, *argv, check=False)
            refused(moved, argv, done)
            expect(done.returncode and team.tips() == before, moved, argv, "exited", done.returncode, "or wrote")
        event = lambda kind, **more: json.dumps({"hook_event_name": kind, "session_id": "probe", "cwd": str(team.box.repository), **more})
        hook, heartbeat = PLUGIN / "hooks" / "route-event.py", PLUGIN / "monitors" / "print-team-gaps.py"
        heard = [("w1:p1", hook, [], event("SessionStart", source="resume")), ("w1:p1", heartbeat, ["--polls", "1"], None), ("w1:p2", heartbeat, ["--polls", "1"], None),
                 ("w1:p2", hook, [], event("SessionStart", source="resume")), ("w1:p2", hook, [], event("Stop", stop_hook_active=False, last_assistant_message="Done.")),
                 ("w1:p1", hook, ["rows", "probe", "--json"], None)]
        for pane, script, argv, said in heard:
            refused(moved, (pane, script.name, argv, said), team.box.python(script, *argv, pane=pane, input=said))
        expect(team.tips() == before, moved, "a hook or heartbeat wrote")
        if TASKS in moved:
            message = {"hook_event_name": "PreToolUse", "tool_name": "SendMessage", "cwd": str(work), "tool_input": {"to": "probe-worker", "message": f"Read {link}#comment-99."}}
            passed = team.box.run([hook], input=json.dumps(message), claude=["--name", "probe-manager"])
            expect('"deny"' not in passed.stdout, "a record of a board in a later format is called missing:", passed.stdout)
        for ref in moved:
            mark = team.blob(f"{ref}:.format")
            expect(mark.startswith(b"3 7.2.0 ") and b"\xff" in mark, ref, "is marked", mark)
        forced = team.use(PLUGIN, SESSION, "close", "probe-worker", "--force", check=False, TEAMWORK_CLOSE_SESSION_TIMEOUT="3")
        expect("7.2.0" not in forced.stderr and any("close" in " ".join(map(str, call)) for call in team.box.herdr_calls()), moved, "a forced close gave way:", forced.stdout, forced.stderr)
    moved_midway(work / "midway")
    moved_in_removal(work / "removal")


def moved_midway(work):
    """A later version moves the board while this one's merge pushes, by a hook of `origin`: the merge must still be recorded."""
    team, origin = Team(work), work / "origin.git"
    team.box.git("init", "-q", "--bare", origin)
    team.box.git("remote", "add", "origin", origin)
    team.box.git("push", "-q", "origin", "main")
    move = "import sys; sys.path.insert(0, sys.argv[1]); import store; ref = store.Ref(store.BOARD); ref.write(lambda: ref.stage('note', 'a note'))"
    replay_probe.write_text(origin / "hooks", "pre-receive", "#!/bin/sh\nunset $(git rev-parse --local-env-vars) GIT_QUARANTINE_PATH\n"
                            f"cd {team.box.repository} && {sys.executable} -c \"{move}\" {team.later / 'lib'} >&2\n").chmod(0o755)
    base = team.box.git("rev-parse", "main").strip()
    team.box.git("checkout", "-q", "-b", "probe-worker")
    replay_probe.write_text(team.box.repository, "a.py", "a = 1\n")
    team.box.git("add", "a.py")
    team.box.git("commit", "-q", "-m", "a probe (task 1)")
    head = team.box.git("rev-parse", "HEAD").strip()
    team.box.git("checkout", "-q", "main")
    team.use(PLUGIN, LANDING, "verdict", "--change", "1", "--head", head, "--base", base)
    merged = team.use(PLUGIN, LANDING, "merge", "1", head, check=False)
    expect(".format" in team.records() and team.box.git("rev-parse", "main").strip() != base, "the board did not move while the merge pushed:", merged.stdout, merged.stderr)
    expect(team.box.change(1).get("mergeOid"), "a pushed merge is not recorded:", merged.stdout, merged.stderr)


def moved_in_removal(work):
    """A later version moves the changes while this one removes a landed branch, by a hook of the repository at that deletion: the removal must still name what it holds."""
    team = Team(work)
    team.box.git("branch", "gone-worker")
    team.box.put_change(1, {**team.box.change(1), "updatedAt": "2026-01-01T00:00:00Z"})
    move = "import sys; sys.path.insert(0, sys.argv[1]); import store; ref = store.Ref(store.CHANGES); ref.write(lambda: ref.stage('2.json', '{}'))"
    replay_probe.write_text(team.box.repository / ".git" / "hooks", "reference-transaction", "#!/bin/sh\n[ \"$1\" = committed ] && grep -q ' 0* refs/heads/gone-worker$' || exit 0\n"
                            f"unset $(git rev-parse --local-env-vars)\ncd {team.box.repository} && {sys.executable} -c \"{move}\" {team.later / 'lib'} >&2\n").chmod(0o755)
    gone = team.use(PLUGIN, LANDING, "remove", "gone-worker", check=False)
    expect(".format" in team.records(CHANGES), "the changes did not move while the branch went:", gone.stdout, gone.stderr)
    expect("not put away whole" in gone.stdout and "7.2.0" in gone.stdout and "restore" in gone.stdout, "a removal cut off names not what it holds:", gone.stdout, gone.stderr)


def case_move(work):
    for kind in ("sha1", "sha256"):
        move_and_back(work / f"a {kind} team", f"[init]\n\tdefaultObjectFormat = {kind}\n[core]\n\tautocrlf = input\n")


def move_and_back(work, settings):
    team = Team(work, settings=settings)
    stage(team, PLUGIN, TASKS, "crlf", "one\r\ntwo\r\n")
    tip = lambda name=TASKS: team.box.store("rev-parse", name).strip()
    expect(len(tip()) == (64 if "sha256" in settings else 40), "the store has another hash:", tip())
    first, base, changes, old, count = team.tips(), tip(), tip(CHANGES), team.records(), len(team.commits())
    expect(".format" not in old and team.blob(f"{TASKS}:crlf") == b"one\r\ntwo\r\n", "this version marked a store it did not move, or changed a line end")
    shown = team.box.evaluate("import sys; sys.path.insert(0, sys.argv[1]); import board, json; board.STORE.view(); print(json.dumps([board.meta(1)['form'], sorted(board.STORE.files)]))", team.later / "lib")
    expect(shown[0] == "three" and ".format" not in shown[1], "a read shows", shown)
    expect(team.tips() == first, "a read wrote")
    said = team.file("three", team.later).stderr
    expect(team.commits()[count:][0] == "move to the newest format" and len(team.commits()) == count + 2, "the first write made", team.commits()[count:])
    now = team.records()
    expect("floor" not in now and now["floor/number"] == old["floor"], "a file turned folder left", sorted(now))
    expect(all(now[path] == ({**kept, "form": "three"} if path.endswith("task.json") else kept) for path, kept in old.items() if path != "floor"), "moved to", now)
    again = team.file("four", team.later).stderr
    expect(len(team.commits()) == count + 3 and "in format" not in again, "the next write moved again:", team.commits()[count:], again)

    stage(team, team.later, CHANGES, "2.json", json.dumps({**team.box.change(1), "number": 2}))
    expect(team.box.change(1)["form"] == "three" and "Probe change" in team.use(team.later, LANDING, "read", "1").stdout, "the later version reads no change it moved")
    expect(len(team.use(team.later, LANDING, "find", "1").stdout.split()) == 2, "the later version lists not both changes it moved")
    team.box.store("update-ref", CHANGES, changes)  # the way back below is the board's alone

    def go_back(command, to, code=0):
        """Runs COMMAND, which must exit by CODE, leave the board at TO and keep what it took back; what the board held before."""
        held, was = team.records(), tip()
        done = team.box.run(["sh", "-c", command], cwd=work)
        expect(bool(done.returncode) == bool(code) and tip() == to, "the way back exited", done.returncode, done.stderr, team.tips())
        expect(team.records(f"{TASKS}-backup/{was}") == held, "the writes since the move are not kept")

    expect("`" in said, "the move says no way back:", said)
    command, newest = said.split("`")[1], tip()
    read, keep, swap = command.split(" && ")
    between = f"git --git-dir='{team.box.repository}/.git/teamwork/store.git' update-ref {TASKS} {newest}~1"  # another session's write
    go_back(" && ".join((read, keep, between, swap)), tip(f"{newest}~1"), code=1)
    team.box.store("update-ref", TASKS, newest)
    go_back(command, base)
    go_back(command, base)
    expect(team.records() == old, "the way back leaves", team.records())
    team.file("five")
    mine = tip()
    go_back(team.file("six", team.later).stderr.split("`")[1], mine)
    fresh = Team(work / "fresh", records=False, settings=settings)
    made = fresh.file("one", fresh.later).stderr
    expect("in format" in made and "update-ref -d" in made, "a write that makes a ref says no way back:", made)
    expect(".format" in fresh.records() and fresh.file("two", check=False).returncode, "a new store is not kept from this version:", fresh.records())
    held = fresh.records()
    kept = fresh.box.store("log", "--format=%b", "--grep=^move to the newest format", TASKS)  # where a killed writer leaves it too
    fresh.box.run(["sh", "-c", kept.split("`")[1]], cwd=work)
    fresh.file("two")
    expect("Probe two" in fresh.use(PLUGIN, BOARD, "read", "1").stdout and held in [fresh.records(line.split()[0]) for line in fresh.tips().splitlines() if "-backup/" in line],
           "the way back from a ref a later version made leaves", fresh.tips())


def case_killed(work):
    team = Team(work)
    store, kept, real = team.box.repository / ".git" / "teamwork" / "store.git", work / "kept.git", shutil.which("git")
    shutil.copytree(store, kept)
    old, first = team.records(), team.tips()
    replay_probe.write_text(work, "kill-at", "none")
    replay_probe.write_text(team.box.bin, "git", KILLER.format(git=real, work=work)).chmod(0o755)
    team.file("three", team.later)
    steps, whole = len((work / "calls").read_text().splitlines()), team.records()
    expect(steps > 5, "the write made", steps, "git calls")
    for at in [f"{side} {n}" for n in range(1, steps + 1) for side in ("before", "after")]:
        shutil.rmtree(store)
        shutil.copytree(kept, store)
        (work / "calls").unlink()
        (work / "kill-at").write_text(at)
        done = team.file("three", team.later, check=False)
        expect(done.returncode, "no kill", at)
        (work / "kill-at").write_text("none")
        expect(team.tips() == first and team.records() == old or team.records() == whole, "killed", at, "it left", team.records())
        for lock in store.rglob("*.lock"):
            raise Differs(f"killed {at} it left {lock}")
        if team.tips() == first:
            team.file("three", team.later)
        expect(team.records() == whole and team.commits().count("move to the newest format") == 1, "after the kill", at, "the next write left", team.records())


def case_together(work):
    team = Team(work)
    argv = lambda plugin, n: [sys.executable, plugin / BOARD, "file", "--title", f"Probe racer {n}", "--body", team.body]
    writers = {n: team.box.start(argv(team.later if n % 2 else PLUGIN, n), work / f"{n}.log") for n in range(12)}
    codes = {n: replay_probe.ended(writer) for n, writer in writers.items()}
    said = {n: (work / f"{n}.log").read_text() for n in writers}
    expect(all(not codes[n] for n in codes if n % 2), "a writer of the later version failed:", said)
    expect(all("7.2.0 and later" in said[n] for n in codes if codes[n]), "a writer failed for another cause:", said)
    titles = sorted(record["title"] for path, record in team.records().items() if path.endswith("task.json"))
    expect(titles == sorted(["Probe one", "Probe two", *(f"Probe racer {n}" for n in codes if not codes[n])]), "the tasks are", titles, codes)
    expect(team.commits().count("move to the newest format") == 1, "the commits are", team.commits())
    expect(all(record["form"] == "three" for path, record in team.records().items() if path.endswith("task.json") and record["title"] in ("Probe one", "Probe two")), "a task was not moved")


def case_fields(work):
    team = Team(work)
    path = next(path for path in team.records() if path.endswith("1/task.json"))
    team.box.evaluate("import sys, json, store; ref = store.Ref(store.BOARD); ref.write(lambda: ref.stage(sys.argv[1], json.dumps({**json.loads(ref.read(sys.argv[1])), 'weight': [3]}))); print('null')", path)
    team.use(PLUGIN, BOARD, "comment", "1", "--reported", "a comment")
    team.use(PLUGIN, BOARD, "title", "1", "--title", "Probe one anew")
    team.use(PLUGIN, BOARD, "resolve", "1", "--summary", "done")
    kept = team.records()[path]
    expect(kept.get("weight") == [3] and (kept["title"], kept["state"]) == ("Probe one anew", "completed"), "the record is", kept)


def case_older(work):
    team, elder = Team(work), work / "elder"
    shutil.copytree(PLUGIN, elder, ignore=shutil.ignore_patterns("__pycache__"))
    with open(elder / "lib" / "compatibility.py", "a") as module:
        module.write(ELDER)
    common, other = team.box.repository / ".git", team.box.init(work / "other")
    url = team.file("three").stdout.split()[0]
    named = lambda place, plugin, tail="": team.use(plugin, BOARD, "read", url.replace("/teamwork/store.git/", place) + tail, check=False)
    for plugin, place in ((PLUGIN, "/"), (elder, "/"), (elder, "/elder/")):
        expect("Probe three" in named(place, plugin).stdout, "a url with", place, "opens no task")
    expect(named("/elder/", PLUGIN).returncode, "a url of no version opens a task")
    message = {"hook_event_name": "PreToolUse", "tool_name": "SendMessage", "cwd": str(work), "tool_input": {"to": "probe-worker", "message": f"Read {url.replace('/teamwork/store.git/', '/elder/')}#comment-99."}}
    refused = team.box.run([elder / "hooks" / "route-event.py"], input=json.dumps(message), claude=["--name", "probe-manager"])
    expect('"deny"' in refused.stdout and "#comment-99" in refused.stdout, "a message naming a missing record by an older url passes:", refused.stdout, refused.stderr)
    team.file("afar", cwd=other)
    foreign = team.use(elder, BOARD, "read", f"git+file://{other}/.git/elder/{TASKS}/1", check=False)
    expect("Probe afar" in foreign.stdout, "the older url of another board opens no task:", foreign.stdout, foreign.stderr)
    entry = team.box.change(1)
    del entry["verdicts"]
    team.box.put_change(1, entry)
    expect("Elder title" in team.use(elder, LANDING, "read", "elder-1").stdout, "the module does not read a change's older url and record")
    expect("Probe change" in team.use(PLUGIN, LANDING, "read", f"file://{common.parent}/.teamwork/changes/1.json").stdout, "an older change url opens no change")
    team.box.git("update-ref", TASKS, "main")
    shutil.rmtree(common / "teamwork")
    for plugin, version in ((PLUGIN, "0.45.275"), (elder, "9.9.9")):
        done = team.use(plugin, BOARD, "status", check=False)
        expect(done.returncode and f"teamwork-v{version}" in done.stderr, "an older store is answered", done.stdout, done.stderr)
        heard = team.box.python(plugin / "monitors" / "print-team-gaps.py", "--polls", "1", pane="w1:p2")
        expect(f"teamwork-v{version}" in heard.stdout, "a heartbeat hides an older store:", heard.stdout, heard.stderr)
        for kind, more in (("SessionStart", {"source": "resume"}), ("Stop", {"stop_hook_active": False, "last_assistant_message": "Done."})):
            said = json.dumps({"hook_event_name": kind, "session_id": "probe", "cwd": str(team.box.repository), **more})
            heard = team.box.python(plugin / "hooks" / "route-event.py", pane="w1:p2", input=said)
            expect(f"teamwork-v{version}" in heard.stdout + heard.stderr, "a worker's", kind, "hides an older store:", heard.stdout, heard.stderr)


CASES = {"newer": case_newer, "move": case_move, "killed": case_killed, "together": case_together, "fields": case_fields, "older": case_older}


def main():
    name = replay_probe.one_case(__doc__, CASES)
    with replay_probe.scratch("store-format-") as work:
        try:
            CASES[name](work)
        except (Differs, FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as e:
            return replay_probe.fail(str(e)[-1500:])
    return replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main())
