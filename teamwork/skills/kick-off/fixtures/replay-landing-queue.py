#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Merge approved changes at the same time by use-landing.py in a scratch repository with a bare `origin` and a slow stand-in whole check, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS` or `FAIL`; exit 1 on any fail. The check logs its start and end, so a check lost to another landing or run beside another shows.

usage: replay-landing-queue.py [--case <name>]   (no argument: every one in turn)
- together: of four merges, one is killed in its turn, one stalls, one conflicts with the base and one is fine; the fine one lands, the stalled and the
  conflicting one say why not, no other check runs, `queue` shows the order, and the killed one lands when merged again
- asked: a merge that waits is refused at its turn when its task meanwhile asked the owner a question, naming it
- turns: four merges started at once, on a base that moved, all land, one check each and no two at once, so none is lost to another landing
- order: while one merges and two wait, `use-landing.py queue` prints the three changes in the order they land, and none once all have landed, and each that waits says after which
- conflict: of three merges started at once, the one that conflicts with what landed before it exits 1 naming the conflict and runs no check, and the others land; one that
  conflicts with the base already is told so while another still checks
- killed: a merge killed while its check runs frees its place: the next one lands, and the killed change lands when merged again
- stalled: a merge whose check runs past the limit exits 1 naming it, and the next one lands
- frozen: a merge stopped by a signal past the limit is passed by the next one, and once it goes on it lands nothing over what landed
- merged-base: a head that merged the moved base in, with an approval for the merge, still has the whole check run on it, and a failing check refuses it
- older-code: a push to `origin` and the base by code that knows no queue, while a merge has the turn, refuses that merge, which lands when merged again, and loses no commit"""
import os
import pathlib
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

LANDING = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "use-landing.py"
BOARD = LANDING.with_name("use-board.py")
CHECK = """import os, pathlib, sys, time
log = open({log!r}, "a", buffering=1)
log.write("start %d\\n" % os.getpid())
time.sleep(60 if pathlib.Path("hang.txt").exists() else 1.5)
while pathlib.Path({log!r}).with_name("hold").exists():
    time.sleep(0.1)
bad = pathlib.Path("bad.txt").exists() and pathlib.Path("moved.txt").exists()
log.write("end %d\\n" % os.getpid())
sys.exit("bad beside moved" if bad else 0)
"""
LIMIT = "6"  # seconds a turn may take in a case that outlasts it


class Team:
    def __init__(self, work):
        self.work, self.log = work, work / "checks.log"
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

    def move(self, files=None):
        self.commit(self.repository, files or {"moved.txt": "moved\n"}, "main moves")
        self.sandbox.git("push", "-q", "origin", "main")

    def merge(self, number, **variables):
        """The merge of change NUMBER, started and not waited for, in a process group of its own."""
        argv = replay_probe.as_claude([LANDING, "merge", number, self.heads[number]], [], self.work / "stand-in")
        return replay_probe.Group(argv, cwd=self.trees[number], env={**self.sandbox.environment, **variables}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def checks(self):
        """(checks started, the most that ran at once, checks ended)."""
        now = most = ended = started = 0
        for line in self.log.read_text().splitlines():
            now += 1 if line.startswith("start") else -1
            started, ended, most = started + line.startswith("start"), ended + line.startswith("end"), max(most, now)
        return started, most, ended

    def until(self, done, seconds=20):
        end = time.time() + seconds
        while time.time() < end and not done():
            time.sleep(0.05)
        return done()

    def landed(self):
        """The numbers of the changes on `origin`'s main, first landed first, when the local main is the same commit."""
        same = self.sandbox.git("rev-parse", "main") == self.sandbox.git("rev-parse", "refs/heads/main", cwd=self.origin)
        subjects = self.sandbox.git("log", "--reverse", "--format=%s", "main").splitlines()
        return [subject.split()[1] for subject in subjects if subject.startswith("Probe ")] if same else ["local main is not origin's"]


def ends(runs, timeout=60):
    """The last words and exit code of each of RUNS, all killed when one outlasts TIMEOUT."""
    try:
        return [(run.communicate(timeout=timeout)[0].strip()[-300:], run.returncode) for run in runs]
    except subprocess.TimeoutExpired:
        for run in runs:
            run.kill()
        raise


def turns(team, cases):
    numbers = [team.ready({f"new{n}.txt": "new\n"}) for n in range(4)]
    team.move()
    said = ends([team.merge(number) for number in numbers])
    cases.step("turns", all(code == 0 for _, code in said) and sorted(team.landed()) == numbers and team.checks() == (4, 1, 4), f"{said} {team.landed()} {team.checks()}")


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
    said = ends([run, team.merge(next_one, TEAMWORK_CHECK_SECONDS=LIMIT)], 45)
    cases.step("stalled", said[0][1] == 1 and "check-merge.py" in said[0][0] and said[1][1] == 0 and team.landed() == [next_one], f"{said} {team.landed()}")


def frozen(team, cases):
    stopped, next_one = team.ready({"b.txt": "stopped\n"}), team.ready({"c.txt": "next\n"})
    team.move()
    run = team.merge(stopped, TEAMWORK_CHECK_SECONDS=LIMIT)
    team.until(lambda: team.checks()[0] == 1)
    os.killpg(run.pid, signal.SIGSTOP)
    try:
        said = ends([team.merge(next_one, TEAMWORK_CHECK_SECONDS=LIMIT)], 45)
        alone = team.landed()
    finally:
        os.killpg(run.pid, signal.SIGCONT)
    late = ends([run], 45)
    cases.step("frozen", said[0][1] == 0 and alone == [next_one] and late[0][1] == 1 and team.landed() == [next_one], f"{said} {alone} | {late} {team.landed()}")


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


def older_code(team, cases):
    number = team.ready({"b.txt": "work\n"})
    team.move()
    run = team.merge(number)
    team.until(lambda: team.checks()[0] == 1)
    team.move({"old.txt": "landed by older code\n"})
    old = team.sandbox.git("rev-parse", "main").strip()
    said = ends([run])
    again = ends([team.merge(number)]) if said[0][1] else said
    log = team.sandbox.git("rev-list", "main").split()
    cases.step("older-code", "moved while the merge was checked" in said[0][0] and again[0][1] == 0 and old in log and team.landed() == [number], f"{said} | {again} {team.landed()}")


def asked(team, cases):
    def board(*argv):
        done = team.sandbox.python(BOARD, *argv, claude=["--name", "part2-worker"])
        if done.returncode:
            raise RuntimeError(f"use-board.py {argv[0]}: {done.stdout}{done.stderr}")
        return done.stdout.strip()
    task = board("file", "--title", "Probe the queue", "--body", replay_probe.write_text(team.work, "task.md", replay_probe.BODY))
    first, waiting = team.ready({"b.txt": "first\n"}, task), team.ready({"c.txt": "waiting\n"}, task)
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
    killed_one = team.merge(dead, TEAMWORK_CHECK_SECONDS=LIMIT)
    team.until(lambda: team.checks()[0] == 1)
    runs = []
    for number in (slow, clash, good):
        runs.append(team.merge(number, TEAMWORK_CHECK_SECONDS="60" if number == good else LIMIT))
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
        "no check is lost to another landing": checks == 3,
        "a killed merge frees its place": again[0][1] == 0 and team.landed() == [good, dead],
        "the order can be read": -1 < shown.find(f"change {dead}") < shown.find(f"change {slow}") < shown.find(f"change {good}")}.items() if not right]
    cases.step("together", not wrong, f"{wrong}: {shown} | {said} {first} {checks} | {again} {team.landed()}")


CASES = {"asked": asked, "together": together, "turns": turns, "order": order, "conflict": conflict, "killed": killed, "stalled": stalled, "frozen": frozen, "merged-base": merged_base, "older-code": older_code}


def main(args):
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    if len(args) != 2 or args[0] != "--case" or args[1] not in CASES:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args) if args[0] != "--case" else "--case: wants a name of " + ", ".join(CASES) if len(args) <= 2 else replay_probe.misfit(args[2:]))
    cases = replay_probe.Cases()
    with replay_probe.scratch("landing-queue-") as work:
        try:
            CASES[args[1]](Team(work), cases)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            cases.step(args[1], False, str(e)[-400:])
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
