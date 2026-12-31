#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Merge approved changes at the same time by use-landing.py in a scratch repository with a bare `origin` and a slow stand-in whole check, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS` or `FAIL`; exit 1 on any fail. The check logs its start and end, so a check lost to another landing or run beside another shows.

usage: replay-landing-queue.py [--case <name>]...   (no argument: every one in turn)
- together: of four merges, one is killed in its turn, one stalls, one conflicts with the base and one is fine; the fine one lands, the stalled and the
  conflicting one say why not, no check is lost to another landing, `queue` shows the order, and the killed one lands when merged again
- asked: a merge that waits is refused at its turn when its task meanwhile asked the owner a question, naming it
- shared: of four merges that wait while another checks, three of two plugins land as a commit each, in the order asked, with their own versions and tags, after one check of the very commit
  the base then moves to, at once; the one that conflicts with the first of them waits its own turn, and `queue` shows who shares
- shared-failure: when that check fails, each is checked alone, and the one at fault alone is refused, with its cause, which the merge that ran the check prints too; a merge killed while it checks others lands nothing, and they land after it
- shared-push: when `origin` refuses the push of changes checked together, the merge that pushed says why before each is checked alone
- withdrawn: of four merges in one check, one is killed and one sent back by a judge meanwhile; neither lands, and the other two land after a check without them
- mended: a change that passes the check only with a later one of the same check lands with it; when that later one is withdrawn meanwhile, the first is checked anew and refused
- left-out: a change that asks twice lands once, one whose file the base's checkout holds untracked shares no check, one whose file appears there during the check is refused by itself, and
  one that removes the check does not spare the one before it
- unmoved: when `origin` took the merges checked together but the base here did not move, the first one's worker is told to read the base and nothing is checked again
- newer: a change merged again at a newer approved head while a shared check holds its older one lands that older one alone, and the second call says the change is closed
- untagged: with no `origin`, when the base does not move to merges checked together, no tag of theirs stays, and each lands when merged again
- base-fault: a refusal names each failed runner, whether the base fails it too, and says so when the base's check takes no runner names; nothing of it lands, and `queue` shows the fault
- fault-owner: a runner the base fails in one case is this change's fault in another, and so is a failure no runner names; one that crashes here is cleared of nothing; each says what to fix
- fault-gone: a fault goes from `queue` when any change lands by a check that passes, a mend may still be named for it, and one named again for a second runner takes both with it
- mend-first: only an open change is named the mend of a fault a refused merge found, by a worker who may merge it, one at a time; the waiting merges then hold, start no check and keep their order, the mend lands before
  them, and they go on by themselves once it lands or is abandoned
- mend-at-times: a runner the base passes alone, as one that fails under load, is mended first too, by another change that edits it, and the refusal says so
- mend-late: the waiting merges hold no longer than the mend's time, which naming it again does not start anew, nor once the session that named it ended, as `queue` says, and a mend merged later still lands before those not begun
- apart: a change over another open one is filed and judged, told what holds it back, and merges only once that one landed and its own commits are rebased alone, by the same approval when nothing else
  changed, also when that one was amended since; one filed again keeps its commits
- apart-way: a merge refused for another change's commit names the `git rebase --onto` that takes it out
- apart-free: a change below another merges first; one that held another's head and took it out again takes nothing, nor does a branch used again after its change landed; a successor merges once the
  change it takes over is abandoned
- apart-heads: a change over two others is told each, open or landed; a head only filed or only judged at counts;
  a change filed before its first commit waits and the one below does not; one judged at a head another open change had lands only once that one is abandoned, and not once it is filed again; a commit of the base holds nothing back; a new text is told as the filing is, and a branch that goes on where it landed is held to a rebase
- apart-unlogged: with no branch log left, a change over a head another was filed at does not merge, also when it took that by a fast-forward cherry-pick and that one was amended since; one whose commits
  are its own, reverted, reworded, with a fixup, and beside a pull of the base, does
- early-word: of three merges that wait behind one, the one that conflicts with it is told so at once, with the file, by its worker's monitor, its own output and `queue`, and the others are
  not; one the base alone refuses once it moved is told so by `queue`; rebased and judged once that one landed, it lands
- early-order: of two that conflict ahead its worker waits for the last; one that conflicts itself, or whose branch is gone, counts for no other; none passes one ahead that conflicts with
  it, though that one can share no check
- early-hidden: a conflict by a rename, by a folder named as a file ahead, a file named as a folder ahead or beside the version line the release writes is told as well, by the file's own name, and so are two ahead that conflict only together
- early-mend: a mend named after a waiting merge counts as ahead of it, and that merge's own output says so
- turns: four merges started at once, on a base that moved, all land, no two checks at once, so none is lost to another landing
- order: while one merges and two wait, `use-landing.py queue` prints the three changes in the order they land, and none once all have landed, and each that waits says after which
- conflict: of three merges started at once, the one that conflicts with what landed before it exits 1 naming the conflict and runs no check, and the others land; one that
  conflicts with the base already is told so while another still checks
- killed: a merge killed while its check runs frees its place: the next one lands, and the killed change lands when merged again
- stalled: a merge whose check runs past the limit exits 1 naming it, and the next one lands
- frozen: a merge stopped by a signal past the limit is passed by the next one, and once it goes on it lands nothing over what landed
- held-up: a merge whose check is suspended past the limit is not told as passed, and it and the next one land in the order they asked
- merged-base: a head that merged the moved base in, with an approval for the merge, still has the whole check run on it, and a failing check refuses it
- crash-line: a case that crashes gets a `fail <case>` line with its error, which a refused merge then prints, and one that says its own `fail` line keeps that alone
- unchecked-tree: on a base that did not move a merge runs the check too, and one it fails lands nothing; one that passed and whose push was refused lands later with no second check, but not on a pass of another tree, of some
  runners alone or of an earlier day, nor on a failed one; one the repository's file lets go first lands with none and names `check` in one line, till a tree with it passes
- repository-decides: on a moved base a merge lands with no check and no turn at the machine once the repository's file answers `behind`, and names `check` to its worker; `first` and a file that
  knows no such question have it checked, as does a `behind` with a failing exit, and a repository that never answered `behind` is told of no check behind;
  one with no such file lands with none, and one that drops it is told of no check behind either
- crossed: a change that left its base at two commits is checked even at `behind`, since no one base says what landed since its judge
- checked-behind: one check on the base covers all that landed with none, and is logged with them and the tree it read, a second call ends at once beside it, one inside a turn is refused, and it gives way to a merge that waits for its own check, whose pass covers them, and to another repository's, unless that one is frozen;
  a failure that shows again is in `queue` as a fault of the base with the changes it may come from, until a mend lands, also one no runner names, and one that passes when tried again is none
- passes-by: a merge the repository's file lets go lands while another is checked, and that one then lands on the check it had, made anew on the base; one that shares a file with the base's landings, with the one checked, or
  with one that waits before it, waits, and so does one the file lets go but whose ahead it conflicts with; a base that moved in a shared file has the one checked again, and after two such rounds none passes it
- passes-at-turn: one that already waits when the turn begins passes too, taken into no shared check, but not before a named mend it shares a file with that asked later; and a base moved by hand
  during a check is unchecked after it
- older-code: a push to `origin` and the base by code that knows no queue, while a merge has the turn, has that merge checked again on the new base, and loses no commit"""
import contextlib
import fcntl
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

LANDING = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "use-landing.py"
BOARD = LANDING.with_name("use-board.py")
CHECK = """import os, pathlib, sys, time
if sys.argv[1] == "--when":
    answer = pathlib.Path({log!r}).with_name("answer")
    if answer.exists() and answer.read_text() == "shared":
        import subprocess
        sides = [set(subprocess.run(["git", "diff", "--name-only", *pair], capture_output=True, text=True).stdout.split()) for pair in (sys.argv[2:4], sys.argv[3:5])]
        sys.exit(print("first" if sides[0] & sides[1] else "behind"))
    if answer.exists():
        print(answer.read_text().rstrip("!"))
    sys.exit(0 if answer.exists() and not answer.read_text().endswith("!") else 2)
log = open({log!r}, "a", buffering=1)
log.write("start %d %s\\n" % (os.getpid(), sys.argv[2]))
time.sleep(600 if pathlib.Path("hang.txt").exists() else 1.5)
while pathlib.Path({log!r}).with_name("hold").exists():
    time.sleep(0.1)
def broken(name):
    return pathlib.Path(name + ".txt").exists() and not pathlib.Path("mend.txt").exists()
if sys.argv[3:] and pathlib.Path("strict.txt").exists():
    sys.exit(int(pathlib.Path("strict.txt").read_text()))
failed = [name for name in ("sick", "own") if broken(name) and (not sys.argv[3:] or name + ".py" in sys.argv[3:])]
print("note skipped.py: skip: a case that may not run here")  # as the real check prints, passing or not
if pathlib.Path("flaky.txt").exists() and not sys.argv[3:]:
    print("fixture flaky.py: exit 1, FAIL")
    print("    fail busy: seen at times")
    if "step" in pathlib.Path("flaky.txt").read_text():
        print("fixture flaky.py step: exit 1, FAIL")
    failed.append("crash")
if "sick" in failed and pathlib.Path("crash.txt").exists():
    print("fixture sick.py: exit 1, RuntimeError: boom")
    if "late" in pathlib.Path("crash.txt").read_text():
        print("    fail first: seen")
    failed.remove("sick")
    failed.append("crash")
for name in failed:
    if name == "crash":
        continue
    print("fixture " + name + ".py: exit 1, FAIL")
    print("    fail first: seen")
    if sys.argv[3:]:
        print("    fail again: seen")
    if name == "sick":
        print("    option tool.py: read 1 gave exit 2")
    if name == "sick" and pathlib.Path("more.txt").exists():
        print("    option tool.py: drop 1 gave exit 2")
if pathlib.Path("loose.txt").exists() and not sys.argv[3:]:
    print("unreached loose.txt")
    print("notes.txt: unreached, as a note says")  # a loose fault that only looks like a note
    failed.append("loose")
if failed:
    print("FAIL: summary")
    log.write("end %d\\n" % os.getpid())
    sys.exit(1)
bad = pathlib.Path("bad.txt").exists() and pathlib.Path("moved.txt").exists() and not pathlib.Path("mend.txt").exists()
log.write("end %d\\n" % os.getpid())
sys.exit("bad beside moved" if bad else 0)
"""
RELEASE = """import json, pathlib, re, subprocess, sys
base, merge, out = sys.argv[1:]
def git(*argv):
    return subprocess.run(["git", *argv], capture_output=True, text=True, check=True).stdout
for name in ("one", "two"):
    path = name + "/.claude-plugin/plugin.json"
    if git("diff", "--name-only", base, merge, "--", ":(top)" + name):
        version = "1.0.%d" % (int(json.loads(git("show", base + ":" + path))["version"].split(".")[2]) + 1)
        pathlib.Path(out, path).parent.mkdir(parents=True)
        pathlib.Path(out, path).write_text(re.sub(r'"version": "[^"]*"', '"version": "%s"' % version, git("show", merge + ":" + path)))
        print(name + "-v" + version)
"""
LIMIT = "6"  # seconds a turn may take in a case that outlasts it
STILL_LOOKS = 120  # how many looks in a row find nothing written before a case is ended, far more than the git starts between two writes of a sound merge


class Still:
    """Called again and again, True once STILL_LOOKS looks in a row found no file written in the case's `folder`, where each step of a merge and of its check writes one. Git's objects and uv's cache are left out, since a mere question about the queue writes there. A look comes a second after the last and
    starts a git, so the time allowed grows with the load all along. The processes that run tell nothing here, since a merge that waits in line starts some again and again."""
    folder = None

    def __init__(self):
        self.seen, self.looks, self.looked = None, 0, time.monotonic()

    def __call__(self):
        if time.monotonic() - self.looked < 1:
            return False
        subprocess.run(["git", "--version"], stdout=subprocess.DEVNULL, check=True)
        found = {}
        for path, folders, names in os.walk(self.folder):
            folders[:] = [name for name in folders if name not in ("objects", ".cache")]
            for each in (os.path.join(path, name) for name in names):
                with contextlib.suppress(FileNotFoundError):  # removed meanwhile
                    found[each] = os.lstat(each).st_mtime_ns
        self.looks = self.looks + 1 if found == self.seen else 0
        self.seen, self.looked = found, time.monotonic()
        return self.looks >= STILL_LOOKS


class Team:
    def __init__(self, work):
        self.work, self.log = work, work / "checks.log"
        Still.folder = work
        self.log.touch()
        self.sandbox = replay_probe.Sandbox(work)
        self.repository, self.origin = self.sandbox.repository, work / "origin.git"
        self.sandbox.git("init", "-q", "--bare", self.origin)
        self.sandbox.git("remote", "add", "origin", self.origin)
        self.commit(self.repository, {".github/check-merge.py": CHECK.format(log=str(self.log)), "a.txt": "base\n"}, "base files")
        self.sandbox.git("push", "-q", "-u", "origin", "main")
        self.trees, self.heads, self.count = {}, {}, 0

    def commit(self, tree, files, message):
        for name, text in files.items():
            if text is None:
                (tree / name).unlink()
                continue
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            replay_probe.write_text(tree, name, text)
        self.sandbox.git("add", "-A", cwd=tree)
        self.sandbox.git("commit", "-q", "-m", message, cwd=tree)

    def use(self, *argv, cwd=None, **options):
        done = self.sandbox.python(LANDING, *argv, cwd=cwd, **options)
        if done.returncode:
            raise RuntimeError(f"use-landing.py {' '.join(map(str, argv))}: exit {done.returncode}: {done.stdout}{done.stderr}")
        return done.stdout

    def approve(self, number):
        tree = self.trees[number]
        self.heads[number] = self.sandbox.git("rev-parse", "HEAD", cwd=tree).strip()
        self.use("verdict", "--change", number, "--head", self.heads[number], "--base", self.sandbox.git("rev-parse", "main").strip(), cwd=tree)

    def ready(self, files, cites="#1"):
        """A change of FILES by a worker of its own, approved; its number."""
        self.count += 1
        number, name = str(self.count), f"part{self.count}-worker"
        self.trees[number] = tree = pathlib.Path(self.use("add", name, "main").strip())
        self.commit(tree, files, f"work of {name}")
        self.use("change", name, f"Probe {number}", replay_probe.write_text(self.work, "body.md", f"Probe change. Closes {cites}.\n"), cwd=tree)
        self.approve(number)
        return number

    def rev(self, name, tree=None):
        return self.sandbox.git("rev-parse", name, cwd=tree or self.repository).strip()

    def head(self, number):
        return self.rev("HEAD", self.trees[number])

    def on(self, low, files, name):
        """A change of FILES by NAME on top of the branch of change LOW, with no verdict yet; its number and what filing it printed."""
        self.count += 1
        number = str(self.count)
        self.trees[number] = tree = pathlib.Path(self.use("add", name, f"part{low}-worker").strip())
        self.commit(tree, files, f"work of {name}")
        return number, self.file(number, name)

    def file(self, number, branch):
        """Files BRANCH as the change NUMBER, the count going back when it is refused; what it printed."""
        body = replay_probe.write_text(self.work, "body.md", "Probe change. Closes #1.\n")
        done = self.sandbox.python(LANDING, "change", branch, f"Probe {number}", body, cwd=self.trees[number])
        self.count -= bool(done.returncode)
        return done.stdout + done.stderr

    def judged(self, number, base):
        time.sleep(1.1)  # a verdict's time is in whole seconds
        self.heads[number] = self.head(number)
        done = self.sandbox.python(LANDING, "verdict", "--change", number, "--head", self.heads[number], "--base", base, cwd=self.trees[number])
        return done.returncode, done.stdout + done.stderr

    def merged(self, number):
        return ends([self.merge(number)])[0]

    def move(self, files=None):
        self.commit(self.repository, files or {"moved.txt": "moved\n"}, "main moves")
        self.sandbox.git("push", "-q", "origin", "main")

    def mend(self, number, runner):
        """The session of change NUMBER's worker, which named it the mend of RUNNER and lives on until it is killed."""
        argv = replay_probe.as_claude(["/bin/sh", "-c", '"$@"; sleep 600', "sh", LANDING, "mend", number, runner], ["--name", f"part{number}-worker"], self.work / "stand-in")
        session = replay_probe.Group(argv, cwd=self.trees[number], env=self.sandbox.environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.until(lambda: any(line.startswith("the base ") and f" {runner}, as" in line and f"change {number} mends it" in line for line in self.use("queue").splitlines()))
        return session

    def merge(self, number, claude=(), **variables):
        """The merge of change NUMBER, started and not waited for, in a process group of its own."""
        argv = replay_probe.as_claude([LANDING, "merge", number, self.heads[number]], claude, self.work / "stand-in")
        return replay_probe.Group(argv, cwd=self.trees[number], env={**self.sandbox.environment, **variables}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def behind(self, numbers):
        """The merges of NUMBERS: the first checked alone while the others asked in that order, and these now share a check that goes on until `hold` goes."""
        hold = self.work / "hold"
        hold.touch()
        ended = self.checks()[2]
        runs = [self.merge(numbers[0])]
        self.until(lambda: self.checks()[0] == ended + 1)
        for number in numbers[1:]:
            runs.append(self.merge(number))
            self.until(lambda: f"change {number}" in self.use("queue"))
        hold.unlink()
        self.until(lambda: self.checks()[2] == ended + 1)
        hold.touch()  # the next check sleeps before it looks
        self.until(lambda: self.checks()[0] == ended + 2)
        return runs

    def checks(self):
        """(checks started, the most that ran at once, checks ended)."""
        now = most = ended = started = 0
        for line in self.log.read_text().splitlines():
            now += 1 if line.startswith("start") else -1
            started, ended, most = started + line.startswith("start"), ended + line.startswith("end"), max(most, now)
        return started, most, ended

    def until(self, done):
        still = Still()
        while not done():
            if still():
                raise RuntimeError(f"line {sys._getframe(1).f_lineno} waited for what never came, while nothing was written for {STILL_LOOKS} looks")
            time.sleep(0.05)

    def landed(self):
        """The numbers of the changes on `origin`'s main, first landed first, when the local main is the same commit."""
        same = self.sandbox.git("rev-parse", "main") == self.sandbox.git("rev-parse", "refs/heads/main", cwd=self.origin)
        subjects = self.sandbox.git("log", "--reverse", "--format=%s", "main").splitlines()
        return [subject.split()[1] for subject in subjects if subject.startswith("Probe ")] if same else ["local main is not origin's"]


def ends(runs):
    """The last words and exit code of each of RUNS, all killed when they stand `Still`."""
    still, said = Still(), []
    for run in runs:
        while True:
            try:
                said.append((run.communicate(timeout=1)[0].strip()[-900:], run.returncode))
                break
            except subprocess.TimeoutExpired:
                if still():
                    for each in runs:
                        each.kill()
                    raise RuntimeError(f"line {sys._getframe(1).f_lineno} waited for merges that wrote nothing for {STILL_LOOKS} looks") from None
    return said


def turns(team, cases):
    numbers = [team.ready({f"new{n}.txt": "new\n"}) for n in range(4)]
    team.move()
    said = ends([team.merge(number) for number in numbers])
    cases.step("turns", all(code == 0 for _, code in said) and sorted(team.landed()) == numbers and team.checks()[1] == 1, f"{said} {team.landed()} {team.checks()}")


def order(team, cases):
    numbers = [team.ready({f"new{n}.txt": "new\n"}) for n in range(3)]
    team.move()
    hold = team.work / "hold"
    hold.touch()  # the first check goes on until the others asked
    runs = [team.merge(numbers[2])]
    team.until(lambda: team.checks()[0] == 1)
    for number in numbers[:2]:  # each takes its place before the next asks
        runs.append(team.merge(number))
        team.until(lambda: f"change {number}" in team.use("queue"))
    shown = team.use("queue")
    hold.unlink()
    said, wanted = ends(runs), [numbers[2], numbers[0], numbers[1]]
    places = [shown.find(f"change {number}") for number in wanted]
    after = team.use("queue")
    cases.step("order", f"after change {numbers[2]}" in said[1][0] and -1 not in places and places == sorted(places) and team.landed() == wanted and "change " not in after, f"{shown} | {said} {team.landed()} | {after}")


def conflict(team, cases):
    first, clash, last = team.ready({"a.txt": "first\n"}), team.ready({"a.txt": "clash\n"}), team.ready({"c.txt": "last\n"})
    early = team.ready({"moved.txt": "early\n"})
    team.move()
    hold = team.work / "hold"
    hold.touch()
    runs = [team.merge(first)]
    team.until(lambda: team.checks()[0] == 1)
    told = ends([team.merge(early)])  # while the first still checks
    hold.unlink()
    said = ends([*runs, team.merge(clash), team.merge(last)])
    cases.step("conflict", told[0][1] == 1 and "conflicts with main" in told[0][0] and [code for _, code in said] == [0, 1, 0] and "conflicts with main" in said[1][0] and team.landed() == [first, last] and team.checks() == (2, 1, 2),
               f"{told} {said} {team.landed()} {team.checks()}")


def killed(team, cases):
    dead, next_one = team.ready({"b.txt": "dead\n"}), team.ready({"c.txt": "next\n"})
    team.move()
    run = team.merge(dead)
    team.until(lambda: team.checks()[0] == 1)
    waiting = team.merge(next_one)
    time.sleep(0.5)
    os.killpg(run.pid, signal.SIGKILL)
    run.wait()
    said = ends([waiting])
    alone = team.landed()
    again = ends([team.merge(dead)])
    cases.step("killed", said[0][1] == 0 and alone == [next_one] and again[0][1] == 0 and team.landed() == [next_one, dead], f"{said} {alone} | {again} {team.landed()}")


def stalled(team, cases):
    slow, next_one = team.ready({"hang.txt": "hang\n"}), team.ready({"c.txt": "next\n"})
    team.move()
    run = team.merge(slow, TEAMWORK_CHECK_SECONDS=LIMIT)
    team.until(lambda: team.checks()[0] == 1)
    said = ends([run, team.merge(next_one, TEAMWORK_CHECK_SECONDS=LIMIT)])
    cases.step("stalled", said[0][1] == 1 and "check-merge.py" in said[0][0] and said[1][1] == 0 and team.landed() == [next_one], f"{said} {team.landed()}")


def frozen(team, cases):
    stopped, next_one = team.ready({"b.txt": "stopped\n"}), team.ready({"c.txt": "next\n"})
    team.move()
    run = team.merge(stopped, TEAMWORK_CHECK_SECONDS=LIMIT)
    team.until(lambda: team.checks()[0] == 1)
    os.killpg(run.pid, signal.SIGSTOP)
    try:
        said = ends([team.merge(next_one, TEAMWORK_CHECK_SECONDS=LIMIT)])  # the machine's turn outlasts the merge's by a grace
        alone = team.landed()
    finally:
        os.killpg(run.pid, signal.SIGCONT)
    late = ends([run])
    cases.step("frozen", said[0][1] == 0 and alone == [next_one] and late[0][1] == 1 and team.landed() == [next_one], f"{said} {alone} | {late} {team.landed()}")


def held_up(team, cases):
    limit = 12  # more than two marks of what a turn was held up, so that a merge that marks none is passed well before the check goes on
    numbers = [team.ready({"b.txt": "held\n"}), team.ready({"c.txt": "next\n"})]
    team.move()
    runs = [team.merge(numbers[0], TEAMWORK_CHECK_SECONDS=str(limit))]
    team.until(lambda: team.checks()[0] == 1)
    check = int(team.log.read_text().split()[1])
    os.kill(check, signal.SIGSTOP)
    try:
        runs.append(team.merge(numbers[1], TEAMWORK_CHECK_SECONDS=str(limit)))
        time.sleep(1.5 * limit)
        shown = team.use("queue", TEAMWORK_CHECK_SECONDS=limit)
    finally:
        os.kill(check, signal.SIGCONT)
    said = ends(runs)
    cases.step("held-up", [code for _, code in said] == [0, 0] and "past its limit" not in shown and team.landed() == numbers, f"{shown} | {said} {team.landed()}")


def crash_line(team, cases):
    script = replay_probe.write_text(team.work, "every.py", f"""import sys
sys.path.insert(0, {str(pathlib.Path(replay_probe.__file__).parent)!r})
import replay_probe
if sys.argv[1:]:
    if sys.argv[2] == "crash":
        raise PermissionError(1, "not permitted")
    sys.exit("fail told: its own words")
sys.exit(replay_probe.run_every(__file__, "--case", ["crash", "told"]))
""")
    said = replay_probe.sh(sys.executable, script, cwd=team.work, environment=team.sandbox.environment, check=False).stdout
    lines = [line for line in said.splitlines() if line.startswith("fail ")]
    cases.step("crash-line", lines == ["fail crash: PermissionError: [Errno 1] not permitted", "fail told: its own words"], said)


def merged_base(team, cases):
    good, bad = team.ready({"b.txt": "good\n"}), team.ready({"bad.txt": "bad\n"})
    team.move()
    for number in (good, bad):
        team.sandbox.git("merge", "-q", "--no-edit", "main", cwd=team.trees[number])
        team.approve(number)
    refused = ends([team.merge(bad)])
    passed = ends([team.merge(good)])
    cases.step("merged-base", refused[0][1] == 1 and "bad beside moved" in refused[0][0] and passed[0][1] == 0 and team.landed() == [good] and team.checks() == (2, 1, 2),
               f"{refused} | {passed} {team.landed()} {team.checks()}")


def unchecked_tree(team, cases):
    bad, fine = team.ready({"sick.txt": "sick\n"}), team.ready({"b.txt": "b\n"})
    refused = team.merged(bad)
    cases.step("a failing check on an unmoved base refuses", refused[1] == 1 and "fixture sick.py" in refused[0] and "the merged tree fails" in refused[0] and "the base moved" not in refused[0] and team.landed() == [], (refused, team.landed()))
    log, hook = team.sandbox.config / "teamwork" / "turns" / ".log.jsonl", team.origin / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)

    def unpushed(number):
        """The exit of the merge of NUMBER when `origin` refuses its push, and how many checks began by then."""
        replay_probe.write_text(hook.parent, hook.name, '#!/bin/sh\nrm "$0"\nexit 1\n').chmod(0o755)
        return team.merged(number)[1], team.checks()[0]
    before = team.checks()[0]
    said = [unpushed(fine)]
    *rest, whole = [json.loads(line) for line in log.read_text().splitlines()]
    older = {key: value for key, value in whole.items() if key != "whole"}  # a row from before the log told of it
    for spoiled in ({**whole, "whole": False}, {**whole, "tree": "0" * 40}, {**whole, "exit": 1}, {**whole, "exit": None, "stopped": True}, {**whole, "at": "2020-01-01T00:00:00Z"}, older):  # each stands for the pass in turn
        log.write_text("".join(json.dumps(line) + "\n" for line in [*rest, spoiled]))
        said.append(unpushed(fine))
    cases.step("only a whole pass of today on this tree counts", whole.get("whole") is True and said == [(1, before + n) for n in range(1, 8)], (whole, said))
    with log.open("a") as lines:  # another turn since
        lines.write(json.dumps({**whole, "tree": "0" * 40}) + "\n")
    landed = team.merged(fine)
    cases.step("a tree that passed lands with no second check", landed[1] == 0 and team.landed() == [fine] and team.checks()[0] == before + 7 and "use-landing.py check" not in landed[0], (landed, team.checks()))
    (team.work / "answer").write_text("behind")
    late = team.ready({"c.txt": "c\n"})
    first = team.merged(late)
    cases.step("one let go first names its check", first[1] == 0 and team.checks()[0] == before + 7 and f"no whole check covers change {late} yet: run `use-landing.py check`" in first[0], (first, team.checks()))
    (team.work / "answer").write_text("first")
    covering = team.ready({"d.txt": "d\n"})
    stopped = unpushed(covering)
    covered = team.merged(covering)
    cases.step("a pass on what lands covers the one let go first", stopped == (1, before + 8) and covered[1] == 0 and team.checks()[0] == before + 8 and "use-landing.py check" not in covered[0], (stopped, covered, team.checks()))


def repository_decides(team, cases):
    numbers = [team.ready({f"{name}.txt": f"{name}\n"}) for name in "bcdef"]
    team.move()
    told, answer = "use-landing.py check", team.work / "answer"
    said = ends([team.merge(numbers[0])])
    answer.write_text("first")
    said += ends([team.merge(numbers[1])])
    unmoved = team.ready({"g.txt": "g\n"})
    told_unmoved = ends([team.merge(unmoved)])[0]
    answer.write_text("behind!")
    said += ends([team.merge(numbers[4])])
    checks = team.checks()[0]
    answer.write_text("behind")
    argv = [LANDING, "turn", "machine", "--", "sleep", "600"]
    holder = replay_probe.Group(argv, cwd=team.repository, env=team.sandbox.environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        team.until(lambda: "turn at machine" in team.use("queue"))
        said += ends([team.merge(numbers[2])])
    finally:
        holder.kill()
        holder.wait()
    behind = team.checks()[0]
    (team.repository / ".github" / "check-merge.py").unlink()
    team.move()
    said += ends([team.merge(numbers[3])])
    wrong = [name for name, right in {
        "all land": [code for _, code in said] == [0] * 5 and team.landed() == [*numbers[:2], unmoved, numbers[4], *numbers[2:4]],
        "no answer, `first`, on an unmoved base too, and a failing `behind` are checked": checks == 4,
        "`behind` and no file are not": behind == 4 and team.checks()[0] == 4,
        "only `behind` names the check, while there is one": [told in one for one, _ in said] == [False, False, False, True, False] and told not in told_unmoved[0] and f"covers change {numbers[2]} yet" in said[3][0]
        and "covers all" in team.use("check")}.items() if not right]
    cases.step("repository-decides", not wrong, f"{wrong}: {said} {team.landed()} {team.checks()}")


def crossed(team, cases):
    # a branch and its base that each took in the other's older commit
    tree = pathlib.Path(team.use("add", "crossed-worker", "main").strip())
    team.commit(tree, {"b.txt": "b\n"}, "work")
    early = team.sandbox.git("rev-parse", "HEAD", cwd=tree).strip()
    team.move()
    team.sandbox.git("merge", "-q", "--no-edit", "main", cwd=tree)
    team.sandbox.git("merge", "-q", "--no-ff", "--no-edit", early)
    team.sandbox.git("push", "-q", "origin", "main")
    team.commit(tree, {"c.txt": "c\n"}, "more work")
    team.trees["1"] = tree
    team.use("change", "crossed-worker", "Probe 1", replay_probe.write_text(team.work, "body.md", "Probe change. Closes #1.\n"), cwd=tree)
    team.approve("1")
    (team.work / "answer").write_text("behind")
    said = ends([team.merge("1")])
    cases.step("crossed", said[0][1] == 0 and team.landed() == ["1"] and team.checks()[0] == 1, f"{said} {team.landed()} {team.checks()}")


def checked_behind(team, cases):
    def behind():
        return replay_probe.Group([LANDING, "check"], cwd=team.repository, env=team.sandbox.environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    answer, hold = team.work / "answer", team.work / "hold"
    one, two, three, shy, flaky, sick, after, last, mend, loose = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("b", "c", "d", "e", "flaky", "sick", "f", "g", "mend", "loose")]
    team.move()
    answer.write_text("behind")
    ends([team.merge(one)])
    ends([team.merge(two)])
    hold.touch()
    first = behind()
    team.until(lambda: team.checks()[0] == 1)
    second = ends([behind()])[0]
    hold.unlink()
    passed = ends([first])[0]
    shared = team.checks()
    line = json.loads((team.sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()[-1])
    logged = line["changes"] if line.get("tree") == team.sandbox.git("rev-parse", "main^{tree}").strip() else line  # with the tree of the tip the check read
    ends([team.merge(three)])
    hold.touch()
    yields = behind()
    team.until(lambda: team.checks()[0] == 2)
    answer.write_text("first")
    waits = team.merge(shy)
    team.until(lambda: team.checks()[0] == 3)
    stopped = team.checks()[2]  # it never came to its end
    hold.unlink()
    gave = ends([waits, yields])
    marked = [json.loads(text).get("gave") for text in (team.sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()]  # the log tells it from a limit's stop
    covered = team.checks()
    answer.write_text("behind")
    ends([team.merge(flaky)])
    retried = ends([behind()])[0]
    once, alone = [[row.get(key) for key in ("tree", "args", "exit", "whole")] for row in map(json.loads, (team.sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()[-2:])]
    ends([team.merge(sick)])
    ends([team.merge(after)])
    fault = ends([behind()])[0]
    answer.write_text("first")
    ends([team.merge(last)])  # refused by the same fault, whose landings `queue` still names
    answer.write_text("behind")
    shown = team.use("queue")
    kept = json.loads((team.repository / ".git" / "teamwork" / "landing-faults" / "faults.json").read_text())["runners"]["sick.py"]
    session = team.mend(mend, "sick.py")
    mended = ends([team.merge(mend)])[0]
    session.kill()
    session.wait()
    # a frozen merge of another repository: alive, its turn past its limit
    line = team.sandbox.config / "teamwork" / "turns" / "machine"
    with (line / "0.json").open("w") as frozen:
        fcntl.flock(frozen, fcntl.LOCK_EX)
        json.dump({"by": "elsewhere", "command": "check-merge.py", "at": "2026-01-01T00:00:00Z", "turn": 1, "limit": 1, "alone": False}, frozen)
        frozen.flush()
        clean = ends([behind()])[0]
    inside = ends([replay_probe.Group([LANDING, "turn", "machine", "--", LANDING, "check"], cwd=team.repository, env=team.sandbox.environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)])[0]
    ends([team.merge(loose)])
    before = team.checks()[0]
    hold.touch()
    unnamed = behind()
    team.until(lambda: team.checks()[0] == before + 1)
    # another repository's merge, by the name of what it runs in the machine's turn
    elsewhere = replay_probe.write_text(team.work, "check-merge.py", f"#!/bin/sh\ntouch '{team.work}/other'\n")
    elsewhere.chmod(0o755)
    other = ends([replay_probe.Group([LANDING, "turn", "machine", "--", elsewhere], cwd=team.repository, env=team.sandbox.environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)])[0]
    hold.unlink()
    unnamed = ends([unnamed])[0]
    whole, chosen = [[row.get(key) for key in ("tree", "args", "exit")] for row in map(json.loads, (team.sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()[-2:])]
    again, told_loose = team.checks()[0], team.use("queue")
    wrong = [name for name, right in {
        "one check for both": passed[1] == 0 and f"with change {one}, {two}" in passed[0] and shared[::2] == (1, 1),
        "the log names both": logged == [int(one), int(two)],
        "a second call ends at once": second[1] == 0 and "another call checks" in second[0],
        "it gives way": stopped == 1 and [code for _, code in gave] == [0, 0] and covered[::2] == (3, 2) and "covers all" in gave[1][0] and marked.count(True) == 1,
        "a fault that shows at times is none": retried[1] == 0 and "flaky.py failed once and passed" in retried[0] and "fail busy: seen at times" in retried[0] and once[:2] == alone[:2] and (bool(once[2]), alone[2]) == (True, 0) and (once[3], alone[3]) == (True, False),  # one run again in the log
        "a fault names where it may come from": fault[1] == 1 and "main fails sick.py" in fault[0] and f"change {sick}, {after}" in fault[0]
        and f"the base fails sick.py, as the check behind change {sick}, {after} found" in shown and "flaky" not in shown and kept["said"].startswith("fixture sick.py: exit 1") and "fail again: seen" in kept["said"] and kept["said"] in fault[0]
        and "flaky.py failed once and passed" in fault[0] and "fail busy: seen at times" in fault[0],
        "the mend ends it": mended[1] == 0 and clean[1] == 0 and "the base fails sick.py" not in told_loose,
        "a turn holds none": inside[1] == 2 and "takes the machine's turn itself" in inside[0],
        "it gives way to another repository": other[1] == 0 and (team.work / "other").exists() and again == before + 3,  # the one stopped, the one after it, and its second try of flaky.py
        "a failure no runner names is a fault": unnamed[1] == 1 and "unreached loose.txt; notes.txt: unreached, as a note says" in unnamed[0] and "note skipped.py" not in unnamed[0] and "the base fails .github/check-merge.py, as the check behind" in told_loose
        and whole[0] == chosen[0] and whole[1] != chosen[1] and (bool(whole[2]), chosen[2]) == (True, 0)}.items() if not right]  # its flaky runner, passing alone, is no run of the whole again
    cases.step("checked-behind", not wrong, f"{wrong}: {passed} {second} {shared} {logged} {stopped} {gave} {covered} {retried} {fault} {shown} {mended} {clean} {inside} {other} {before} {again} {unnamed} {told_loose}")


def passes_by(team, cases):
    lines = [f"{n}\n" for n in range(30)]

    def edited(*at, name="m.txt"):
        return {name: "".join("edit\n" if n in at else line for n, line in enumerate(lines))}
    hold = team.work / "hold"
    team.commit(team.repository, {**edited(), **edited(name="n.txt"), **edited(name="k.txt")}, "files of many lines")
    team.sandbox.git("push", "-q", "origin", "main")
    # `checked` shares m.txt with the moved base, `same` n.txt with `checked`, and `stale` k.txt with the base alone
    checked, free, same, behind_same, stale, second, late = [team.ready(files) for files in (
        {**edited(29), **edited(29, name="n.txt")}, {"b.txt": "b\n"}, {**edited(15, name="n.txt"), "s.txt": "s\n"}, {"s.txt": "clash\n"}, edited(29, name="k.txt"), edited(25), {"d.txt": "d\n"})]
    team.move({**edited(0), **edited(0, name="k.txt")})
    (team.work / "answer").write_text("shared")
    hold.touch()
    run = team.merge(checked)
    team.until(lambda: team.checks()[0] == 1)
    waits = [team.merge(same)]
    team.until(lambda: f"change {same}" in team.use("queue"))
    waits.append(team.merge(behind_same))
    waits.append(team.merge(stale))
    team.until(lambda: f"change {stale}" in team.use("queue"))
    passed = ends([team.merge(free)])[0]
    beside, alive = team.landed(), run.poll() is None and all(one.poll() is None for one in waits)
    hold.unlink()
    first = ends([run])[0]
    order, checks = team.landed()[:2], team.log.read_text().split("\n")[1].startswith("end")
    rest = ends(waits)
    # rounds in vain, by a base that moves in the file it shares
    before = team.checks()[0]
    hold.touch()
    run = team.merge(second)
    for step in 1, 2:
        team.until(lambda: team.checks()[0] == before + step)
        team.move(edited(0, 3 * step, 15, 29))
        hold.unlink()
        team.until(lambda: team.checks()[2] == before + step)
        hold.touch()
    team.until(lambda: team.checks()[0] == before + 3)
    last = team.merge(late)
    team.until(lambda: f"change {late}" in team.use("queue"))
    time.sleep(2)  # enough to pass, were it let
    held = last.poll() is None and late not in team.landed()
    hold.unlink()
    ended = ends([run, last])
    wrong = [name for name, right in {
        "one that shares nothing passes": passed[1] == 0 and beside == [free] and alive,
        "the one checked lands on its check": first[1] == 0 and order == [free, checked] and checks,
        "what it shares a file with makes one wait": [code for _, code in rest] == [0, 1, 0] and "conflicts with main" in rest[1][0],
        "after two rounds none passes": held and [code for _, code in ended] == [0, 0] and team.landed()[-2:] == [second, late] and team.checks()[0] >= before + 3}.items() if not right]
    cases.step("passes-by", not wrong, f"{wrong}: {passed} {beside} {alive} | {first} {order} | {rest} | {held} {ended} {team.landed()} {team.checks()}")


def passes_at_turn(team, cases):
    lines = [f"{n}\n" for n in range(30)]

    def edited(at, *names):
        return {name: "".join("edit\n" if n == at else line for n, line in enumerate(lines)) for name in names}
    hold = team.work / "hold"
    team.commit(team.repository, {**edited(None, "m.txt", "n.txt", "k.txt"), "flaky.txt": "fails in a whole check alone\n"}, "files of many lines")
    team.sandbox.git("push", "-q", "origin", "main")
    refused, alone, checked, free, shares, mend, late = [team.ready(files) for files in (
        {"a1.txt": "a\n"}, edited(29, "m.txt"), edited(29, "n.txt"), {"b.txt": "b\n"}, edited(29, "k.txt"), {"flaky.py": "mended\n", **edited(15, "k.txt", "n.txt")}, {"d.txt": "d\n"})]
    team.move({"moved.txt": "moved\n"})
    ends([team.merge(refused)])  # so that a mend can be named
    team.move({"flaky.txt": None, **edited(0, "m.txt", "n.txt")})
    (team.work / "answer").write_text("shared")
    # the base moves by hand while one is checked, and nothing landed unchecked before
    before = team.checks()[0]
    hold.touch()
    run = team.merge(alone)
    team.until(lambda: team.checks()[0] == before + 1)
    team.move({"hand.txt": "by hand\n"})
    hold.unlink()
    by_hand = ends([run])[0]
    behind = ends([replay_probe.Group([LANDING, "check"], cwd=team.repository, env=team.sandbox.environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)])[0]
    covered = team.checks()[0]
    # both wait, held for a mend, when the first takes its turn
    session = team.mend(mend, "flaky.py")
    run = team.merge(checked)
    team.until(lambda: f"change {checked}:" in team.use("queue"))
    passer = team.merge(free)
    team.until(lambda: f"change {free}:" in team.use("queue"))
    hold.touch()
    session.kill()
    session.wait()
    passed = ends([passer])[0]
    beside = team.landed()
    team.until(lambda: team.checks()[0] == covered + 1)
    # the mend asks after one it shares a file with, and its hold is over
    session = team.mend(mend, "flaky.py")
    waits = [team.merge(shares)]
    team.until(lambda: f"change {shares}:" in team.use("queue"))
    waits.append(team.merge(mend))
    team.until(lambda: f"change {mend}:" in team.use("queue"))
    passer = team.merge(late)
    team.until(lambda: f"change {late}:" in team.use("queue"))
    session.kill()
    session.wait()
    last = ends([passer])[0]  # the end of the hold alone lets it look again, and what it moves lets the others
    time.sleep(2)  # enough to pass, were it let
    kept = team.landed()
    hold.unlink()
    said = ends([run, *waits])
    wrong = [name for name, right in {
        "a move by hand is checked after": by_hand[1] == 0 and behind[1] == 0 and "covers all" not in behind[0] and covered == before + 2,
        "one that waits at the turn passes": passed[1] == 0 and beside == [alone, free] and "shares one check" not in said[0][0],
        "a mend that asked later goes first": last[1] == 0 and kept == [alone, free, late] and [code for _, code in said] == [0, 0, 0] and team.landed() == [alone, free, late, checked, mend, shares]}.items() if not right]
    cases.step("passes-at-turn", not wrong, f"{wrong}: {by_hand} {behind} {before} {covered} | {passed} {beside} | {last} {kept} {said} {team.landed()}")


def older_code(team, cases):
    number = team.ready({"b.txt": "work\n"})
    team.move()
    run = team.merge(number)
    team.until(lambda: team.checks()[0] == 1)
    team.move({"old.txt": "landed by older code\n"})
    old = team.sandbox.git("rev-parse", "main").strip()
    said = ends([run])
    log = team.sandbox.git("rev-list", "main").split()
    cases.step("older-code", said[0][1] == 0 and team.checks() == (2, 1, 2) and old in log and team.landed() == [number], f"{said} {team.checks()} {team.landed()}")


def asked(team, cases):
    def board(*argv):
        done = team.sandbox.python(BOARD, *argv, claude=["--name", "part2-worker"])
        if done.returncode:
            raise RuntimeError(f"use-board.py {argv[0]}: {done.stdout}{done.stderr}")
        return done.stdout.strip()
    task, other = [board("file", "--title", title, "--body", replay_probe.write_text(team.work, "task.md", replay_probe.BODY)) for title in ("Probe the queue", "Probe a turn")]
    first, waiting = team.ready({"b.txt": "first\n"}, other), team.ready({"c.txt": "waiting\n"}, task)
    team.move()
    hold = team.work / "hold"
    hold.touch()
    runs = [team.merge(first)]
    team.until(lambda: team.checks()[0] == 1)
    runs.append(team.merge(waiting))
    team.until(lambda: f"change {waiting}" in team.use("queue"))
    question = board("comment", task, "--blocked", "which layout", "--asks", "owner", "--option", "ok: the first", "--option", "no: the second")
    hold.unlink()
    said = ends(runs)
    cases.step("asked", task.endswith("/1") and [code for _, code in said] == [0, 1] and question in said[1][0] and team.landed() == [first], f"{task} {question} | {said} {team.landed()}")


def together(team, cases):
    dead, slow, clash, good = team.ready({"b.txt": "dead\n"}), team.ready({"hang.txt": "hang\n"}), team.ready({"moved.txt": "clash\n"}), team.ready({"c.txt": "good\n"})
    team.move()
    hold = team.work / "hold"
    hold.touch()
    # time for the setup below on a loaded machine, though the stalled one passes the first after its own 20 seconds; only its check is to reach a limit
    killed_one = team.merge(dead, TEAMWORK_CHECK_SECONDS="120")
    team.until(lambda: team.checks()[0] == 1)
    runs = []
    for number in (slow, clash, good):
        runs.append(team.merge(number, TEAMWORK_CHECK_SECONDS="120" if number == good else "20"))
        team.until(lambda: number == clash or f"change {number}" in team.use("queue"))
    shown = team.use("queue")
    os.killpg(killed_one.pid, signal.SIGKILL)
    killed_one.wait()
    hold.unlink()
    (slowed, slow_code), (clashed, clash_code), (_, good_code) = said = ends(runs)
    first, checks = team.landed(), team.checks()[0]
    again = ends([team.merge(dead)])
    wrong = [name for name, right in {
        "each lands or its worker learns why": slow_code == clash_code == 1 and "check-merge.py" in slowed and "conflicts with main" in clashed and good_code == 0 and first == [good],
        "no check is lost to another landing": checks in (3, 4),  # the killed one's, the stalled one's with the fine one and alone, or alone at once where a slow start let it pass the killed one, and the fine one's
        "a killed merge frees its place": again[0][1] == 0 and team.landed() == [good, dead],
        "the order can be read": -1 < shown.find(f"change {dead}") < shown.find(f"change {slow}") < shown.find(f"change {good}")}.items() if not right]
    cases.step("together", not wrong, f"{wrong}: {shown} | {said} {first} {checks} | {again} {team.landed()}")


def shared(team, cases):
    plugins = {f"{name}/.claude-plugin/plugin.json": json.dumps({"name": name, "version": "1.0.0"}) for name in ("one", "two")}
    team.move({".github/plan-release.py": RELEASE, **plugins})
    head, one, clash, again, two = [team.ready(files) for files in ({"b.txt": "head\n"}, {"one/a.txt": "a\n"}, {"one/a.txt": "clash\n"}, {"one/b.txt": "b\n"}, {"two/a.txt": "a\n"})]
    team.move()
    runs = team.behind([head, one, clash, again, two])
    shown = team.use("queue")
    before = team.landed()
    moves = len(team.sandbox.git("reflog", "main").splitlines())
    (team.work / "hold").unlink()
    said = ends(runs)
    moved = len(team.sandbox.git("reflog", "main").splitlines()) - moves
    log = dict(reversed(line.split(" ", 1)) for line in team.sandbox.git("log", "--format=%H %s", "main").splitlines())
    commits = [log.get(f"Probe {number} (change {number})") for number in (one, again, two)]
    tags = [team.sandbox.git("rev-parse", f"refs/tags/{tag}", cwd=team.origin).strip() for tag in ("one-v1.0.1", "one-v1.0.2", "two-v1.0.1")]
    versions = [json.loads(team.sandbox.git("show", f"main:{name}/.claude-plugin/plugin.json"))["version"] for name in ("one", "two")]
    last = team.log.read_text().splitlines()[-1 - 1].split()[-1]
    wrong = [name for name, right in {
        "three land in the order asked": team.landed() == [*before, one, again, two] and [code for _, code in said] == [0, 0, 1, 0, 0],
        "each worker reads its own commit": [said[at][0].splitlines()[-1] for at in (1, 3, 4)] == commits,
        "the conflicting one waits its turn": "conflicts with main" in said[2][0],
        "one check, of the commit the base moves to": team.checks() == (2, 1, 2) and moved == 1 and last == commits[-1],
        "each has its version and tag": tags == commits and versions == ["1.0.2", "1.0.1"],
        "the queue shows who shares": f"one check shared with change {again}, {two}" in shown}.items() if not right]
    cases.step("shared", not wrong, f"{wrong}: {shown} | {said} {before} {team.landed()} {team.checks()} {moved} {tags} {commits} {versions}")


def shared_failure(team, cases):
    head, good, bad, last = team.ready({"a1.txt": "head\n"}), team.ready({"b.txt": "good\n"}), team.ready({"bad.txt": "bad\n"}), team.ready({"c.txt": "last\n"})
    joined, front, lead, next_one = team.ready({"f.txt": "joined\n"}), team.ready({"a2.txt": "front\n"}), team.ready({"d.txt": "lead\n"}), team.ready({"e.txt": "next\n"})
    team.move()
    hold = team.work / "hold"
    runs = team.behind([head, good, bad, last])
    runs.append(team.merge(joined))  # it asks while the check that will fail runs
    team.until(lambda: f"change {joined}:" in team.use("queue"))
    hold.unlink()
    said = ends(runs)
    first, checks = team.landed(), team.checks()
    runs = team.behind([front, lead, next_one])
    before = team.landed()
    os.killpg(runs[1].pid, signal.SIGKILL)
    runs[1].wait()
    after = team.landed()
    hold.unlink()
    late = ends([runs[0], runs[2]])
    again = ends([team.merge(lead)])
    wrong = [name for name, right in {
        "the one at fault alone is refused": [code for _, code in said] == [0, 0, 1, 0, 0] and first[1:] == [good, last, joined] and "bad beside moved" in said[2][0],
        "the shared refusal says why": "bad beside moved" in said[1][0].partition("do not land together")[2],
        "each is checked alone after the failure": checks == (6, 1, 6),
        "a killed merge lands nothing": before == after and before[-1] != lead,
        "those it checked land": late[1][1] == 0 and team.landed() == [*before, next_one, lead] and again[0][1] == 0}.items() if not right]
    cases.step("shared-failure", not wrong, f"{wrong}: {said} {first} {checks} | {before} {after} {late} {again} {team.landed()}")


def shared_push(team, cases):
    head, one, two = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("head", "one", "two")]
    team.move()
    runs = team.behind([head, one, two])
    hook = team.origin / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\nrm "$0"\necho "no room today" >&2\nexit 1\n')  # it refuses one push
    hook.chmod(0o755)
    (team.work / "hold").unlink()
    said = ends(runs)
    cases.step("shared-push", [code for _, code in said] == [0, 0, 0] and "no room today" in said[1][0].partition("do not land together")[2] and team.landed() == [head, one, two], f"{said} {team.landed()}")


def withdrawn(team, cases):
    head, first, stopped, returned, last = [team.ready({f"new{n}.txt": "new\n"}) for n in range(5)]
    team.move()
    runs = team.behind([head, first, stopped, returned, last])
    before = team.landed()
    os.killpg(runs[2].pid, signal.SIGKILL)
    runs[2].wait()
    team.use("verdict", "code-fault", "--change", returned, "--head", team.heads[returned], "--base", team.sandbox.git("rev-parse", "main").strip(), cwd=team.trees[returned])
    (team.work / "hold").unlink()
    said = ends([runs[1], runs[3], runs[4]])
    cases.step("withdrawn", [code for _, code in said] == [0, 1, 0] and team.landed() == [*before, first, last] and team.checks()[0] == 3, f"{said} {before} {team.landed()} {team.checks()}")


def left_out(team, cases):
    head, lead, twin, dirty, late = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("head", "lead", "twin", "dirty", "late")]
    front, bad, unhook = team.ready({"front.txt": "front\n"}), team.ready({"bad.txt": "bad\n"}), team.ready({".github/check-merge.py": None})
    team.move()
    hold = team.work / "hold"
    replay_probe.write_text(team.repository, "dirty.txt", "a person's\n")
    runs = team.behind([head, lead, twin, twin, dirty, late])
    replay_probe.write_text(team.repository, "late.txt", "a person's\n")
    hold.unlink()
    said = ends(runs)
    first = team.landed()
    entry = team.sandbox.change(int(twin))
    runs = team.behind([front, bad, unhook])
    hold.unlink()
    last = ends(runs)
    own = [line for one, _ in said[1:3] for line in one.splitlines() if "do not land together" not in line]  # that line names whichever change failed
    wrong = [name for name, right in {
        "a change lands once, with its own commit": first == [head, lead, twin] and said[2][0].splitlines()[-1] == said[3][0].splitlines()[-1] == entry["mergeOid"],
        "a file a person holds keeps out its change alone": f"shares one check with change {twin}, {late}\n" in said[1][0] and [code for _, code in said] == [0, 0, 0, 0, 1, 1],
        "each hears of its own file": "dirty.txt" in said[4][0] and "late.txt" in said[5][0] and not any(".txt" in line for line in own),
        "no change removes another's check": [code for _, code in last] == [0, 1, 0] and "bad beside moved" in last[1][0] and team.landed() == [*first, front, unhook]}.items() if not right]
    cases.step("left-out", not wrong, f"{wrong}: {said} {first} {entry} | {last} {team.landed()} {team.checks()}")


def base_fault(team, cases):
    both, old, later = team.ready({"own.txt": "own\n"}), team.ready({"b.txt": "b\n"}), team.ready({"c.txt": "c\n"})
    team.move({"sick.txt": "a fault of the base\n"})
    said = ends([team.merge(both)])
    said += ends([team.merge(old)])
    shown = team.use("queue")
    for code in "2", "1":  # a check that takes no runner names, and one that crashes
        team.move({"strict.txt": code})
        said += ends([team.merge(later)])
    wrong = [name for name, right in {
        "none lands": [code for _, code in said] == [1, 1, 1, 1] and not team.landed(),
        "each runner has its owner": "The base passes own.py" in said[0][0] and "The base fails sick.py too" in said[0][0],
        "a fault of the base alone": "The base fails sick.py too" in said[1][0] and "The base passes" not in said[1][0] and "Rebase onto" not in said[1][0] and "Rebase onto" in said[0][0],
        "an older check": all("Not known whether the base fails sick.py" in one for one, _ in said[2:]),
        "the queue shows it": f"the base fails sick.py, as the merge of change {old} found" in shown and "own.py" not in shown}.items() if not right]
    cases.step("base-fault", not wrong, f"{wrong}: {said} {shown} {team.landed()}")


def fault_owner(team, cases):
    case, loose, crash = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("more", "loose", "crash")]
    late = team.ready({"crash.txt": "late\n"})
    team.move({"sick.txt": "a fault of the base\n"})
    said = [ends([team.merge(number)])[0][0] for number in (case, loose, crash, late)]
    cases.step("fault-owner", "The base passes sick.py's tool.py: drop 1, so this change broke it" in said[0] and "also printed unreached loose.txt" in said[1] and "The base passes" not in said[1] and all("may fail here in a way of its own: it ends in RuntimeError: boom" in one for one in said[2:])
               and "may fail" not in said[0] + said[1]
               and all("Rebase onto" in one and "The base fails sick.py too" in one for one in said) and not team.landed(), said)


def fault_gone(team, cases):
    refused, plain = team.ready({"a1.txt": "a\n"}), team.ready({"mend.txt": "mend\n"})
    team.move({"sick.txt": "a fault of the base\n"})
    ends([team.merge(refused)])
    before = team.use("queue")
    landed = ends([team.merge(plain)])[0]
    after = team.use("queue")
    team.move({"mend.txt": None, "own.txt": "another fault\n"})
    mend = team.ready({"mend.txt": "again\n"})
    late = team.sandbox.python(LANDING, "mend", mend, "sick.py", claude=["--name", f"part{mend}-worker"])
    team.move()
    ends([team.merge(refused)])
    sessions = [team.mend(mend, "sick.py"), team.mend(mend, "own.py")]
    both = team.use("queue").count(f"change {mend} mends it")
    last = ends([team.merge(mend)])[0]
    left = team.use("queue")
    for session in sessions:
        session.kill()
        session.wait()
    cases.step("fault-gone", "the base fails sick.py" in before and landed[1] == 0 and "the base fails" not in after and late.returncode == 0 and both == 2 and last[1] == 0 and "the base fails" not in left,
               [before, landed, after, late.stderr, both, last, left])


def mend_first(team, cases):
    refused, one, two, mend, idle, last = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("refused", "one", "two", "mend", "idle", "last")]
    team.move({"sick.txt": "a fault of the base\n"})
    early = team.sandbox.python(LANDING, "mend", mend, "sick.py")
    first = ends([team.merge(refused)])
    other = team.sandbox.python(LANDING, "mend", mend, "own.py")
    stranger = team.sandbox.python(LANDING, "mend", mend, "sick.py", claude=["--name", "other-worker"])
    sessions = [team.mend(idle, "sick.py")]
    second = team.sandbox.python(LANDING, "mend", mend, "sick.py")
    runs = [team.merge(two)]
    team.until(lambda: f"change {two}:" in team.use("queue"))
    time.sleep(1.5)
    started, shown = team.checks()[0], team.use("queue")
    hold = team.work / "hold"
    hold.touch()
    team.use("abandon", idle, "another mends it", claude=["--name", f"part{idle}-worker"])
    team.until(lambda: team.checks()[0] > started)  # the first that waits goes on, and is refused for the fault
    sessions.append(team.mend(mend, "sick.py"))
    for number in (one, mend, last):
        runs.append(team.merge(number))
        team.until(lambda: f"change {number}:" in team.use("queue"))
    hold.unlink()
    after, *said = ends(runs)
    left = team.use("queue")
    for session in sessions:
        session.kill()
        session.wait()
    wrong = [name for name, right in {
        "only a fault the queue found": early.returncode == other.returncode == 1 and "found none" not in other.stderr and "it found sick.py" in other.stderr and "it found none" in early.stderr,
        "only by its worker": stranger.returncode == 1 and "mends nothing" in stranger.stderr,
        "one mend at a time": second.returncode == 1 and f"change {idle} already mends sick.py" in second.stderr,
        "the waiting ones hold": started == 2 and f"change {idle} mends it" in shown and f"change {two}: waiting" in shown,
        "they go on when it is abandoned": after[1] == 1 and f"holds until change {idle}" in after[0] and "The base fails sick.py too" in after[0],
        "the mend lands first and alone": [code for _, code in said] == [0, 0, 0] and "shares" not in said[1][0] and team.landed() == [mend, one, last],
        "the fault goes with it": "the base fails" not in left}.items() if not right]
    cases.step("mend-first", not wrong, f"{wrong}: {early.stderr} {first} {other.stderr} {second.stderr} {started} {shown} | {after} | {said} {team.landed()} {left}")


def mend_at_times(team, cases):
    refused, plain = team.ready({"flaky.py": "its own edit\n"}), team.ready({"b.txt": "b\n"})
    team.move({"flaky.txt": "fails in a whole check alone, as does its step\n"})
    mend = team.ready({"flaky.txt": None, "flaky.py": "mended\n"})
    said = ends([team.merge(refused)])[0]
    before = team.use("queue")
    denied = [team.sandbox.python(LANDING, "mend", number, "flaky.py", claude=["--name", f"part{number}-worker"]) for number in (refused, plain)]
    sessions = [team.mend(mend, "flaky.py"), team.mend(mend, "flaky.py step")]
    shown = team.use("queue")
    waits = team.merge(plain)
    team.until(lambda: f"change {plain}" in team.use("queue").split("mends it", 1)[-1])
    ended = ends([team.merge(mend), waits])
    for session in sessions:
        session.kill()
        session.wait()
    wrong = [name for name, right in {
        "the refusal names the mend": said[1] == 1 and "before anything is queued again" in said[0] and "use-landing.py mend <change> flaky.py" in said[0] and "flaky.py" not in before,
        "only another change that edits the runner mends it": all(one.returncode == 1 and "a change that edits it" in one.stderr for one in denied),
        "it lands first": f"the base may fail flaky.py, as the merge of change {refused}" in shown and [code for _, code in ended] == [0, 0] and team.landed() == [mend, plain]}.items() if not right]
    cases.step("mend-at-times", not wrong, f"{wrong}: {said} {before} {denied} {shown} {ended} {team.landed()}")


def mend_late(team, cases):
    refused, one, two, three, mend = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("refused", "one", "two", "three", "mend")]
    team.move({"sick.txt": "a fault of the base\n"})
    ends([team.merge(refused)])
    named, first = time.time(), team.mend(mend, "sick.py")
    begun = team.checks()[0]
    time.sleep(max(0, named + 6 - time.time()))
    session = team.mend(mend, "sick.py")
    time.sleep(1)  # until this second naming is written
    timed = ends([team.merge(one, TEAMWORK_MEND_SECONDS="6")])  # its time is over for this one alone
    first.kill()
    first.wait()
    waiting = team.merge(two)
    team.until(lambda: f"change {two}:" in team.use("queue"))
    time.sleep(1.5)
    held = team.checks()[0]
    hold = team.work / "hold"
    hold.touch()
    session.kill()
    session.wait()
    team.until(lambda: team.checks()[0] > held)  # the one that waits goes on
    shown = team.use("queue")
    runs = [waiting, team.merge(three)]
    team.until(lambda: f"change {three}:" in team.use("queue"))
    runs.append(team.merge(mend))
    team.until(lambda: f"change {mend}:" in team.use("queue"))
    hold.unlink()
    said = ends(runs)
    wrong = [name for name, right in {
        "a hold ends with its time": timed[0][1] == 1 and "holds until" not in timed[0][0] and "The base fails sick.py too" in timed[0][0] and held == begun + 2,
        "a hold ends with its session": f"holds until change {mend}" in said[0][0] and "no longer hold for it: the session that named it ended" in shown,
        "a late mend lands before those not begun": [code for _, code in said] == [1, 0, 0] and team.landed() == [mend, three]}.items() if not right]
    cases.step("mend-late", not wrong, f"{wrong}: {timed} {begun} {held} {shown} | {said} {team.landed()}")


def newer(team, cases):
    head, lead, twin = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("head", "lead", "twin")]
    team.move()
    runs = team.behind([head, lead, twin])
    team.commit(team.trees[twin], {"newer.txt": "newer\n"}, "more work")
    team.approve(twin)
    runs.append(team.merge(twin))
    team.until(lambda: team.use("queue").count(f"change {twin}:") == 2)
    (team.work / "hold").unlink()
    said = ends(runs)
    held = team.sandbox.git("ls-tree", "--name-only", "main").split()
    cases.step("newer", [code for _, code in said] == [0, 0, 0, 1] and f"change {twin} is closed" in said[3][0] and team.landed() == [head, lead, twin] and "newer.txt" not in held, f"{said} {team.landed()} {held}")


def untagged(team, cases):
    team.move({".github/plan-release.py": RELEASE, **{f"{name}/.claude-plugin/plugin.json": json.dumps({"name": name, "version": "1.0.0"}) for name in ("one", "two")}})
    head, lead, other = [team.ready({name: "work\n"}) for name in ("head.txt", "one/a.txt", "one/b.txt")]
    team.move()
    team.sandbox.git("remote", "remove", "origin")
    runs = team.behind([head, lead, other])
    lock = team.repository / ".git" / "index.lock"
    lock.touch()
    (team.work / "hold").unlink()
    first = ends(runs[:2])
    lock.unlink()  # while the other checks alone
    said = [*first, *ends(runs[2:]), *ends([team.merge(lead)])]
    tags = {tag: team.sandbox.git("rev-parse", f"refs/tags/{tag}").strip() for tag in team.sandbox.git("tag").split()}
    cases.step("untagged", [code for _, code in said] == [0, 1, 0, 0] and "before you retry" in said[1][0]
               and tags == {f"one-v1.0.{k}": team.sandbox.change(int(number))["mergeOid"] for k, number in ((1, other), (2, lead))}, f"{said} {tags} {team.checks()}")


def unmoved(team, cases):
    head, lead, other = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("head", "lead", "other")]
    team.move()
    runs = team.behind([head, lead, other])
    lock = team.repository / ".git" / "index.lock"
    lock.touch()  # as another git call in the base's checkout holds it
    (team.work / "hold").unlink()
    said = ends(runs)
    lock.unlink()
    pushed = team.sandbox.git("rev-parse", "refs/heads/main", cwd=team.origin).strip()
    cases.step("unmoved", [code for _, code in said] == [0, 1, 0] and "before you retry" in said[1][0] and said[2][0].splitlines()[-1] == pushed == team.sandbox.change(int(other))["mergeOid"]
               and team.checks() == (2, 1, 2), f"{said} {pushed} {team.checks()}")


def mended(team, cases):
    head, front, bad, mend = team.ready({"b.txt": "head\n"}), team.ready({"c.txt": "front\n"}), team.ready({"bad.txt": "bad\n"}), team.ready({"mend.txt": "mend\n"})
    team.move()
    hold = team.work / "hold"
    runs = team.behind([head, bad, mend])
    os.killpg(runs[2].pid, signal.SIGKILL)
    runs[2].wait()
    hold.unlink()
    alone, first = ends(runs[:2]), team.landed()
    runs = team.behind([front, bad, mend])
    hold.unlink()
    both = ends(runs)
    cases.step("mended", [code for _, code in alone] == [0, 1] and "bad beside moved" in alone[1][0] and first == [head] and [code for _, code in both] == [0, 0, 0]
               and team.landed() == [head, front, bad, mend] and team.checks() == (5, 1, 5), f"{alone} {first} | {both} {team.landed()} {team.checks()}")


def apart(team, cases):
    low = team.ready({"low.txt": "low\n"})
    up, filed = team.on(low, {"up.txt": "up\n"}, "up-worker")
    main, old = team.rev("main"), team.head(low)
    judged, early, first = team.judged(up, main), team.merged(up), team.merged(low)
    stale = team.merged(up)
    team.sandbox.git("rebase", "-q", "--onto", "main", old, cwd=team.trees[up])
    carried = team.sandbox.python(LANDING, "verdict", "--since", team.heads[up], "--change", up, cwd=team.trees[up]).stdout
    last = team.merged(up)
    amended = team.ready({"amended.txt": "one\n", "gone.txt": "gone\n"})
    old = team.head(amended)
    over, hidden = team.on(amended, {"over.txt": "over\n"}, "over-worker")
    team.sandbox.git("rm", "-q", "gone.txt", cwd=team.trees[amended])
    team.sandbox.git("commit", "-q", "--amend", "-m", "rewritten", cwd=team.trees[amended])
    main = team.rev("main")
    team.judged(over, main)
    kept = [team.merged(over)]
    team.judged(amended, main)
    kept += [team.merged(amended), team.merged(over)]
    team.sandbox.git("rebase", "-q", "--onto", "main", old, cwd=team.trees[over])
    again = team.sandbox.python(LANDING, "verdict", "--since", team.heads[over], "--change", over, cwd=team.trees[over]).stdout
    team.judged(over, team.rev("main"))
    kept.append(team.merged(over))
    files = sorted(path.name for path in team.repository.glob("*.txt"))
    named = team.ready({"named.txt": "named\n"})
    taker = team.ready({"taker.txt": "taker\n"})
    team.sandbox.git("rebase", "-q", f"part{named}-worker", cwd=team.trees[taker])  # after it was filed and approved
    team.use("abandon", named, "filed again", cwd=team.trees[named], claude=["--name", f"part{named}-worker"])
    team.count += 1
    refiled = str(team.count)
    team.trees[refiled] = team.trees[named]
    team.commit(team.trees[named], {"mend.txt": "mend\n"}, "mend")
    said = team.file(refiled, f"part{named}-worker")  # the taker, still open, had its commits later
    team.judged(refiled, team.rev("main"))
    ends_well = team.merged(refiled)
    waits = f"of change {low}, which has not landed"
    wrong = [name for name, right in {
        "one over an open change is filed and judged, and told": "changes/" in filed and waits in filed and judged[0] == 0 and waits in judged[1],
        "it lands only after that one": early[1] == 1 and waits in early[0] and first[1] == 0,
        "and only as its own work": stale[1] == 1 and f"of change {low}, which landed as" in stale[0],
        "its approval holds through that rebase": carried.startswith("merge") and last[1] == 0,
        "a rewritten head is known": f"of change {amended}, which has not landed" in hidden and [code for _, code in kept] == [1, 0, 1, 0],
        "what that one dropped stays gone": again.startswith("judge again") and files == ["a.txt", "amended.txt", "low.txt", "over.txt", "up.txt"],
        "one filed again keeps its commits": "refuses" not in said and ends_well[1] == 0}.items() if not right]
    cases.step("apart", not wrong, f"{wrong}: {filed} {judged} {early} {first} {stale} {carried} {last} {hidden} {kept} {again} {files} {said} {ends_well}")


def apart_way(team, cases):
    low = team.ready({"low.txt": "low\n"})
    over, _ = team.on(low, {"over.txt": "over\n"}, "over-worker")
    team.judged(over, team.rev("main"))
    said, code = team.merged(over)
    cases.step("apart-way", code == 1 and "by `git rebase --onto main <the last commit below your first>`" in said, said)


def apart_free(team, cases):
    done, other, trial = [team.ready({f"{name}.txt": f"{name}\n"}) for name in ("done", "other", "trial")]
    main, alone, tree = team.rev("main"), team.head(trial), team.trees[trial]
    team.sandbox.git("merge", "-q", "--no-edit", f"part{other}-worker", cwd=tree)
    tried = team.judged(trial, main)
    team.sandbox.git("reset", "-q", "--hard", alone, cwd=tree)
    team.judged(trial, main)
    free = [team.merged(done), team.merged(trial)]
    team.sandbox.git("reset", "-q", "--hard", f"part{other}-worker", cwd=team.trees[done])
    over, _ = team.on(other, {"over.txt": "over\n"}, "over-worker")
    team.judged(over, main)
    free.append(team.merged(other))
    gone = team.ready({"gone.txt": "gone\n"})
    heir, told = team.on(gone, {"heir.txt": "heir\n"}, "heir-worker")
    team.judged(heir, main)
    early = team.merged(heir)
    team.use("abandon", gone, "swapped", cwd=team.trees[gone], claude=["--name", f"part{gone}-worker"])
    free.append(team.merged(heir))
    wrong = f"of change {gone}, which has not landed"
    cases.step("apart-free", f"of change {other}, which has not landed" in tried[1] and wrong in told and wrong in early[0] and early[1] == 1 and [code for _, code in free] == [0] * 4, f"{tried} {told} {early} {free}")


def apart_heads(team, cases):
    filed = lambda number, name: team.on(number, {f"{name}.txt": f"{name}\n"}, f"part{team.count + 1}-worker")
    low = team.ready({"low.txt": "low\n", "gone.txt": "gone\n"})
    main = team.rev("main")
    team.sandbox.git("rm", "-q", "gone.txt", cwd=team.trees[low])
    team.sandbox.git("commit", "-q", "-m", "drop it", cwd=team.trees[low])
    team.judged(low, main)
    mid, _ = filed(low, "mid")
    top, _ = filed(mid, "top")
    newest = team.judged(top, main)[1]
    landed = team.merged(low)
    order = team.judged(top, team.rev("main"))[1]
    team.sandbox.git("rebase", "-q", "--onto", "main", team.heads[low], cwd=team.trees[mid])
    team.judged(mid, team.rev("main"))
    middle = team.merged(mid)
    both = team.merged(top)[0]
    under = team.ready({"under.txt": "under\n"})
    upper, _ = filed(under, "upper")
    team.sandbox.git("merge", "-q", "--ff-only", f"part{upper}-worker", cwd=team.trees[under])
    team.judged(under, team.rev("main"))
    taken = team.merged(under)
    base = team.ready({"base.txt": "one\n"})
    team.sandbox.git("commit", "-q", "--amend", "-m", "amended", cwd=team.trees[base])
    team.judged(base, team.rev("main"))
    amended = filed(base, "amended")[1]
    team.commit(team.trees[base], {"later.txt": "later\n"}, "a tip no record holds yet")
    team.count += 1
    empty = str(team.count)
    team.trees[empty] = pathlib.Path(team.use("add", f"part{empty}-worker", f"part{base}-worker").strip())
    told = team.file(empty, f"part{empty}-worker")
    again = team.sandbox.python(LANDING, "change", f"part{empty}-worker", "Probe again", team.work / "body.md", cwd=team.trees[empty]).stderr
    team.count += 1
    bare = str(team.count)
    team.trees[bare] = pathlib.Path(team.use("add", f"part{bare}-worker", "main").strip())
    team.file(bare, f"part{bare}-worker")  # filed at a commit of the base, which every branch holds
    team.judged(base, team.rev("main"))
    free = team.merged(base)
    retaken = retaken_branch = team.ready({"retaken.txt": "retaken\n"})
    taker = team.ready({"taker.txt": "taker\n"})
    team.sandbox.git("reset", "-q", "--hard", f"part{retaken}-worker", cwd=team.trees[taker])
    team.judged(taker, team.rev("main"))
    team.use("abandon", retaken, "filed again", cwd=team.trees[retaken], claude=["--name", f"part{retaken}-worker"])
    replay_probe.write_text(team.trees[retaken], "mended.txt", "mended\n")
    team.sandbox.git("add", "-A", cwd=team.trees[retaken])
    team.sandbox.git("commit", "-qm", "mend before it is filed again", cwd=team.trees[retaken])
    team.count += 1
    team.trees[str(team.count)] = team.trees[retaken]
    retaken = str(team.count)
    team.file(retaken, f"part{retaken_branch}-worker")
    stays = team.merged(taker)
    branch = f"part{retaken_branch}-worker"
    team.sandbox.git("reset", "-q", "--hard", "main", cwd=team.trees[retaken])
    team.commit(team.trees[retaken], {"other.txt": "other\n"}, "other work on the branch")
    team.use("abandon", retaken, "its work went on elsewhere", cwd=team.trees[retaken], claude=["--name", branch])
    team.count += 1
    team.trees[str(team.count)] = team.trees[retaken]
    team.file(str(team.count), branch)
    given = team.merged(taker)
    team.commit(team.trees[bare], {"bare.txt": "bare\n"}, "bare")
    team.use("abandon", bare, "filed again", cwd=team.trees[bare], claude=["--name", f"part{bare}-worker"])
    team.count += 1
    unjudged = str(team.count)
    team.trees[unjudged] = team.trees[bare]
    team.file(unjudged, f"part{bare}-worker")
    team.count += 1
    over = str(team.count)
    team.trees[over] = pathlib.Path(team.use("add", f"part{over}-worker", f"part{bare}-worker").strip())
    team.commit(team.trees[over], {"over.txt": "over\n"}, "over")
    alone = team.file(over, f"part{over}-worker")
    team.commit(team.trees[base], {"next.txt": "next\n"}, "goes on where it landed")
    team.count += 1
    onward = str(team.count)
    team.trees[onward] = team.trees[base]
    kept = team.file(onward, f"part{base}-worker")
    wrong = [name for name, right in {
        "each change it holds a head of is named": all(f"of change {one}, which has not landed" in newest for one in (low, mid)) and landed[1] == 0 and f"of change {low}, which landed as" in order and f"once change {mid} landed" in order,
        "and still once each landed": middle[1] == 0 and all(f"of change {one}, which landed as" in both for one in (low, mid)) and "once" not in both,
        "one that takes the head of the one on top is refused": taken[1] == 1 and f"of change {upper}, which has not landed" in taken[0],
        "a head only filed counts": f"of change {unjudged}, which has not landed" in alone,
        "a head only judged counts": f"of change {base}, which has not landed" in amended,
        "one filed before its first commit waits, the one below does not": f"of change {base}, which has not landed" in told and free[1] == 0,
        "one filed again on its branch, with a commit more, keeps its head": stays[1] == 1 and f"of change {retaken}, which has not landed" in stays[0],
        "a branch filed again without the head gives it up": given[1] == 0,
        "a new text is told too": f"of change {base}, which has not landed" in again,
        "a branch that goes on where it landed holds its landed head": f"of change {base}, which landed as" in kept}.items() if not right]
    cases.step("apart-heads", not wrong, f"{wrong}: {newest} {landed} {order} {middle} {both} {taken} {amended} {alone} {told} {again} {free} {stays} {given} {kept}")


def apart_unlogged(team, cases):
    team.move({"list.txt": "1\n2\n3\n4\n5\n6\n"})
    plain, other = team.ready({"list.txt": "1\n2\nplain\n4\n5\n6\n"}), team.ready({"other.txt": "other\n"})
    main, tree = team.rev("main"), team.trees[plain]
    over, _ = team.on(other, {"over.txt": "over\n"}, "over-worker")
    fast = team.ready({"fast.txt": "fast\n"})
    team.sandbox.git("reset", "-q", "--hard", "main", cwd=team.trees[fast])
    team.sandbox.git("cherry-pick", "--ff", team.head(other), cwd=team.trees[fast])
    team.commit(team.trees[fast], {"fast.txt": "fast\n"}, "fast")
    team.sandbox.git("config", "core.logAllRefUpdates", "false")
    shutil.rmtree(team.repository / ".git/logs/refs/heads")
    team.sandbox.git("commit", "-q", "--amend", "-m", "amended", cwd=team.trees[other])
    team.commit(tree, {"extra.txt": "extra\n"}, "extra")
    team.sandbox.git("revert", "--no-edit", "HEAD", cwd=tree)
    team.commit(tree, {"fixed.txt": "one\n"}, "fixed")
    team.commit(tree, {"fixed.txt": "two\n"}, "fixup! fixed")
    team.sandbox.git("-c", "sequence.editor=true", "rebase", "-q", "-i", "--autosquash", "main", cwd=tree)
    team.sandbox.git("commit", "-q", "--amend", "-m", "reworded", cwd=tree)
    team.move({"beside.txt": "beside\n"})
    team.sandbox.git("pull", "-q", "--no-rebase", "--no-edit", ".", "main", cwd=tree)
    main = team.rev("main")
    for number in plain, over, fast:
        team.judged(number, main)
    said = [team.merged(number) for number in (over, fast, plain)]
    cases.step("apart-unlogged", [code for _, code in said] == [1, 1, 0] and all(f"of change {other}, which has not landed" in text for text, _ in said[:2]), said)


def early_word(team, cases):
    front, clashing, plain, stale = [team.ready(files) for files in ({"a.txt": "front\n"}, {"a.txt": "clashing\n"}, {"c.txt": "plain\n"}, {"s.txt": "stale\n"})]
    team.move()
    hold = team.work / "hold"
    hold.touch()
    runs = {front: team.merge(front, claude=["--name", f"part{front}-worker"])}
    team.until(lambda: team.checks()[0] == 1)
    for number in clashing, plain, stale:
        runs[number] = team.merge(number, claude=["--name", f"part{number}-worker"])
        team.until(lambda: f"change {number} by" in team.use("queue"))
    agents = [replay_probe.agent("lead-manager", 1)] + [replay_probe.agent(f"part{number}-worker", int(number) + 1) for number in runs]
    team.sandbox.herdr(agents)
    heard = {number: team.sandbox.python(LANDING.parents[3] / "monitors" / "print-team-gaps.py", "--polls", 1, pane=f"w1:p{int(number) + 1}", TEAMWORK_MONITOR_POLL="0.1").stdout
             for number in (clashing, plain)}
    shown = team.use("queue")
    team.move({"s.txt": "main\n"})
    moved = team.use("queue")
    hold.unlink()
    first, old, other, late = ends(runs.values())
    tree = team.trees[clashing]
    replay_probe.sh("git", "rebase", "-q", "main", cwd=tree, environment=team.sandbox.environment, check=False)
    replay_probe.write_text(tree, "a.txt", "front and clashing\n")
    team.sandbox.git("add", "a.txt", cwd=tree)
    team.sandbox.git("-c", "core.editor=true", "rebase", "--continue", cwd=tree)
    team.approve(clashing)
    last = ends([team.merge(clashing)])[0]
    word = f"rebase #{clashing}: its merge waits and conflicts with change {front} in a.txt"
    wrong = [name for name, right in {
        "its monitor tells it": word in heard[clashing] and "conflicts" not in heard[plain],
        "its merge and the queue tell it": word in old[0] and "conflicts" not in other[0] and shown.count(f"conflicts with change {front} in a.txt") == 1,
        "one the base alone now refuses is told": "conflicts with" not in shown.split(f"change {stale} by")[1] and "\n  conflicts with the base\n" in moved.split(f"change {stale} by")[1] + "\n" and late[1] == 1,
        "rebased then, it lands": first[1] == other[1] == last[1] == 0 and set(team.landed()) == {front, clashing, plain}
        and (team.repository / "a.txt").read_text() == "front and clashing\n"}.items() if not right]
    cases.step("early-word", not wrong, f"{wrong}: {heard} {shown} {moved} {first} {old} {other} {late} {last} {team.landed()}")


def early_order(team, cases):
    front, one, two, both = [team.ready(files) for files in ({"f.txt": "front\n"}, {"one.txt": "one\n"}, {"two.txt": "two\n", "bare.txt": "two\n"}, {"one.txt": "both\n", "two.txt": "both\n", "both.txt": "both\n"})]
    after, bare = team.ready({"both.txt": "after\n"}), team.ready({"bare.txt": "bare\n"})
    hook = (team.repository / ".github" / "check-merge.py").read_text()
    top = team.ready({"top.txt": "top\n", ".github/check-merge.py": hook + "# changed\n"})  # one that changes the check shares none
    late = team.ready({"top.txt": "late\n"})
    team.move()
    hold = team.work / "hold"
    hold.touch()
    runs = {front: team.merge(front, claude=["--name", f"part{front}-worker"])}
    team.until(lambda: team.checks()[0] == 1)
    for number in bare, one, two, both, after, top, late:
        runs[number] = team.merge(number, claude=["--name", f"part{number}-worker"])
        team.until(lambda: f"change {number} by" in team.use("queue"))
    team.sandbox.git("update-ref", "-d", f"refs/heads/part{bare}-worker")
    shown = {block.split()[0]: block for block in team.use("queue").removeprefix("change ").split("\nchange ") if " by part" in block}
    team.sandbox.herdr([replay_probe.agent("lead-manager", 1), replay_probe.agent(f"part{both}-worker", 2)])
    heard = team.sandbox.python(LANDING.parents[3] / "monitors" / "print-team-gaps.py", "--polls", 1, pane="w1:p2", TEAMWORK_MONITOR_POLL="0.1").stdout
    hold.unlink()
    codes = dict(zip(runs, [code for _, code in ends(runs.values())]))
    listed = team.use("queue")
    wrong = [name for name, right in {
        "two ahead are waited for": f"holds change {one} and change {two}; once change {two} landed" in heard,
        "one refused itself is no conflict": "conflicts" not in shown[after] and codes[after] == 0,
        "one that shares no check counts": "conflicts" not in shown[top] and f"conflicts with change {top} in top.txt" in shown[late],
        "none passes one ahead": codes[top] == 0 and codes[late] == 1,
        "a lost branch stops no other": "conflicts" not in shown[two] and codes[bare] == 1 and codes[one] == codes[two] == codes[front] == 0}.items() if not right]
    cases.step("early-order", not wrong, f"{wrong}: {codes} {shown} {heard} {listed} {team.landed()}")


def early_hidden(team, cases):
    lines, plugin = "".join(f"line{n}\n" for n in range(9)), "one/.claude-plugin/plugin.json"
    manifest = '{\n  "name": "one",\n  "version": "1.0.0",\n  "license": "A"\n}\n'
    team.commit(team.repository, {"lib.txt": lines, plugin: manifest, ".github/plan-release.py": RELEASE, "d/a.txt": "a file\n", "d/b.txt": "another file\n"}, "more base")
    team.sandbox.git("push", "-q", "origin", "main")
    front = team.ready({"lib.txt": lines.replace("line5", "front"), "name": "a file\n", "box/x.txt": "in a folder\n", "one/x.txt": "x\n", "d/a.txt": None, "e/a.txt": "a file\n"})
    mate = team.ready({"d/b.txt": None, "e/b.txt": "another file\n"})  # which leaves no file in the folder the one ahead began to rename
    behind = [team.ready(files) for files in ({"lib.txt": None, "util.txt": lines.replace("line5", "behind")}, {"name/x.txt": "in a folder\n"}, {"box": "a file\n"}, {plugin: manifest.replace('"A"', '"B"')})]
    joint, plain = team.ready({"d/new.txt": "new\n"}), team.ready({"plain.txt": "plain\n"})
    team.move()
    hold = team.work / "hold"
    hold.touch()
    runs = {front: team.merge(front, claude=["--name", f"part{front}-worker"])}
    team.until(lambda: team.checks()[0] == 1)
    for number in mate, *behind, joint, plain:
        runs[number] = team.merge(number, claude=["--name", f"part{number}-worker"])
        team.until(lambda: f"change {number} by" in team.use("queue"))
    shown = {block.split()[0]: block for block in team.use("queue").removeprefix("change ").split("\nchange ")}
    hold.unlink()
    said = dict(zip(runs, ends(runs.values())))
    wrong = [name for name, right in {
        "a rename, a folder and a released line are told": all(
            f"conflicts with change {front} in {file}, which" in shown[one] and f"conflicts with change {front} in {file}, " in said[one][0] and said[one][1] == 1 for one, file in zip(behind, ("util.txt", "name", "box", plugin))),
        "two that only together conflict are both named": f"conflicts with change {front} and change {mate}, which" in shown[joint] and said[joint][1] == 1,
        "one with no conflict is not": "conflicts" not in shown[plain] + said[plain][0] and said[plain][1] == said[front][1] == said[mate][1] == 0}.items() if not right]
    cases.step("early-hidden", not wrong, f"{wrong}: {shown} {said}")


def early_mend(team, cases):
    refused, front, plain, mend = [team.ready(files) for files in ({"r.txt": "r\n"}, {"f.txt": "f\n"}, {"a.txt": "plain\n"}, {"a.txt": "mend\n"})]
    team.move({"sick.txt": "a fault of the base\n"})
    ends([team.merge(refused)])
    hold = team.work / "hold"
    hold.touch()
    started = team.checks()[0]
    runs = [team.merge(front)]
    team.until(lambda: team.checks()[0] > started)
    runs.append(team.merge(plain, claude=["--name", f"part{plain}-worker"]))
    team.until(lambda: f"change {plain} by" in team.use("queue"))
    session = team.mend(mend, "sick.py")
    runs.append(team.merge(mend, claude=["--name", f"part{mend}-worker"]))
    team.until(lambda: f"change {mend} by" in team.use("queue"))
    shown = {block.split()[0]: block for block in team.use("queue").split("\nchange ") if " by part" in block}
    os.set_blocking(runs[1].stdout.fileno(), False)
    heard = []

    def told():
        with contextlib.suppress(BlockingIOError):
            heard.append(os.read(runs[1].stdout.fileno(), 65536).decode())
        return f"conflicts with change {mend} in a.txt" in "".join(heard)
    with contextlib.suppress(RuntimeError):
        team.until(told)
    for run in runs:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(run.pid, signal.SIGKILL)
        run.wait()
    session.kill()
    session.wait()
    cases.step("early-mend", "conflicts" not in shown[mend] and f"conflicts with change {mend} in a.txt" in shown[plain] and told(), f"{shown} {heard}")


CASES = {"apart": apart, "apart-way": apart_way, "apart-free": apart_free, "apart-heads": apart_heads, "apart-unlogged": apart_unlogged, "crash-line": crash_line, "early-word": early_word, "early-hidden": early_hidden, "early-order": early_order, "early-mend": early_mend, "base-fault": base_fault, "fault-owner": fault_owner, "fault-gone": fault_gone, "mend-first": mend_first, "mend-at-times": mend_at_times, "mend-late": mend_late, "newer": newer, "untagged": untagged, "left-out": left_out, "unmoved": unmoved, "mended": mended, "shared": shared, "shared-failure": shared_failure, "shared-push": shared_push, "withdrawn": withdrawn, "asked": asked, "together": together, "turns": turns, "order": order, "conflict": conflict, "killed": killed, "stalled": stalled, "frozen": frozen, "held-up": held_up, "merged-base": merged_base, "older-code": older_code, "unchecked-tree": unchecked_tree, "repository-decides": repository_decides, "checked-behind": checked_behind, "crossed": crossed, "passes-by": passes_by, "passes-at-turn": passes_at_turn}


if __name__ == "__main__":
    sys.exit(replay_probe.run_case(__doc__, CASES, "landing-queue-", Team))
