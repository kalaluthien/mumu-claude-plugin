#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay runs that were held up, that waited and that hung under limits of a few seconds, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-own-time.py [--case <name>]

- `kept`: readings of real runs beside 30 busy processes, fed to the clock: the sound ones, past the limit by the wall alone, are not ended (`sound-stays`), and each hang is, within a look of it (`hang-ends`);
  a look that comes late counts little, and the words give each figure (`late-look`)
- `late`: readings of a run at background QoS beside 12 busy processes that all go before it, of whose waits the system tells seconds later: past the limit by the clock that takes at most one look off, it stays (`told-late`);
  of a live process each thread that computes is read as one that wants a core, and none that sleeps, is suspended or stands idle (`want`)
- `late-hangs`: a hang is ended within its limit of the wall time and what it truly waited: one met just as it wakes (`wakes`), and one that sleeps after a wait told late, in one word (`after`), in two (`once`),
  by two processes that waited together, told in two looks or in one (`shared`, `together`), of many threads ready at once, at a look or between two (`threads`, `woken`), beside one told at once (`beside`), or after it computed (`computed`)
- `hangs`: a run that sleeps, polls or computes for ever is ended with all it started, by a message that gives its own time (`sleeps`, `polls`, `computes`), and so is one that waits for a child of its own that stands suspended (`stopped-child`);
  one suspended past its limit, a child of its own ended and not reaped, ends by itself (`suspended`)
- `waits`: a run whose wait for a place outlasts its limit ends by itself once let in, as a fixture's run and command, a criterion's check and a turn's command (`fixture`, `command`, `criterion`, `turn`), and as a command given no environment (`command bare`), and one that hangs after its wait for a turn is ended (`hung-after`)
- `callers`: a run suspended past its limit ends by itself as a criterion's check, a fixture's run, command and monitor, a turn's command, a merge's check and the check behind (`criterion`, `fixture`, `command`, `monitor line`, `monitor end`, `turn`, `merge`, `behind`);
  the next in line, at the resource or alone on the machine, does not pass its turn meanwhile (`not-passed`), and one that hangs is ended by words that give its time (`<name> hung`);
  the turns log keeps the own time of a command shorter than the marks (`logged`), a machine that slept ends no turn (`slept`), and the command of a frozen turn that the next passed is ended once its keeper goes on (`frozen`)
- `command`: `limit-run` hands a run its input, folder and environment and passes on its output and exit status, a signal's too (`passes-on`), with the Python environment the caller had active (`callers-python`) and the time it had only by `--tell` (`tells`); a run suspended or waiting for a turn past its limit
  ends by itself (`held-up`, `in-line`), a hang is ended with its tree and exit 124, by words that give its time (`hang`), so is one whose `limit-run` is stopped (`stopped`), and a call it cannot read or a program not there is told apart (`refused`)
- `criterion`: `run-criteria.py lint` names a `timeout` on a run and `limit-run`, exit 0 (`named`), and neither one by `limit-run`, a time that counts the wall, nor the word alone (`silent`), and reads what `limit-run` runs (`read-through`)"""
import concurrent.futures
import functools
import hashlib
import json
import os
import pathlib
import shlex
import subprocess
import sys
import threading
import time
import unittest.mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import own_time  # noqa: E402
import replay_probe  # noqa: E402

TRACES = pathlib.Path(__file__).resolve().parent / "own-time" / "traces.json"
LIMIT = 2  # seconds of its own time a run of this replay gets
# stays suspended, itself or with its process group, until a process of another group resumes it after so many seconds
SUSPENDED = """import os, signal, sys, time
seconds, whole = float(sys.argv[1]), sys.argv[2:] == ["group"]
send, target = (os.killpg, os.getpgid(0)) if whole else (os.kill, os.getpid())
if not os.fork():
    os.setsid()
    if not os.fork():
        for each in range(3):
            os.close(each)
        time.sleep(seconds)
        send(target, signal.SIGCONT)
    os._exit(0)
os.wait()
send(target, signal.SIGSTOP)
print("resumed")
"""
TOOL = 10  # seconds a tool gets in a merge's check, on top of the check's own, enough for a git beside a full machine


def fed(looks):
    """The clock told LOOKS, each a span and the readings at its end, until it reaches the limit."""
    clock = own_time.Clock(0)  # no process has this id's tree, so only the readings count
    clock.seen = looks[0][1]
    for span, rows in looks[1:]:
        if clock.own >= LIMIT:
            break
        clock.count(rows, span)
    return clock


def recorded():
    """The looks of each run kept, by its name."""
    return {name: [(span, {int(pid): own_time.Reading(*one) for pid, one in rows.items()}) for span, rows in trace] for name, trace in json.loads(TRACES.read_text()).items()}


def seen(pid, wanted):
    """How many threads of PID want a core, read until it is WANTED or ten seconds are over, since a full machine holds up a start."""
    for _ in range(200):
        if (count := own_time.reading(pid).want) == wanted:
            break
        time.sleep(0.05)
    return count


def late(_, cases):
    looks = recorded()["late"]
    clock, ran = fed(looks), looks[-1][1][0].ran
    cases.step("told-late", clock.wall > LIMIT and clock.own < ran + 1, (clock.told(), ran))
    read = {}
    for name, text in {"computes": "while [ $SECONDS -lt 60 ]; do :; done", "sleeps": "exec sleep 60", "suspended": "kill -STOP $$; while [ $SECONDS -lt 60 ]; do :; done"}.items():
        with replay_probe.Group(["/bin/sh", "-c", text]) as process:
            try:
                read[name] = seen(process.pid, int(name == "computes"))
            finally:
                process.kill()
    done = threading.Event()
    for name, target, args in (("idle", done.wait, ()), ("busy", hashlib.pbkdf2_hmac, ("sha256", b"", b"", 5_000_000))):  # the second computes without the lock of the interpreter
        started = [threading.Thread(target=target, args=args) for _ in range(3)]
        for thread in started:
            thread.start()
        read[name] = seen(os.getpid(), 1 if name == "idle" else 4)  # this thread reads, so it is one of them
        done.set()
        for thread in started:
            thread.join()
    cases.step("want", read == {"computes": 1, "sleeps": 0, "suspended": 0, "idle": 1, "busy": 4}, read)


def told(*steps):
    """Looks whose readings grow by STEPS, each a count of looks and, by process id, the seconds told ready and run in each, and how many of its threads want a core at its end; then the first process sleeps for ever."""
    looks, sums = [(own_time.LOOK, {pid: own_time.Reading(0.0, 0.0, False, 1) for pid in steps[0][1]})], {}
    for count, rows in (*steps, (100, {0: (0, 0, 0)})):
        for _ in range(count):
            for pid, (ready, ran, _) in rows.items():
                before = sums.get(pid, (0.0, 0.0))
                sums[pid] = before[0] + ready, before[1] + ran
            looks.append((own_time.LOOK, {pid: own_time.Reading(*sums[pid], False, want) for pid, (_, _, want) in rows.items()}))
    return looks


def late_hangs(_, cases):
    look = own_time.LOOK
    waits, part, silent = (look, 0, 1), (0.1 * look, 0, 1), (0, 0, 1)
    hangs = {  # by name: its looks and the seconds it truly waited
        "wakes": (told(*[(4, {0: (0, 0, 0)}), (1, {0: (0, 0, 1)})] * 20), 0),
        "after": (told((10, {0: silent}), (1, {0: (11 * look, 0, 1)})), 11 * look),
        "once": (told((5, {0: part}), (5, {0: silent}), (1, {0: (5 * look, 0, 1)})), 5.5 * look),
        "shared": (told((5, {0: part, 1: part}), (1, {0: (5.5 * look, 0, 1), 1: waits}), (1, {0: waits, 1: (5.5 * look, 0, 1)})), 7 * look),
        "together": (told((5, {0: part, 1: part}), (1, {0: (3 * look, 0, 1), 1: (3 * look, 0, 1)})), 4 * look),
        "threads": (told(*[(4, {0: (0.1 * look, 0.1 * look, 1)}), (1, {0: (8 * look, look, 8)}), (1, {0: (8 * look, look, 1)})] * 20), 5 * look),
        "woken": (told((5, {0: part}), (1, {0: (0, 0, 0)}), (1, {0: (3 * look, 0, 0)})), 1.5 * look),
        "beside": (told((5, {0: waits, 1: part}), (1, {0: waits, 1: (5.5 * look, 0, 1)})), 6 * look),
        "computed": (told((5, {0: (0.9 * look, 0.9 * look, 1)}), (1, {0: (5 * look, 0, 1)})), 1.5 * look)}
    for name, (looks, waited) in hangs.items():
        clock = fed(looks)
        cases.step(name, LIMIT <= clock.own and clock.wall <= LIMIT + waited + 1.5 * look, (clock.told(), round(clock.wall, 2), round(LIMIT + waited, 2)))


def kept(_, cases):
    ended = {}
    for name, looks in recorded().items():
        clock = fed(looks)
        wall = sum(span for span, _ in looks)
        ended[name] = clock.own >= LIMIT, wall > LIMIT, clock.own <= LIMIT + max(span for span, _ in looks), round(clock.own, 2), round(wall, 2)
    sound, hangs = [{name: ended[name] for name in names} for names in (("compute", "spawn"), ("sleeps", "polls", "spins"))]
    cases.step("sound-stays", all(late and not cut for cut, late, *_ in sound.values()), sound)
    clock = own_time.Clock(0)
    clock.count({}, 600)
    clock.waits = True
    clock.count({}, 3)
    cases.step("late-look", clock.told() == f"it had {own_time.GAP:.0f} s of its own in 603 s, was held up {600 - own_time.GAP:.0f} s and waited in line 3 s", clock.told())
    cases.step("hang-ends", all(cut and near for cut, _, near, *_ in hangs.values()), hangs)


def hangs(_, cases):
    for name, text in {"sleeps": "sleep 600", "polls": "while :; do /usr/bin/true; sleep 0.05; done", "computes": "while :; do :; done", "stopped-child": "exec sleep 600"}.items():
        stops = "kill -STOP $!; " if name == "stopped-child" else ""
        process = replay_probe.Group(["/bin/sh", "-c", f"sleep 600 & ({text}) & {stops}wait"])
        said, left = "", {}
        try:
            own_time.finish(process, LIMIT)
        except own_time.Spent as e:
            said = str(e)
            left = own_time.tree(process.pid)
        process.kill()
        process.wait()
        for _ in range(100):  # one whose parent was ended first is gone once the system takes it in
            if not (stay := [pid for pid in left if own_time.tree(pid)]):
                break
            time.sleep(0.05)
        cases.step(name, f"{LIMIT} seconds of its own time" in said and len(left) >= 3 and not stay, (said, stay))
    process = subprocess.Popen(["/bin/sh", "-c", 'true & exec "$@"', "sh", sys.executable, "-c", SUSPENDED, str(2 * LIMIT)], stdout=subprocess.PIPE, text=True)
    cases.step("suspended", own_time.finish(process, LIMIT)[0] == "resumed\n")


def asked(sandbox, code, *words, **variables):
    """What the Python CODE printed, run with WORDS and the plugin's modules in SANDBOX."""
    done = sandbox.python("-c", code, *words, **{"PYTHONPATH": ROOT / "lib", **variables})
    return done.stdout + done.stderr


def criterion(command):
    """Code that prints what `run-criteria.py` makes of COMMAND as a criterion's check."""
    return f"""import importlib.util, os
spec = importlib.util.spec_from_file_location("criteria", {str(ROOT / "skills" / "kick-off" / "scripts" / "run-criteria.py")!r})
criteria = importlib.util.module_from_spec(spec)
spec.loader.exec_module(criteria)
criteria.policy.CHECK_SECONDS = {LIMIT}
print(criteria.run_placed({command!r}, ".", dict(os.environ)))"""


def together(asks):
    """The answer of each of ASKS by its name, all asked at once."""
    with concurrent.futures.ThreadPoolExecutor(len(asks)) as pool:
        return dict(zip(asks, pool.map(lambda ask: ask(), asks.values())))


def waits(work, cases):
    sandbox = replay_probe.Sandbox(work)
    hung = f"""import subprocess, sys, own_time, turns
taken = subprocess.Popen([sys.executable, "-c", "import turns; turns.run('desk', ['sh', '-c', 'echo in; sleep {2 * LIMIT}'], False)"], stdout=subprocess.PIPE)
taken.stdout.read(1)  # the turn is another's now
inner = subprocess.Popen([sys.executable, "-c", "import turns; turns.run('desk', ['sleep', '600'], False)"])
try:
    own_time.finish(inner, {LIMIT}, waiting=turns.waits)
except own_time.Spent as e:
    turns.shell.stop_all(inner)
    print("ended", e.clock.waited > {LIMIT}, e, flush=True)"""
    # each of the machine's places is taken in a line of this case's own, by runs that hold none from what runs this replay
    python = ["env", "-u", "TEAMWORK_PLACE", "-u", "CHECK_RUNNER", sys.executable, "-c"]
    lines = {"TEAMWORK_PLACES": str(work / "places"), "PYTHONPATH": str(ROOT / "lib")}
    taken = f"""import contextlib, time, policy, turns
with contextlib.ExitStack() as all:
    for at in range(policy.RUNNER_PLACES):
        all.enter_context(turns.place(f"holder{{at}}.py"))
    print("taken", flush=True)
    time.sleep({3 * LIMIT})"""
    waiter = [*python, "import turns\nwith turns.place('waiter.py'):\n    print('let in')"]
    with subprocess.Popen([*python, taken], cwd=sandbox.repository, env={**sandbox.environment, **lines}, stdout=subprocess.PIPE, text=True) as holder:
        holder.stdout.readline()
        said = together({
            "fixture": lambda: str(sandbox.run(waiter, timeout=LIMIT, **lines)),
            "command": lambda: str(replay_probe.sh(*waiter, cwd=sandbox.repository, environment={**sandbox.environment, **lines}, timeout=LIMIT)),
            "criterion": lambda: asked(sandbox, criterion(shlex.join(waiter)), **lines),
            "turn": lambda: asked(sandbox, f"import turns; print(turns.run('shelf', {waiter!r}, False))", **lines, TEAMWORK_TURN_LIMIT=LIMIT),
            "hung-after": lambda: asked(sandbox, hung)})
    ended = said.pop("hung-after")
    for name, each in said.items():
        cases.step(name, "let in" in each and "waits for one of" in each and "its own" not in each, each)
    # a command given no environment waits in a line that this process's own names
    turn = lambda text: [sys.executable, "-c", f"import turns; turns.run('bench', ['sh', '-c', {text!r}], False)"]
    with unittest.mock.patch.dict(os.environ, {**sandbox.environment, "PYTHONPATH": str(ROOT / "lib")}, clear=True), \
         subprocess.Popen(turn(f"echo in; sleep {2 * LIMIT}"), cwd=sandbox.repository, stdout=subprocess.PIPE, text=True) as holder:
        holder.stdout.readline()
        bare = replay_probe.sh(*turn("echo let in"), cwd=sandbox.repository, environment=None, timeout=LIMIT)
    cases.step("command bare", "let in" in bare.stdout and "waits for bench" in bare.stderr, bare)
    cases.step("hung-after", "ended True" in ended and f"{LIMIT} seconds of its own time" in ended, ended)


def logged(sandbox):
    return [json.loads(line) for line in (sandbox.config / "teamwork" / "turns" / ".log.jsonl").read_text().splitlines()]


def turns(work, cases):
    work.mkdir()
    sandbox = replay_probe.Sandbox(work)
    asked(sandbox, f"import turns; turns.run('desk', {[sys.executable, '-c', SUSPENDED, str(2 * LIMIT)]!r}, False)")
    row = logged(sandbox)[0]
    cases.step("logged", row["own"] <= LIMIT < 2 * LIMIT <= row["ran"], row)
    slept = f"""import threading, time, turns
real = time.time
threading.Timer(1, lambda: setattr(time, "time", lambda: real() + 9999)).start()  # as a sleep moves the time of day alone
seen = []
threading.Timer(1.5, lambda: seen.append(turns.outlasted(turns.under_way()[0]))).start()  # as the next in line asks
print("ended", turns.run("desk", ["sleep", "3"], False), "passed", seen)"""
    said = asked(sandbox, slept, TEAMWORK_TURN_LIMIT=60)
    cases.step("slept", "ended 0 passed [False]" in said, said)
    limit = 12  # so far past what a late look counts that the clock alone would let the command end by itself
    frozen = f"""import os, signal, subprocess, sys, turns
keeper = subprocess.Popen([sys.executable, "-c", "import turns; turns.GRACE = 0; print(turns.run('desk', ['sh', '-c', 'echo in; exec sleep {limit + 3}'], False))"], stdout=subprocess.PIPE, text=True)
keeper.stdout.readline()  # its command runs
os.kill(keeper.pid, signal.SIGSTOP)
print("next", turns.run("desk", ["true"], False))
os.kill(keeper.pid, signal.SIGCONT)
print("keeper", keeper.communicate()[0])"""
    said = asked(sandbox, frozen, TEAMWORK_TURN_LIMIT=limit)
    cases.step("frozen", "next 0" in said and "keeper 124" in said, said)


def callers(work, cases):
    sandbox = replay_probe.Sandbox(work)
    script = replay_probe.write_text(work, "suspended.py", SUSPENDED)
    alone, group = ([sys.executable, str(script), str(2 * LIMIT), *more] for more in ((), ("group",)))
    done = sandbox.run(group, timeout=LIMIT)
    cases.step("fixture", done.returncode == 0 and "resumed" in done.stdout, done)
    done = sandbox.run(["sleep", "600"], timeout=LIMIT)
    cases.step("fixture hung", done.returncode is None and "s of its own in" in done.stderr, done)
    cases.step("command", "resumed" in replay_probe.sh(*alone, cwd=work, environment=sandbox.environment, timeout=LIMIT).stdout)
    for name, asks in (("line", lambda monitor: monitor.until(lambda: "resumed" in monitor.text(), LIMIT)), ("end", lambda monitor: monitor.end(LIMIT) == 0)):
        with replay_probe.Monitor(sandbox, group, None, work / f"{name}.log", {}) as monitor:
            cases.step(f"monitor {name}", asks(monitor), monitor.text())
    said = asked(sandbox, criterion(shlex.join(alone)))
    cases.step("criterion", "(0, 'resumed')" in said, said)
    said = asked(sandbox, criterion("sleep 600"))
    cases.step("criterion hung", f"(None, 'timed out after {LIMIT} s of its own time" in said and "s of its own in" in said, said)
    # beside a turn that is suspended past its limit, one asks for the same resource and one to be alone on the machine
    turn = f"""import subprocess, sys, turns
turns.GRACE = 0
held = "import turns; turns.GRACE = 0; turns.MARKS = 0; print(turns.run('desk', {alone!r}, False), flush=True)"
first = subprocess.Popen([sys.executable, "-c", held], stdout=subprocess.PIPE, text=True)
while not any(one["turn"] for one in turns.under_way()):
    pass
others = [subprocess.Popen([sys.executable, "-c", f"import turns; turns.GRACE = 0; turns.run({{resource!r}}, ['true'], {{lone}})"]) for resource, lone in (("desk", False), ("shelf", True))]
print(first.communicate()[0].split(), [other.wait() for other in others])"""
    said = asked(sandbox, turn, TEAMWORK_TURN_LIMIT=LIMIT)
    cases.step("turn", "['resumed', '0'] [0, 0]" in said, said)
    rows = logged(sandbox)
    cases.step("not-passed", [row["ran"] > LIMIT for row in rows] == [True, False, False], rows)
    said = asked(sandbox, "import turns; print(turns.run('desk', ['sleep', '600'], False))", TEAMWORK_TURN_LIMIT=LIMIT)
    cases.step("turn hung", "124" in said and "s of its own in" in said, said)
    longer = [sys.executable, str(script), str(2 * (LIMIT + TOOL))]
    hook = f"""import pathlib, sys, landing, turns
pathlib.Path(".github").mkdir(exist_ok=True)
pathlib.Path(".github/check-merge.py").write_text(f"import os\\nargv = {{sys.argv[2:]!r}}\\nos.execvp(argv[0], argv)\\n")
landing.git("add", ".github"), landing.git("commit", "-qm", "a check")
head, told = landing.git("rev-parse", "HEAD").stdout.strip(), []
with turns.hold("machine", "a-worker", ["check"], 600) as machine:
    machine.holds.append(told.append)
    try:
        said = landing.run_hook(None, head, head, machine, started=getattr(landing, sys.argv[1], None)).stdout.split()
    except Exception as e:
        said = e
    print("answered", said, "held", bool(told) and told[-1] > {LIMIT + TOOL}, "anew", not machine.lost_time)"""

    def answered(name, started, argv):
        folder = work / name.replace(" ", "-")
        folder.mkdir()
        return asked(replay_probe.Sandbox(folder), hook, started, *argv, TEAMWORK_CHECK_SECONDS=LIMIT, TEAMWORK_TOOL_TIMEOUT=TOOL)
    said = together({name: functools.partial(answered, name, started, argv) for name, started, argv in
                     (("merge", "none", longer), ("behind", "yielding", longer), ("merge hung", "none", ["sleep", "600"]), ("behind hung", "yielding", ["sleep", "600"]))})
    for name, each in said.items():
        cases.step(name, "s of its own in" in each if name.endswith("hung") else "answered ['resumed'] held True anew True" in each, each)
    turns(work / "turns", cases)


def limited(*words, **options):
    """What `limit-run WORDS` answers."""
    return subprocess.run([ROOT / "bin" / "limit-run", *map(str, words)], capture_output=True, text=True, **options)


def command(work, cases):
    sandbox = replay_probe.Sandbox(work)
    where = {"cwd": sandbox.repository, "env": {**sandbox.environment, "PYTHONPATH": str(ROOT / "lib"), "LIMIT_PROBE": "kept"}}
    script = 'read line; echo "$line $LIMIT_PROBE $PWD"; echo aside >&2; exit 3'
    said, killed = limited(60, "--", "sh", "-c", script, input="word\n", **where), limited(60, "--", "sh", "-c", "kill -9 $$", **where)
    cases.step("passes-on", (said.returncode, said.stdout, said.stderr) == (3, f"word kept {sandbox.repository.resolve()}\n", "aside\n") and killed.returncode == 137, (said, killed))
    venv = work / "venv" / "bin"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv.parent], check=True)
    active = {**where, "env": {**where["env"], "VIRTUAL_ENV": str(work / "venv"), "PATH": f"{venv}{os.pathsep}{where['env']['PATH']}"}}
    seen = limited(60, "--", "sh", "-c", 'echo "$VIRTUAL_ENV ${PATH%%:*}"', **active)
    cases.step("callers-python", seen.stdout == f"{work / 'venv'} {venv}\n", seen)
    told = limited("--tell", 60, "--", "sleep", "1", **where)
    cases.step("tells", told.returncode == 0 and "it had 1 s of its own in 1 s" in told.stderr, told)
    turn = lambda text: [sys.executable, "-c", f"import turns; turns.run('desk', ['sh', '-c', {text!r}], False)"]
    with subprocess.Popen(turn(f"echo in; sleep {3 * LIMIT}"), stdout=subprocess.PIPE, text=True, **where) as holder:
        holder.stdout.readline()
        answers = together({"held-up": lambda: limited(LIMIT, "--", sys.executable, "-c", SUSPENDED, 2 * LIMIT, **where), "in-line": lambda: limited(LIMIT, "--", *turn("echo let in"), **where)})
    cases.step("held-up", answers["held-up"].returncode == 0 and answers["held-up"].stdout == "resumed\n", answers)
    cases.step("in-line", answers["in-line"].returncode == 0 and "let in" in answers["in-line"].stdout, answers)

    tree = "sleep 600 >/dev/null 2>&1 & echo $!; echo $$; wait"  # one left alive holds no output open, so `gone` sees it

    def gone(printed):
        pids = [int(pid) for pid in printed.split()]
        for _ in range(100):
            if not any(own_time.tree(pid) for pid in pids):
                return len(pids) == 2
            time.sleep(0.05)
        return False
    began = time.monotonic()
    hung = limited(LIMIT, "--", "sh", "-c", tree, **where)
    cases.step("hang", hung.returncode == 124 and f"its limit of {LIMIT} s of its own time: it had {LIMIT} s" in hung.stderr and time.monotonic() - began >= LIMIT and gone(hung.stdout), hung)
    with subprocess.Popen([ROOT / "bin" / "limit-run", "600", "--", "sh", "-c", tree], stdout=subprocess.PIPE, text=True, **where) as stopped:
        pids = stopped.stdout.readline() + stopped.stdout.readline()
        stopped.terminate()
    cases.step("stopped", stopped.returncode == 143 and gone(pids), (stopped.returncode, pids))
    calls = [limited(*words, **where) for words in ((), ("0", "--", "true"), ("nan", "--", "true"), ("5",), ("5", "--", str(work / "gone")), ("5", "--", str(replay_probe.write_text(work, "plain", ""))))]
    cases.step("refused", [each.returncode for each in calls] == [2, 2, 2, 2, 127, 126] and not any(each.stdout for each in calls), calls)


def bare(work, cases):
    def lint(command, rest=""):
        body = replay_probe.write_text(work, "body.md", f"## Goal\n\nA probe.\n\nPath: caller: a worker\n\n## Definition of done\n\n1. [check] **A probe answers in its time**: `{command}` prints `PASS`; on base `FAIL`{rest}. covers: `lib`\n")
        done = subprocess.run([sys.executable, ROOT / "skills" / "kick-off" / "scripts" / "run-criteria.py", "lint", body], cwd=ROOT, capture_output=True, text=True)
        return done.returncode, done.stdout
    ends = " && echo PASS || echo FAIL"
    named = [lint(text + ends) for text in ("timeout 60 ./probe", "/usr/bin/timeout -k 5 60 ./probe", "timeout -s KILL 60 ./probe", "sh -c 'gtimeout 60s ./probe'", "timeout 60 ./probe wall")] + [lint("timeout 60 ./probe" + ends, "; it asks the firewall")]
    cases.step("named", all(code == 0 and "1: bare timeout\n" in said and "limit-run <seconds>" in said for code, said in named), named)
    silent = [lint("limit-run 60 -- ./probe" + ends), lint("timeout 2 ./probe" + ends, "; the answer comes in 2 s of the wall time"), lint("./probe --timeout 60" + ends), lint("./replay-timeout 60" + ends)]
    cases.step("silent", silent == [(0, "")] * 4, silent)
    read = [lint(f"{lead} grep -c word notes" + ends) for lead in ("limit-run 60 --", "limit-run --tell 0.5 --")]
    cases.step("read-through", all(code == 1 and "1: text scan" in said for code, said in read), read)


CASES = {"command": command, "criterion": bare, "kept": kept, "late": late, "late-hangs": late_hangs, "hangs": hangs, "waits": waits, "callers": callers}


def main():
    name = replay_probe.one_case(__doc__, CASES)
    cases = replay_probe.Cases()
    with replay_probe.scratch("own-time-") as work:
        CASES[name](work, cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
