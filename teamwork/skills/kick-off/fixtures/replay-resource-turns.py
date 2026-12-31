#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay `use-landing.py turn` on scratch repositories that share one Claude config, each run by a session of the fake herdr, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS resource turns` or `FAIL resource turns`; exit 1 on any failure:
- `line`: three sessions at one resource, the third from another repository, run in the order they asked and never two at once (`order`), and each run ends with its
  command's own exit code (`exit`); a session at another resource, and one at the `repo:` resource of the same name in the other repository, run beside the first (`beside`);
  a turn that asked for the machine alone overlaps none, and none passes it (`alone`); `queue` prints the lines from either repository, and `take-turn` alone from none, a command by its name without arguments (`queue`); a command inside a
  turn that asks for another is refused, as is one for the like-named `repo:` resource of another repository, and one that asks for its own runs (`nested`);
  a command that is not there exits 127 in a turn and in one inside it, and a script with no `#!` line runs in both (`missing`); a resource's name opens with no dot, and a flag after `--` is the command's (`words`);
- `lost`: the turn of a holder killed, and of one asked to stop, goes to the next, the stopped one's command ended with it (`lost`), also when the signal lands as
  the command starts and comes a second time, to the whole group, while the first is answered (`twice`), or is a Ctrl-C, which a caller may have
  ignored, or reaches only a turn taken inside another (`signals`);
  a turn that SIGKILL parted from its command keeps its place until the command ends too (`parted`), as does one asked to stop
  while `ps` fails, so that it cannot tell what to end (`unread`), but one whose command ended keeps none for a server it left behind (`server`), also when the
  holder then ends by an error, as a merge its check refused (`refused`); a holder past the limit is named to
  the manager by one line and still runs, and one of another team is not (`overlong`);
- `limit`: a command past the turn's limit is stopped with exit 124, marked in the log, and the next one runs (`stopped`), a turn whose process is frozen is passed (`frozen`),
  and one that runs two commands keeps its place between them (`between`), but once passed runs no other (`passed`), nor
  after it was idle past its limit (`idle`);
- `light-named`: the line that tells a wait names `--light` where that way is open, so not to a turn asked alone, at another resource or behind a lone one;
- `cost`: a command `take-turn` starts from another repository runs at nice 10, and the log keeps its resource, repository, program name, the seconds it waited, ran and used, the load, its exit code, the tree it ran on and a hash of its arguments, but none of them, and the line that tells its wait names `--light`;
  a command finds the Python and the VIRTUAL_ENV its caller had, with one active and with none (`caller`);
- `merge`: the check of a merge waits for a whole check of another repository, saying whose, `queue` showing it as waiting meanwhile, runs in a turn of its own at nice 10, which outlasts
  the check's own limit, takes in a merge that asked meanwhile, and is logged (`waits`), and no merge behind passes it while it waits (`unpassed`); a merge started
  inside a turn is refused (`inside`); one asked to stop ends its check with it, and the next turn runs (`ended`);
  one killed by SIGKILL keeps the turn until its check ends (`kept`), and the check's line in the log names every change it was for (`named`);
- `light-beside`: while a merge's check holds `machine`, a light one of another session starts at once at nice 19 and is logged as light (`beside`), a second of one session waits until its first ended (`one-each`) or
  that turn did (`turn-ended`), a fifth waits for a place (`fifth`), one whose turn was killed keeps its place until its command ends (`killed`); none starts beside a command with `--alone`, nor that beside a light one (`quiet`), and those that wait for it hold no place that a runner needs (`no-place-idle`);
  the check's line in the log names its change (`logged`); of many sessions one waits for its own place alone and keeps no other behind it, and no two take the last place as the check ends (`crowd`);
  a run where the system tells no process takes a place too, and one past its limit goes to the next (`past-limit`);
  a light command at another resource, or alone, is refused, as is a turn at another resource inside one, while one at the machine runs (`words`); `take-turn --help` says what light means (`help`);
- `path`: the sandbox's stand-ins win over the real `uv`'s folder, `uv` being the link to the real one, and a stand-in written over that link replaces it rather than writing through it (`path`).
- `sweep`: a second sweep of a repository, from a clone of it too, says whose sweep goes before it and starts no check before that one ended (`one-each`); meanwhile a turn at the
  machine and a sweep of another repository run (`beside`), as does a sweep inside a turn (`inside`); a sweep renews its turn at each check, so none passes it (`renewed`), and its wait is
  logged (`logged`), shown by `progress` (`shown`), and a commit made meanwhile is not swept (`head`).

usage: replay-resource-turns.py [--case <name>]"""
import contextlib
import json
import os
import pathlib
import re
import shlex
import signal
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_LANDING = ROOT / "skills" / "kick-off" / "scripts" / "use-landing.py"
TAKE_TURN = ROOT / "bin" / "take-turn"
RUN_CRITERIA = ROOT / "skills" / "kick-off" / "scripts" / "run-criteria.py"
NAMES = ("w-manager", "a-worker", "b-worker", "c-worker", "d-worker", "e-worker", "f-worker", "z-worker")
WAIT = 120  # seconds a step may take before the case fails
# a command that notes when it began and ended, and ends once its release file is there
COMMAND = 'echo "$0 start" >> "$1"; until [ -e "$2" ]; do sleep 0.1; done; echo "$0 end" >> "$1"; exit "$3"'


def workspace(name):
    return "w2" if name == "z-worker" else "w1"  # one session of another team


class Turns:
    """Two repositories, `here` and `there`, and one log each command writes its start and end to."""

    def __init__(self, work):
        self.work, self.log = work, replay_probe.write_text(work, "turns.log", "")
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent(name, at, "working", workspace(name)) for at, name in enumerate(NAMES, 1)])
        self.here, self.there = self.sandbox.repository, self.sandbox.init(work / "there")
        self.sandbox.python(ROOT / "skills" / "kick-off" / "scripts" / "use-board.py", "list")  # makes the store, as a team has one
        self.started = []

    def pane(self, name):
        return f"{workspace(name)}:p{NAMES.index(name) + 1}"

    def ask(self, name, resource, *flags, cwd=None, code=0, label=None, **variables):
        """NAME's turn at RESOURCE started and seen in its line; it ends once `release` was called with LABEL, by default NAME."""
        label = label or name
        self.started.append(run := self.sandbox.start([USE_LANDING, "turn", resource, *flags, "--", "sh", "-c", COMMAND, label, self.log, self.work / f"{label}.go", str(code)],
                                                      self.work / f"{label}.log", pane=self.pane(name), cwd=cwd, **variables))
        if not self.until(lambda: any(line.startswith(f"turn at {resource} by {name}:") for line in self.queue(cwd)) or run.poll() is not None):
            sys.exit(f"replay-resource-turns: {label} never came in line: {self.said(label)}")
        return run

    def release(self, *labels):
        for label in labels:
            (self.work / f"{label}.go").touch()

    def said(self, label):
        return (self.work / f"{label}.log").read_text()

    def queue(self, cwd=None):
        return self.sandbox.python(USE_LANDING, "queue", cwd=cwd).stdout.splitlines()

    def costs(self):
        """Each line of the log of turns."""
        return [json.loads(line) for line in (self.sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()]

    def notes(self):
        return self.log.read_text().splitlines()

    def until(self, done):
        return bool(replay_probe.until(done, WAIT))

    def end(self):
        for run in self.started:
            run.kill()
            run.wait()


def line_case(turns, cases):
    first = turns.ask("a-worker", "machine")
    started = turns.until(lambda: turns.notes() == ["a-worker start"])
    second, third = turns.ask("b-worker", "machine", code=7), turns.ask("c-worker", "machine", cwd=turns.there)
    turns.ask("d-worker", "tablet")
    turns.ask("d-worker", "repo:port", label="port here")
    turns.ask("d-worker", "repo:port", cwd=turns.there, label="port there")
    together = ["d-worker", "port here", "port there"]
    beside = started and turns.until(lambda: {f"{name} start" for name in together} <= set(turns.notes()))
    cases.step("beside", beside and "a-worker end" not in turns.notes(), turns.notes())
    turns.release(*together)
    turns.until(lambda: {f"{name} end" for name in together} <= set(turns.notes()))
    alone = turns.ask("e-worker", "quiet", "--alone")
    last = turns.ask("f-worker", "tablet")
    outside = turns.sandbox.run([TAKE_TURN], cwd=turns.work)
    lines = [[line.split(", asked")[0].split(" since")[0] for line in turns.queue(cwd) if line.startswith("turn ")] for cwd in (turns.here, turns.there)]
    cases.step("queue", lines[0] == lines[1] == ["turn at machine by a-worker: running", "turn at machine by b-worker: waiting", "turn at machine by c-worker: waiting",
                                                "turn at quiet by e-worker: waiting, alone", "turn at tablet by f-worker: waiting"]
               and [line.split(", asked")[0].split(" since")[0] for line in outside.stdout.splitlines()] == ["no merge is under way", *lines[0]]
               and all(line.endswith(": sh") for line in outside.stdout.splitlines()[1:]), f"{lines}; {outside}")
    before = len(turns.notes())
    turns.release("a-worker")
    turns.until(lambda: "e-worker start" in turns.notes())
    time.sleep(1.5)  # three looks of a waiting turn, in which one that passes the lone turn would show
    held = turns.notes()[before:]
    turns.release("e-worker", "b-worker", "c-worker", "f-worker")
    codes = [replay_probe.ended(run) for run in (first, second, third, alone, last)]
    order = [note for note in turns.notes()[before - 1:] if note.split()[0] in ("a-worker", "b-worker", "c-worker")]
    cases.step("alone", held == ["a-worker end", "e-worker start"] and turns.notes()[before + 2] == "e-worker end", turns.notes()[before:])
    cases.step("order", order[-5:] == ["a-worker end", "b-worker start", "b-worker end", "c-worker start", "c-worker end"], turns.notes())
    cases.step("exit", codes == [0, 7, 0, 0, 0], codes)

    def inside(*words):
        return turns.sandbox.python(USE_LANDING, "turn", "machine", "--", USE_LANDING, "turn", *words, pane=turns.pane("a-worker"))
    other, own, lone = inside("tablet", "--", "echo", "ran"), inside("machine", "--", "echo", "ran"), inside("machine", "--alone", "--", "echo", "ran")
    moved = turns.sandbox.python(USE_LANDING, "turn", "repo:port", "--", USE_LANDING, "--repository", turns.there, "turn", "repo:port", "--", "echo", "ran", pane=turns.pane("a-worker"))
    missing = [inside("machine", "--", "no-such-command").returncode, turns.sandbox.run([TAKE_TURN, "machine", "--", "no-such-command"]).returncode]
    bare = replay_probe.write_text(turns.work, "bare", "exit 3\n")
    bare.chmod(0o755)
    plain = [inside("machine", "--", bare).returncode, turns.sandbox.run([TAKE_TURN, "machine", "--", bare]).returncode]
    cases.step("missing", missing == [127, 127] and plain == [3, 3], f"{missing}; {plain}")
    cases.step("words", turns.sandbox.run([TAKE_TURN, ".machine", "--", "true"]).returncode == 2 and turns.sandbox.run([TAKE_TURN, "machine", "--", "echo", "--help"]).stdout == "--help\n", "a dotted name, or a flag after `--`")
    cases.step("nested", moved.returncode == 2 and "ran" not in moved.stdout and other.returncode == lone.returncode == 2 and "ran" not in other.stdout + lone.stdout and (own.returncode, own.stdout) == (0, "ran\n"), f"{moved}; {other}; {own}; {lone}")


def lost_case(turns, cases):
    pids = turns.work / "pids"
    seen = []
    for name, number, after in (("a-worker", signal.SIGKILL, "b-worker"), ("c-worker", signal.SIGTERM, "d-worker")):
        pids.unlink(missing_ok=True)
        holder = turns.sandbox.start([USE_LANDING, "turn", "machine", "--", "sh", "-c", f'echo "$$ $PPID" > "{pids}.new"; mv "{pids}.new" "{pids}"; sleep 600; :'], turns.work / f"{name}.log",
                                     pane=turns.pane(name))
        turns.started.append(holder)
        turns.until(pids.exists)
        command, turn = map(int, pids.read_text().split())
        turns.ask(after, "machine")
        waited = f"{after} start" not in turns.notes()
        holder.kill() if number == signal.SIGKILL else os.kill(turn, number)
        ran = turns.until(lambda: f"{after} start" in turns.notes())
        seen.append((waited, ran, turns.until(lambda: not lives(command))))
        turns.release(after)
        turns.until(lambda: f"{after} end" in turns.notes())
    cases.step("lost", seen == [(True, True, True)] * 2, seen)
    signal.signal(signal.SIGINT, signal.default_int_handler)  # a replay run in the background, as a merge's check may be, passes on an ignored one
    interrupted = []
    # a stop of the turn, a Ctrl-C it does not ignore, one it does, and a stop of the turn a command takes inside its own
    for number, ignored, inner in ((signal.SIGINT, False, False), (signal.SIGINT, True, False), (signal.SIGTERM, False, True)):
        pids.unlink(missing_ok=True)
        write = f'echo "$$ $PPID" > "{pids}.new"; mv "{pids}.new" "{pids}"; sleep 600; :'
        asked = [USE_LANDING, "turn", "machine", "--", "sh", "-c", write]
        holder = turns.sandbox.start(["sh", "-c", ("trap '' INT; " if ignored else "") + 'exec "$@"', "sh", *([USE_LANDING, "turn", "machine", "--"] if inner else []), *asked], turns.work / "interrupted.log",
                                     pane=turns.pane("c-worker"))
        turns.started.append(holder)
        turns.until(pids.exists)
        command, turn = map(int, pids.read_text().split())
        os.kill(turn, number)
        gone = turns.until(lambda: not lives(command)) if not ignored else time.sleep(1) or not lives(command)
        interrupted.append(gone)
        if not gone:
            os.kill(command, signal.SIGKILL)
        replay_probe.ended(holder)
    cases.step("signals", interrupted == [True, False, True], interrupted)
    pids.unlink()
    code = """import os, pathlib, signal, subprocess, sys, time, turns
os.setpgrp()
os.environ["TEAMWORK_GROUP"] = str(os.getpid())
def started(argv, environment):
    process = subprocess.Popen(argv, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # one left running keeps no pipe of the replay open
    while not pathlib.Path(sys.argv[1]).exists():
        time.sleep(0.05)
    os.kill(os.getpid(), signal.SIGTERM)
    return process.wait()
with turns.hold("machine", "c-worker", ["sleep"], 600) as turn:
    turn.run(["sh", "-c", 'trap "" TERM; echo $$ > "$0.new"; mv "$0.new" "$0"; exec sleep 600', sys.argv[1]], started)"""
    # the stop reads the processes by `ps`, so one that first signals the whole group again lands the second signal inside the ending
    (turns.work / "slow").mkdir()
    ps = replay_probe.write_text(turns.work / "slow", "ps", '#!/bin/sh\nkill -TERM -- "-$TEAMWORK_GROUP"\nexec /bin/ps "$@"\n')
    ps.chmod(0o755)
    done = turns.sandbox.python("-c", code, pids, pane=turns.pane("c-worker"), PYTHONPATH=ROOT / "lib", PATH=f"{ps.parent}{os.pathsep}{turns.sandbox.environment['PATH']}")
    command = int(pids.read_text())
    left = not turns.until(lambda: not lives(command))  # one just killed takes a moment to go under load, while it still holds the turn
    if left:
        os.kill(command, signal.SIGKILL)
    cases.step("twice", done.returncode == 143 and not left, done)
    pids.unlink()
    parted = turns.sandbox.start([USE_LANDING, "turn", "machine", "--", "sh", "-c", f'echo "$$ $PPID" > "{pids}.new"; mv "{pids}.new" "{pids}"; sleep 600; :'], turns.work / "parted.log",
                                 pane=turns.pane("c-worker"))
    turns.started.append(parted)
    turns.until(pids.exists)
    command, turn = map(int, pids.read_text().split())
    turns.ask("d-worker", "machine", label="next")
    turns.until(lambda: any("by d-worker: waiting" in line for line in turns.queue()))
    os.kill(turn, signal.SIGKILL)
    replay_probe.ended(parted)
    time.sleep(2)  # four looks of the one waiting
    held = lives(command) and "next start" not in turns.notes()
    replay_probe.sh("pkill", "-KILL", "-P", str(command), cwd=turns.work, environment=os.environ, check=False)
    with contextlib.suppress(ProcessLookupError):
        os.kill(command, signal.SIGKILL)
    freed = turns.until(lambda: "next start" in turns.notes())
    turns.release("next")
    turns.until(lambda: "next end" in turns.notes())
    cases.step("parted", held and freed, f"{held} {freed}; {turns.notes()}")
    pids.unlink()
    (turns.work / "failing").mkdir()
    ps = replay_probe.write_text(turns.work / "failing", "ps", "#!/bin/sh\nexit 1\n")
    ps.chmod(0o755)
    unread = turns.sandbox.start([USE_LANDING, "turn", "machine", "--", "sh", "-c", f'sleep 600 & echo "$! $PPID" > "{pids}.new"; mv "{pids}.new" "{pids}"; wait'], turns.work / "unread.log",
                                 pane=turns.pane("c-worker"), PATH=f"{ps.parent}{os.pathsep}{turns.sandbox.environment['PATH']}")
    turns.started.append(unread)
    turns.until(pids.exists)
    child, turn = map(int, pids.read_text().split())
    turns.ask("d-worker", "machine", label="later")
    os.kill(turn, signal.SIGTERM)
    time.sleep(2)  # four looks of the one waiting
    held = lives(child) and "later start" not in turns.notes()
    with contextlib.suppress(ProcessLookupError):
        os.kill(child, signal.SIGKILL)
    freed = turns.until(lambda: "later start" in turns.notes())
    turns.release("later")
    turns.until(lambda: "later end" in turns.notes())
    cases.step("unread", held and freed, f"{held} {freed}; {turns.notes()}; {turns.said('unread')}")
    server = turns.sandbox.python(USE_LANDING, "turn", "machine", "--", "sh", "-c", 'sleep 30 > /dev/null 2>&1 & echo $!', pane=turns.pane("c-worker"))
    began = time.monotonic()
    after = turns.sandbox.python(USE_LANDING, "turn", "machine", "--", "true", pane=turns.pane("c-worker"))
    stays = lives(int(server.stdout))
    with contextlib.suppress(ProcessLookupError):
        os.kill(int(server.stdout), signal.SIGKILL)
    code = """import subprocess, sys, turns
with turns.hold("machine", "c-worker", ["sh"], 600) as turn:
    print(turn.run(["sh", "-c", "sleep 30 > /dev/null 2>&1 & echo $!"], lambda argv, environment: subprocess.run(argv, env=environment, close_fds=False, capture_output=True, text=True)).stdout)
    raise LookupError("refused, as a merge whose check failed")"""
    refused = turns.sandbox.python("-c", code, pane=turns.pane("c-worker"), PYTHONPATH=ROOT / "lib")
    asked = time.monotonic()
    next_one = turns.sandbox.python(USE_LANDING, "turn", "machine", "--alone", "--", "true", pane=turns.pane("c-worker"))
    stays_too, waited = lives(int(refused.stdout)), time.monotonic() - asked
    with contextlib.suppress(ProcessLookupError):  # gone when the turn was kept until it ended
        os.kill(int(refused.stdout), signal.SIGKILL)
    cases.step("refused", refused.returncode == 1 and next_one.returncode == 0 and stays_too and waited < 20, f"{refused}; {next_one}; {waited:.1f}s")
    cases.step("server", after.returncode == 0 and stays and time.monotonic() - began < 20, f"{server}; {after}")
    turns.ask("e-worker", "machine", label="long")
    turns.ask("f-worker", "machine")
    turns.ask("z-worker", "tablet")
    turns.until(lambda: "z-worker start" in turns.notes())
    turns.until(lambda: "long start" in turns.notes())
    with turns.sandbox.monitor(turns.pane("w-manager"), 2000, turns.work / "manager.log", TEAMWORK_TURN_SECONDS=1) as live:
        live.until(lambda: "overlong" in live.text())
        live.polls(5)
        named = [line for line in live.text().splitlines() if line.startswith("overlong")]
    still = "long end" not in turns.notes() and "f-worker start" not in turns.notes() and any("machine by e-worker: running" in line for line in turns.queue())
    cases.step("overlong", len(named) == 1 and named[0].startswith("overlong machine: e-worker holds the turn since ") and still, f"{named}; {turns.notes()}")


def limit_case(turns, cases):
    long = turns.ask("a-worker", "machine", TEAMWORK_TURN_LIMIT=4)
    turns.until(lambda: "a-worker start" in turns.notes())
    turns.ask("b-worker", "machine")
    ran = turns.until(lambda: "b-worker start" in turns.notes())
    cases.step("stopped", ran and replay_probe.ended(long) == 124 and "a-worker end" not in turns.notes() and "limit of 4 seconds" in turns.said("a-worker")
               and [line["stopped"] for line in turns.costs()] == [True], f"{turns.notes()}; {turns.said('a-worker')}; {turns.costs()}")
    turns.release("b-worker")
    turns.until(lambda: "b-worker end" in turns.notes())
    code = "import sys, turns; turns.GRACE = 1; sys.exit(turns.run('machine', ['sh', '-c', 'echo frozen $PPID >> \"$0\"; sleep 600', sys.argv[1]], False))"
    frozen = turns.sandbox.start([sys.executable, "-c", code, turns.log], turns.work / "frozen.log", pane=turns.pane("c-worker"), PYTHONPATH=ROOT / "lib",
                                 TEAMWORK_TURN_LIMIT=8)
    turns.started.append(frozen)
    turns.until(lambda: turns.notes()[-1].startswith("frozen"))
    held = int(turns.notes()[-1].split()[1])  # the turn itself, not what started it
    os.kill(held, signal.SIGSTOP)
    try:
        turns.ask("d-worker", "machine")
        waited = "d-worker start" not in turns.notes()
        ran = turns.until(lambda: "d-worker start" in turns.notes()) and "limit" not in (turns.work / "frozen.log").read_text()
    finally:
        os.kill(held, signal.SIGCONT)
    cases.step("frozen", waited and ran, turns.notes())
    turns.release("d-worker")
    turns.until(lambda: "d-worker end" in turns.notes())
    code = """import subprocess, sys, time, turns
def run(text):
    return turn.run(["sh", "-c", text, sys.argv[1]], lambda argv, environment: subprocess.run(argv, env=environment))
with turns.hold("machine", "e-worker", ["sh"], 5) as turn:
    run('echo one >> "$0"; sleep 3')
    time.sleep(3)
    run('echo two >> "$0"; sleep 6')
    run('echo three >> "$0"')"""
    twice = turns.sandbox.start([sys.executable, "-c", code, turns.log], turns.work / "twice.log", pane=turns.pane("e-worker"), PYTHONPATH=ROOT / "lib")
    turns.started.append(twice)
    turns.until(lambda: "one" in turns.notes())
    turns.ask("f-worker", "machine")
    turns.until(lambda: "f-worker start" in turns.notes())
    replay_probe.ended(twice)
    cases.step("between", turns.notes()[-3:] == ["one", "two", "f-worker start"], turns.notes())
    cases.step("passed", "three" not in turns.notes() and "went to the next in line" in (turns.work / "twice.log").read_text(), (turns.work / "twice.log").read_text())
    turns.release("f-worker")
    turns.until(lambda: "f-worker end" in turns.notes())
    idle = turns.sandbox.python("-c", code.replace(", 5)", ", 1)").replace("sleep 3'", "'").replace("time.sleep(3)", "time.sleep(2)"), turns.log, pane=turns.pane("e-worker"), PYTHONPATH=ROOT / "lib")
    cases.step("idle", turns.notes()[-2:] == ["f-worker end", "one"] and "went to the next in line" in idle.stderr, f"{turns.notes()}; {idle}")


def lowered():
    """The nice level of what a turn starts: 10 above this runner's own, which is itself above 0 inside a merge's check, up to the system's highest."""
    code = "import os; print(os.getpriority(os.PRIO_PROCESS, 0))"
    return int(replay_probe.sh("nice", "-n", "10", sys.executable, "-c", code, cwd=ROOT, environment=os.environ).stdout)


def named_case(turns, cases):
    def hinted(*asked):
        """{label: whether its wait line names `--light`} of each (name, resource, flags, label) of ASKED, all of them ended after."""
        runs, named = [], {}
        for name, resource, flags, label in asked:
            runs.append(turns.ask(name, resource, *flags, label=label))
            turns.until(lambda: "waits for" in turns.said(label) or f"{label} start" in turns.notes())
            named[label] = "--light" in turns.said(label)
        turns.release(*(label for *_, label in asked))
        return named, [replay_probe.ended(run) for run in runs]
    first = hinted(("a-worker", "machine", (), "runs"), ("d-worker", "tablet", (), "runs there"), ("b-worker", "machine", (), "shared"), ("f-worker", "tablet", (), "elsewhere"), ("c-worker", "machine", ("--alone",), "lone"))
    # the lone turn at `quiet` is none of those the last one waits for, yet bars a light run
    behind = hinted(("a-worker", "machine", (), "again"), ("c-worker", "quiet", ("--alone",), "lone there"), ("b-worker", "machine", (), "behind"))
    cases.step("light-named", [label for named, _ in (first, behind) for label in named if named[label]] == ["shared"] and not any(first[1] + behind[1])
               and "waits for" in turns.said("lone") and "waits for" in turns.said("elsewhere") and "waits for" in turns.said("behind"), f"{first}; {behind}")


def cost_case(turns, cases):
    first = turns.ask("a-worker", "machine", code=124)
    turns.until(lambda: "a-worker start" in turns.notes())
    burn = "import os, sys, time\nwhile time.process_time() < 1: pass\nopen(sys.argv[1], 'a').write(f'nice {os.getpriority(os.PRIO_PROCESS, 0)}\\n')"
    script = replay_probe.write_text(turns.work, "burn.py", burn)
    second = turns.sandbox.start([TAKE_TURN, "machine", "--", sys.executable, script, turns.log, "a-secret"], turns.work / "burn.log", pane=turns.pane("b-worker"),
                                 cwd=turns.there)
    turns.started.append(second)
    named = turns.until(lambda: re.search(r"waits for machine by a-worker; .* by `--light`$", turns.said("burn"), re.MULTILINE))
    time.sleep(1)
    turns.release("a-worker")
    codes = [replay_probe.ended(first), replay_probe.ended(second)]
    costs = turns.costs()
    cost = costs[-1]
    cases.step("cost", codes == [124, 0] and named and f"nice {lowered()}" in turns.notes() and [line["command"] for line in costs] == ["sh", "burn.py"] and "a-secret" not in json.dumps(costs)
               and set(cost) == {"at", "resource", "repository", "command", "waited", "ran", "own", "cpu", "load", "stopped", "exit", "tree", "args"} and [line["exit"] for line in costs] == codes and cost["resource"] == "machine" and pathlib.Path(cost["repository"]).samefile(turns.there)
               and cost["waited"] >= 1 and not any(line["stopped"] for line in costs) and 1 <= cost["cpu"] <= cost["ran"] + 1, f"{codes}; {turns.notes()}; {costs}")
    caller_case(turns, cases)


def caller_case(turns, cases):
    """What a command finds by the environment of its caller, though uv runs `take-turn` in one of its own."""
    venv = turns.work / "venv" / "bin"
    venv.mkdir(parents=True)
    replay_probe.write_text(venv, "python3", "#!/bin/sh\n").chmod(0o755)
    replay_probe.write_text(venv.parent, "pyvenv.cfg", "")
    ask = [TAKE_TURN, "machine", "--", "sh", "-c", 'command -v python3; echo "venv ${VIRTUAL_ENV-none}"; echo "$PATH"']
    path = turns.sandbox.environment["PATH"]
    active = turns.sandbox.run(ask, PATH=f"{venv}{os.pathsep}{path}", VIRTUAL_ENV=venv.parent).stdout.splitlines()
    direct = turns.sandbox.run([USE_LANDING, "turn", *ask[1:]], PATH=f"{venv}{os.pathsep}{path}", VIRTUAL_ENV=venv.parent).stdout.splitlines()
    plain = turns.sandbox.run(["env", "-u", "VIRTUAL_ENV", *ask]).stdout.splitlines()
    cases.step("caller", active == direct == [str(venv / "python3"), f"venv {venv.parent}", f"{venv}{os.pathsep}{path}"] and plain[1:] == ["venv none", path], f"{active}; {direct}; {plain}")


CHECK = """import json, os, pathlib, sys, time
line = pathlib.Path(os.environ["TEAMWORK_TURN"].partition(" ")[2])
limits = [held["limit"] for ticket in line.glob("*.json") if (held := json.loads(ticket.read_text()))["command"] == "check-merge.py"]
open({log!r}, "a").write("check nice %d in %s of %s\\n" % (os.getpriority(os.PRIO_PROCESS, 0), line.name, limits))
while pathlib.Path({hold!r}).exists():
    time.sleep(0.1)
"""


def approve(turns, *names):
    """For each of NAMES a worktree, change and head approved in `here`, whose base moved since, so that a merge runs CHECK, which notes itself and stays while `hold` is there."""
    sandbox = turns.sandbox

    def commit(tree, name, text):
        (tree / name).parent.mkdir(exist_ok=True)
        replay_probe.write_text(tree, name, text)
        sandbox.git("add", "-A", cwd=tree)
        sandbox.git("commit", "-q", "-m", name, cwd=tree)
        return sandbox.git("rev-parse", "HEAD", cwd=tree).strip()

    def use(*argv, **options):
        done = sandbox.python(USE_LANDING, *argv, **options)
        if done.returncode:
            sys.exit(f"replay-resource-turns: {argv[0]}: {done.stderr}")
        return done.stdout.strip()
    base = commit(turns.here, ".github/check-merge.py", CHECK.format(log=str(turns.log), hold=str(turns.work / "hold")))

    def approved(name):
        tree = pathlib.Path(use("add", f"{name}-worker", "main"))
        head = commit(tree, f"{name}.txt", "part\n")
        change = use("change", f"{name}-worker", "Probe", replay_probe.write_text(turns.work, "body.md", "Probe change. Closes #1.\n"), cwd=tree).rsplit("/", 1)[-1]
        use("verdict", "--change", change, "--head", head, "--base", base, cwd=tree)
        return tree, change, head
    changes = [approved(name) for name in names]
    commit(turns.here, "moved.txt", "moved\n")
    return changes


def merge_case(turns, cases):
    sandbox = turns.sandbox

    def merges(change, head):
        return [int(pid) for pid in replay_probe.sh("pgrep", "-f", f"use-landing.py merge {change} {head}", cwd=turns.work, environment=sandbox.environment, check=False).stdout.split()]
    (tree, change, head), (beside, second, tip), (last, third, end) = approve(turns, "part", "beside", "last")
    turns.ask("a-worker", "machine", cwd=turns.there)
    turns.until(lambda: "a-worker start" in turns.notes())
    inside = sandbox.python(USE_LANDING, "turn", "tablet", "--", USE_LANDING, "merge", change, head, cwd=tree)
    cases.step("inside", inside.returncode == 2 and "outside" in inside.stderr, inside)
    merge = sandbox.start([USE_LANDING, "merge", change, head], turns.work / "merge.log", cwd=tree)
    turns.started.append(merge)
    told = turns.until(lambda: "turn at machine waits for machine by a-worker\n" in turns.said("merge"))  # no command, so told of no `--light`
    time.sleep(1)
    line = [line for line in turns.queue() if line.startswith(f"change {change}")]
    waited = len(line) == 1 and ": waiting, asked" in line[0] and merge.poll() is None and turns.notes() == ["a-worker start"]
    # one whose limit for a check is a second would pass the first by now, were its wait for the machine counted
    impatient = sandbox.start([USE_LANDING, "merge", third, end], turns.work / "impatient.log", cwd=last, TEAMWORK_CHECK_SECONDS=1)
    turns.started.append(impatient)
    behind = turns.until(lambda: f"waits to land after change {change}" in turns.said("impatient"))
    time.sleep(3)
    behind = behind and "turn at machine" not in turns.said("impatient") and impatient.poll() is None
    for pid in merges(third, end):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
    replay_probe.ended(impatient)
    cases.step("unpassed", behind, turns.said("impatient"))
    companion = sandbox.start([USE_LANDING, "merge", second, tip], turns.work / "beside.log", cwd=beside)
    turns.started.append(companion)
    turns.until(lambda: any(line.startswith(f"change {second}") for line in turns.queue()))
    turns.release("a-worker")
    code = replay_probe.ended(merge) or replay_probe.ended(companion)
    cost = turns.costs()[-1]
    cases.step("waits", told and waited and code == 0 and turns.notes()[1:] == ["a-worker end", f"check nice {lowered()} in machine of [3630.0]"] and cost["command"] == "check-merge.py" and cost["waited"] >= 1
               and (turns.here / "part.txt").exists() and (turns.here / "beside.txt").exists(), f"{turns.said('merge')}; {turns.notes()}; {cost}")
    cases.step("named", sorted(cost["changes"]) == sorted([int(change), int(second)]), cost)
    hold = replay_probe.write_text(turns.work, "hold", "")
    stopped = sandbox.start([USE_LANDING, "merge", third, end], turns.work / "last.log", cwd=last)
    turns.started.append(stopped)
    turns.until(lambda: len(turns.notes()) == 4)
    check = replay_probe.sh("pgrep", "-f", f"check-merge.py {sandbox.git('rev-parse', 'main').strip()}", cwd=turns.work, environment=sandbox.environment, check=False).stdout.split()
    merging = merges(third, end)
    for pid in merging:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
    turns.ask("b-worker", "machine")
    ran = turns.until(lambda: "b-worker start" in turns.notes())
    alive = [pid for pid in check if lives(int(pid))]
    hold.unlink()
    turns.release("b-worker")
    cases.step("ended", check and merging and ran and not alive and not (turns.here / "last.txt").exists(), f"{check} {merging} {alive}; {turns.notes()}; {turns.said('last')}")
    hold.touch()
    checks = sum(line.startswith("check nice") for line in turns.notes())
    killed = sandbox.start([USE_LANDING, "merge", third, end], turns.work / "killed.log", cwd=last)
    turns.started.append(killed)
    turns.until(lambda: sum(line.startswith("check nice") for line in turns.notes()) > checks)
    for pid in merges(third, end):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
    turns.ask("b-worker", "machine", label="behind")
    time.sleep(2)  # four looks of the one waiting
    held = "behind start" not in turns.notes()
    hold.unlink()
    freed = turns.until(lambda: "behind start" in turns.notes())
    turns.release("behind")
    cases.step("kept", held and freed, f"{held} {freed}; {turns.notes()}")


# many sessions at once in one process, a thread each, on places of their own: how many hold one while the check runs, and as it ends in the moment that the last place is given
CROWD = """import json, threading, time, agent, turns
me, inside, seen, check, late = threading.local(), [], [], [True], threading.Event()
agent.nearest = lambda: (me.name, [])
turns.one_each = lambda: check[0]
real = turns.admitted
def admitted(path, line, alone):
    may = real(path, line, alone)
    if may and me.name == 4:
        check[0] = False
        time.sleep(1.5)  # three looks of those who wait
    return may
turns.admitted = admitted
def run(name):
    me.name = name
    with turns.place(str(name), late.is_set):
        if not late.is_set():
            inside.append(name)
            late.wait()
def start(*names):
    for name in names:
        threading.Thread(target=run, args=(name,)).start()
        time.sleep(0.3)
start(1, 1, 1, 1, 1)
start(2, 3)
time.sleep(1)
seen.append(sorted(inside))
start(4)
time.sleep(3)
seen.append(sorted(inside))
late.set()
print(json.dumps(seen))"""


# where the system tells no process, five runs whose places last a second each hold one all the same, so that the fifth waits, and gets the first one that is past its limit
PAST = """import threading, time, agent, shell, turns
def nearest():
    raise shell.NoAnswer("ps") if threading.current_thread().name == "no-answer" else FileNotFoundError("ps")
agent.nearest = nearest
over = threading.Event()
def hold():
    with turns.place("long", limit=1):
        over.wait()
for name in ("no-answer", "missing", "missing", "missing"):
    threading.Thread(target=hold, name=name).start()
while sum(bool(one["turn"]) for one in turns.tickets(turns.places_folder())) < 4:
    time.sleep(0.01)
began = time.monotonic()
with turns.place("fifth"):
    print("waited" if time.monotonic() - began > 0.4 else "at once")
over.set()"""


def light_case(turns, cases):
    """Each light command below is one of a session of its own, a stand-in `claude`, on places beside the scratch turns."""
    places = turns.sandbox.config / "teamwork" / "places"
    turns.sandbox.environment = {key: value for key, value in turns.sandbox.environment.items() if key not in ("TEAMWORK_PLACE", "CHECK_RUNNER", "MACHINE_HELD")} | {"TEAMWORK_PLACES": str(places)}
    noted = 'echo "$0 nice $(ps -o nice= -p $$ | tr -d " ")" >> "$1"; ' + COMMAND

    def light(*labels):
        """One session that starts a light command for each of LABELS at once."""
        asks = [shlex.join(map(str, [USE_LANDING, "turn", "machine", "--light", "--", "sh", "-c", noted, label, turns.log, turns.work / f"{label}.go", "0"])) + f" 2> {turns.work}/{label}.log &" for label in labels]
        turns.started.append(run := turns.sandbox.start(replay_probe.as_claude(["/bin/sh", "-c", "\n".join([*asks, "wait"])], ["--name", labels[0]], turns.work / "stand-in"), turns.work / f"{labels[0]}-session.log"))
        return run

    def begun(*labels):
        return turns.until(lambda: all(f"{label} start" in turns.notes() for label in labels))

    def waits(label, word):
        told = turns.until(lambda: word in said(label) or f"{label} start" in turns.notes())
        time.sleep(1.5)  # three looks of the one waiting
        return told and f"{label} start" not in turns.notes()

    def said(label):
        return (turns.work / f"{label}.log").read_text() if (turns.work / f"{label}.log").exists() else ""
    crowd = turns.sandbox.python("-c", CROWD, PYTHONPATH=ROOT / "lib", TEAMWORK_PLACES=turns.work / "crowd")
    cases.step("crowd", crowd.stdout == "[[1, 2, 3], [1, 2, 3, 4]]\n", crowd)
    past = turns.sandbox.start([sys.executable, "-c", PAST], turns.work / "past.log", PYTHONPATH=ROOT / "lib", TEAMWORK_PLACES=turns.work / "past")
    turns.started.append(past)
    turns.until(lambda: past.poll() is not None)
    said_past = (turns.work / "past.log").read_text()
    cases.step("past-limit", past.poll() == 0 and said_past.endswith("waited\n"), said_past)
    hold, [(tree, change, head)] = replay_probe.write_text(turns.work, "hold", ""), approve(turns, "part")
    turns.started.append(check := turns.sandbox.start([USE_LANDING, "merge", change, head], turns.work / "merge.log", cwd=tree))
    turns.until(lambda: any(note.startswith("check nice") for note in turns.notes()))
    light("one")
    beside = begun("one") and check.poll() is None and "one nice 19" in turns.notes() and not said("one")
    pair = light("two", "twin")
    turns.until(lambda: {"two start", "twin start"} & set(turns.notes()))
    first, second = ("two", "twin") if "two start" in turns.notes() else ("twin", "two")
    held = waits(second, "waits for one of")
    turns.release(first)
    cases.step("one-each", held and begun(second), f"{turns.notes()}; {said(second)}")
    light("three")
    light("four")
    filled = begun("three", "four")
    light("five")
    cases.step("fifth", filled and waits("five", "waits for one of"), f"{turns.notes()}; {said('five')}")
    turns.release("one", second)
    beside = beside and begun("five") and replay_probe.ended(pair) == 0
    turns.until(lambda: len(turns.costs()) >= 3)
    cost = next(line for line in turns.costs() if line.get("light"))
    cases.step("beside", beside and cost["resource"] == "machine" and cost["command"] == "sh", f"{turns.notes()}; {said('one')}; {turns.costs()}")
    light("both", "other")
    turns.until(lambda: {"both start", "other start"} & set(turns.notes()))
    late = next(name for name in ("both", "other") if f"{name} start" not in turns.notes())
    held = waits(late, "waits for one of")
    turns.release("three")
    turns.until(lambda: "three end" in turns.notes())
    held = held and waits(late, "waits for one of")  # a place is free, yet its session has one
    hold.unlink()
    held = replay_probe.ended(check) == 0 and held
    merged = turns.sandbox.git("rev-parse", "main^{tree}").strip()  # what the check ran on, which landed as it was
    cases.step("logged", [(line["changes"], line["tree"]) for line in turns.costs() if line["command"] == "check-merge.py"] == [([int(change)], merged)], turns.costs())
    cases.step("turn-ended", held and begun(late), f"{turns.notes()}; {said(late)}")
    light("last")
    held = waits("last", "waits for one of")
    killed = replay_probe.sh("pgrep", "-f", f"use-landing.py turn machine --light -- sh -c .* four {turns.log}", cwd=turns.work, environment=turns.sandbox.environment, check=False).stdout.split()
    for pid in killed:
        with contextlib.suppress(ProcessLookupError):
            os.kill(int(pid), signal.SIGKILL)
    held = held and killed and waits("last", "waits for one of")
    turns.release("four")
    cases.step("killed", held and begun("last"), f"{turns.notes()}; {said('last')}")
    quiet = turns.ask("b-worker", "machine", "--alone")
    time.sleep(1.5)
    held = "b-worker start" not in turns.notes()
    turns.release("both", "other", "last", "five")
    held = held and begun("b-worker")
    more = ["after", "after2", "after3", "after4"]
    for name in more:
        light(name)
    held = held and all(waits(name, "a light command waits for machine by b-worker") for name in more)
    turns.started.append(runner := turns.sandbox.start([sys.executable, "-c", "import turns\nwith turns.place('a runner'): print('in')"], turns.work / "runner.log", PYTHONPATH=ROOT / "lib"))
    cases.step("no-place-idle", turns.until(lambda: runner.poll() == 0) and "b-worker end" not in turns.notes(), (turns.work / "runner.log").read_text())
    turns.release("b-worker", *more)
    cases.step("quiet", held and replay_probe.ended(quiet) == 0 and begun("after"), f"{turns.notes()}; {said('after')}")
    wrong = [turns.sandbox.run([TAKE_TURN, *words, "--", "echo", "ran"]) for words in (("tablet", "--light"), ("machine", "--light", "--alone"))]
    inner = turns.sandbox.run([TAKE_TURN, "machine", "--light", "--", TAKE_TURN, "machine", "--", "echo", "ran"])
    other = turns.sandbox.run([TAKE_TURN, "machine", "--light", "--", TAKE_TURN, "tablet", "--", "echo", "ran"])
    told = turns.sandbox.run([TAKE_TURN, "--help"]).stdout
    cases.step("help", "two cores" in told and "waits only for a place" in told, told)
    cases.step("words", other.returncode == 2 and "ran" not in other.stdout and all(done.returncode == 2 and "--light" in done.stderr and "ran" not in done.stdout for done in wrong) and (inner.returncode, inner.stdout) == (0, "ran\n"), f"{wrong}; {inner}; {other}")


def sweep_case(turns, cases):
    git, clone = turns.sandbox.git, turns.work / "clone"
    turns.sandbox.environment["TMPDIR"] = str(turns.work)  # so the clones a sweep keeps go with the rest
    git("checkout", "-q", "--orphan", "main-there", cwd=turns.there)
    git("commit", "-q", "--allow-empty", "-m", "another start", cwd=turns.there)  # both are copies of one template, so of one first commit
    git("branch", "-M", "main", cwd=turns.there)
    for folder in (turns.here, turns.there):
        git("checkout", "-q", "-b", "change", cwd=folder)
        replay_probe.write_text(folder, "a.txt", "new\n")
        git("add", "a.txt", cwd=folder)
        git("commit", "-q", "-m", "change", cwd=folder)
    git("clone", "-q", turns.here, clone, cwd=turns.work)
    # the first check of a sweep waits for `<label>.go` and each later one for `<label>.on`
    check = replay_probe.write_text(turns.work, "check.sh", f'cd "{turns.work}"; go="$LABEL.go"; [ -e "$go" ] && go="$LABEL.on"\n'
                                    'echo "$LABEL start" >> turns.log; until [ -e "$go" ]; do sleep 0.1; done; echo "$LABEL end" >> turns.log; echo PASS\n')
    body = replay_probe.write_text(turns.work, "body.md", "A summary of the probe.\n\n## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; meets: the caller\n\n## Definition of done\n\n"
                                   f"1. [check] **The probe prints PASS when it runs**: `sh {check}` prints `PASS`; on base `FAIL`.\n")
    outside = {key: value for key, value in turns.sandbox.environment.items() if key != "TEAMWORK_TURN"}  # as a worker starts it, also where a whole check runs this
    turns.sandbox.environment = outside

    def start(name, cwd, *before):
        turns.started.append(run := turns.sandbox.start([*before, RUN_CRITERIA, "sweep", "--ref", "main" if cwd != clone else "origin/main", body], turns.work / f"{name}.log",
                                                        pane=turns.pane(name), cwd=cwd, LABEL=name))
        return run

    def go(name, *kinds):
        for kind in kinds:
            (turns.work / f"{name}.{kind}").touch()

    def began():
        return next(json.loads(path.read_text())["turn"] for path in (turns.sandbox.config / "teamwork" / "turns").glob("sweep-*/*.json") if json.loads(path.read_text())["by"] == "a-worker")
    noted = lambda *notes: turns.until(lambda: set(notes) <= set(turns.notes()))
    first = start("a-worker", turns.here)
    noted("a-worker start")
    second = start("b-worker", clone)
    waits = turns.until(lambda: re.search(r"^turn at sweep-\w+ waits for sweep-\w+ by a-worker$", turns.said("b-worker"), re.MULTILINE))
    asked = git("rev-parse", "--short=12", "HEAD", cwd=clone).strip()
    progress = turns.sandbox.run([RUN_CRITERIA, "progress"], cwd=clone).stdout
    cases.step("shown", re.search(r"^- running: wait for the turn at sweep-\w+ \(", progress, re.MULTILINE), progress)
    git("commit", "-q", "--allow-empty", "-m", "made while it waits", cwd=clone)
    turns.ask("d-worker", "machine")
    start("c-worker", turns.there)
    cases.step("beside", noted("d-worker start", "c-worker start") and "a-worker end" not in turns.notes(), turns.notes())
    start("e-worker", turns.here, USE_LANDING, "turn", "tablet", "--")
    cases.step("inside", noted("e-worker start") and "a-worker end" not in turns.notes(), turns.said("e-worker"))
    was = began()
    go("a-worker", "go")
    turns.until(lambda: turns.notes().count("a-worker start") == 2)
    now = began()
    cases.step("renewed", now > was, f"{was} then {now}")
    go("a-worker", "on")
    go("b-worker", "go", "on")
    codes = replay_probe.ended(first), replay_probe.ended(second)
    notes = [note for note in turns.notes() if note[0] in "ab"]
    cases.step("one-each", waits and codes == (1, 1) and notes[:4] == ["a-worker start", "a-worker end"] * 2 and set(notes[4:]) == {"b-worker start", "b-worker end"}, f"{codes}; {notes}; {turns.said('b-worker')}")
    cases.step("head", f" at {asked} against " in turns.said("b-worker"), f"{asked}: {turns.said('b-worker')}")
    waited = [(line["waited"], line["ran"]) for line in turns.costs() if line["resource"].startswith("sweep-") and line["repository"] == str(clone)]
    cases.step("logged", len(waited) == 1 and waited[0][0] > 0 == waited[0][1], waited)
    turns.release("d-worker")
    for name in ("c-worker", "e-worker"):
        go(name, "go", "on")


def lives(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def path_case(turns, cases):
    stand_in = replay_probe.write_text(turns.sandbox.bin, "claude", "#!/bin/sh\nexit 1\n")
    stand_in.chmod(0o755)
    claude = turns.sandbox.run(["sh", "-c", "command -v claude"]).stdout.strip()
    uv = turns.sandbox.run(["sh", "-c", "command -v uv || true"]).stdout.strip()
    linked = replay_probe.real_uv() is None or uv == str(turns.sandbox.bin / "uv")
    real = turns.work / "real-uv"  # a scratch file stands for the real uv, so a write through the link harms nothing
    real.write_text("real\n")
    folder = turns.work / "linked"
    folder.mkdir()
    (folder / "uv").symlink_to(real)
    replay_probe.write_text(folder, "uv", "stand-in\n")
    kept = real.read_text() == "real\n" and not (folder / "uv").is_symlink()
    cases.step("path", claude == str(stand_in) and linked and kept, f"claude {claude!r}, uv {uv!r}, real kept {kept}")


GROUPS = {"line": line_case, "lost": lost_case, "limit": limit_case, "light-named": named_case, "cost": cost_case, "merge": merge_case, "light-beside": light_case, "path": path_case, "sweep": sweep_case}


if __name__ == "__main__":
    sys.exit(replay_probe.run_case(__doc__, GROUPS, "resource-turns-", Turns, "resource turns"))
