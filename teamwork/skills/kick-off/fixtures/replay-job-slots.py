#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py in scratch repositories that share one Claude config, so one folder of job slots, with checks that record when they start and end.
Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, the seconds the run took, and exit 1 on any failure:
- `overlap`: of three `--hunks` sweeps started at once with 2 slots, at most 2 of their 12 jobs run at any moment, and each sweep prints its findings;
- `killed`: with 1 slot, a second run starts no check while the first holds it, and starts one within 5 s of the first being killed;
- `default`: with no count file, or one holding no number, half the CPU count of checks run at once, and with `0` one does;
- `nested`: with 1 slot, a sweep that a check runs finishes, its checks one at a time under the slot its parent holds;
- `waiting`: a run that waits 6 s for 8 held slots with 40 file descriptors to open starts no check, locks under 300 times and lists the processes once;
- `turn`: with 1 slot, a run of one check started beside a sweep of eight changed files with 8 jobs that reads the machine as idle, so it starts its jobs at once, gets in before that sweep's sixth job, the fourth of its revert jobs after its head check and trace;
- `ordered`: with the 1 slot held, three runs that take their tickets one after another run their checks in that order once it is freed, and none removes a ticket still being made;
- `siblings`: with 1 slot, three runs one check starts at once run their checks one at a time, and a run below one of those finishes;
- `stale`: a check that passed on a file changed while it waited for its slot, in the checkout or outside it, runs again once the file is changed back, that pass is replayed for the files it ran on and a failure is not, and no pass is kept for a check naming a folder outside;
- `patience`: a wait for a slot longer than `--timeout` fails no check, at the head or on a `--pass` sample;
- `small`: on a machine of one CPU, with no count file, a run runs its check;
- `limit`: a run that waits for a slot past `--run-timeout` starts no check while it waits, and runs it once the slot is free, since its limit leaves out that wait;
- `queued`: while another process holds a ticket in the slot folder's queue older than any a waiting run takes, a run starts no check though a slot is free, and removes that ticket once its holder is killed;
- `own-wait`: with 1 slot, a sweep's job that waits while another job of the same sweep holds the slot counts that wait toward `--run-timeout`, so the
  sweep ends naming its limit, while a sweep whose job waits for another process's hold that began as its own job ended leaves that wait out and finishes;
- `sampled`: a `--pass` run waiting for a held slot past `--run-timeout` runs its check the same way;
- `unwritable`: a run that cannot make the slot folder, or may not write in it, runs its check.

With no case named, the cases run CASES_AT_ONCE at a time, each a call of its own, since each keeps its own scratch folder and so its own slots; then it
prints each failing case's last lines and `FAIL <case>`, then `PASS` or `FAIL`.

usage: replay-job-slots.py [--case <name>]..."""
import concurrent.futures
import os
import pathlib
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
# appends `s <time> <pid>`, waits SECONDS or, given a file, until it exists, then appends `e <time> <pid>`; it reads each file of the folder it runs
# in, so a `--hunks` sweep's trace sees it reach each changed file and replays each revert through it
JOB = """import os, sys, time
for name in os.listdir("."):
    if os.path.isfile(name):
        open(name, "rb").read()
def note(kind):
    with open(sys.argv[1], "a") as log:
        log.write(f"{kind} {time.time()} {os.getpid()}\\n")
note("s")
if sys.argv[2].startswith("/"):
    while not os.path.exists(sys.argv[2]):
        time.sleep(0.05)
else:
    time.sleep(float(sys.argv[2]))
note("e")
print("ok")
"""
# a `sitecustomize` that notes each lock a process takes or tries in the file TEAMWORK_SLOT_LOCKS names
COUNT = """import os, sys
def hook(event, args):
    if event == "fcntl.flock":
        with open(os.environ["TEAMWORK_SLOT_LOCKS"], "a") as log:
            log.write("x")
sys.addaudithook(hook)
"""
# holds the lock on each slot file named, from a process that is no parent of the run under test
HOLD = """import fcntl, os, sys, time
held = [os.open(path, os.O_RDWR | os.O_CREAT, 0o600) for path in sys.argv[1:]]
for handle in held:
    fcntl.flock(handle, fcntl.LOCK_EX)
print("held", flush=True)
time.sleep(120)
"""

# a `sitecustomize` under which a run reads the machine as idle, so its load never holds a check back
IDLE = """import os
os.getloadavg = lambda: (0.0, 0.0, 0.0)
"""

class Slots:
    def __init__(self, work, count):
        self.box = replay_probe.Sandbox(work)
        self.work = self.box.work
        self.folder = self.box.config / "check-job-slots"
        if count is not None:
            self.folder.mkdir(parents=True)
            (self.folder / "count").write_text(count)
        self.job = replay_probe.write_text(self.work, "job.py", JOB)
        self.started = []

    def body(self, name, command, expect="ok"):
        return replay_probe.write_text(self.work, f"{name}.md", f"## Definition of done\n\n1. [check] **The job {name} prints {expect}**: `{command}` prints `{expect}`; on base nothing.\n")

    def check(self, name, seconds):
        """A task body whose one check is a job recording in `<name>.log`."""
        return self.body(name, f"python3 {self.job} {self.work / (name + '.log')} {seconds}")

    def changed(self, name, files=2):
        """A repository whose branch changes FILES files from `main`."""
        folder = self.box.init(self.work / name)
        for text, branch in (("one\n", ()), ("two\n", ("checkout", "-q", "-b", "change"))):
            if branch:
                self.box.git(*branch, cwd=folder)
            for file in (f"file-{number}.txt" for number in range(files)):
                (folder / file).write_text(text)
            self.box.git("add", "-A", cwd=folder)
            self.box.git("commit", "-q", "-m", text.strip(), cwd=folder)
        return folder

    def start(self, *argv, cwd=None, environment={}, **options):
        process = replay_probe.Group([sys.executable, str(SCRIPT), *map(str, argv)], cwd=cwd or self.box.repository, env={**self.box.environment, **environment},
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **options)
        self.started.append(process)
        return process

    def idle(self):
        """The environment of a run that reads the machine as idle, so it starts its jobs at once, each then waiting for a slot alone."""
        folder = self.work / "idle"
        folder.mkdir(exist_ok=True)
        (folder / "sitecustomize.py").write_text(IDLE)
        return {"PYTHONPATH": str(folder)}

    def hold(self, count, *names):
        """A process that is no parent of any run, holding slots 0 to COUNT - 1 and the files NAMES of the slot folder."""
        self.folder.mkdir(parents=True, exist_ok=True)
        holder = replay_probe.Group([sys.executable, "-c", HOLD, *(str(self.folder / str(name)) for name in (*range(count), *names))], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True)
        self.started.append(holder)
        holder.stdout.readline()
        return holder

    def notes(self, *names):
        """(kind, time, pid) of each line of the logs NAMES, in time order."""
        lines = [line.split() for name in names for path in [self.work / f"{name}.log"] if path.exists() for line in path.read_text().splitlines()]
        return sorted(((kind, float(moment), int(pid)) for kind, moment, pid in lines), key=lambda note: note[1])

    def wait(self, holds, seconds=20):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            if holds():
                return True
            time.sleep(0.05)
        return False

    def close(self):
        for process in self.started:
            if process.poll() is None:
                process.kill()
            process.communicate()
        # a check of a killed run is in a session of its own
        for kind, _, pid in self.notes(*(path.stem for path in self.work.glob("*.log"))):
            if kind == "s":
                try:
                    os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass


def most(notes):
    """The most jobs running at one moment."""
    running = highest = 0
    for kind, _, _ in notes:
        running += 1 if kind == "s" else -1
        highest = max(highest, running)
    return highest


def overlap(slots):
    names = ["a", "b", "c"]
    runs = [slots.start("--hunks", "--fresh", "--ref", "main", slots.check(name, 1), cwd=slots.changed("repo-" + name)) for name in names]
    said = [(run.communicate(timeout=50)[0], run.returncode) for run in runs]
    notes = slots.notes(*names)
    found = all(code == 1 and out.count(": unneeded hunk") == 2 for out, code in said)
    return found and len(notes) == 24 and most(notes) == 2, (most(notes), len(notes), said)


def killed(slots):
    first = slots.start(slots.check("first", 40))
    if not slots.wait(lambda: slots.notes("first")):
        return False, "the first check never started"
    second = slots.start(slots.check("second", 0))
    if slots.wait(lambda: slots.notes("second") or second.poll() is not None, 3):
        return False, "the second check started while the first held the only slot"
    os.kill(first.pid, signal.SIGKILL)
    moment = time.time()
    if not slots.wait(lambda: slots.notes("second"), 5):
        return False, "no second check within 5 s of the kill"
    return second.wait(timeout=20) == 0, (slots.notes("second")[0][1] - moment, second.communicate())


def default(slots):
    half = max(1, (os.cpu_count() or 1) // 2)
    seen = []
    for place, (count, wanted) in enumerate(((None, half), ("many", half), ("0", 1))):
        if count is not None:
            slots.folder.mkdir(parents=True, exist_ok=True)
            (slots.folder / "count").write_text(count)
        release = slots.work / f"release-{place}"
        names = [f"run-{place}-{number}" for number in range(wanted + 1)]
        runs = [slots.start(slots.check(name, release)) for name in names]
        slots.wait(lambda: len(slots.notes(*names)) >= wanted)
        slots.wait(lambda: len(slots.notes(*names)) > wanted, 2)
        seen.append((len(slots.notes(*names)), wanted))
        release.touch()
        codes = [run.wait(timeout=30) for run in runs]
        seen.append((codes.count(0), wanted + 1))
    return all(got == wanted for got, wanted in seen), seen


def nested(slots):
    folder = slots.changed("repo-inner")
    inner = slots.check("inner", 0.5)
    outer = slots.body("outer", f"cd {folder} && {sys.executable} {SCRIPT} --hunks --fresh --jobs 3 --ref main {inner} | grep -c 'unneeded hunk:' | sed s/2/PASS/", "PASS")
    run = slots.start(outer)
    out = run.communicate(timeout=40)
    notes = slots.notes("inner")
    return run.returncode == 0 and len(notes) == 8 and most(notes) == 1, (out, notes)


def waiting(slots):
    slots.hold(8)
    listed, locks = slots.work / "listed", slots.work / "locks"
    replay_probe.write_text(slots.box.bin, "ps", f"#!/bin/sh\necho >> '{listed}'\nexec /bin/ps \"$@\"\n").chmod(0o755)
    replay_probe.write_text(slots.work, "sitecustomize.py", COUNT)
    slots.box.environment.update(PYTHONPATH=str(slots.work), TEAMWORK_SLOT_LOCKS=str(locks))
    run = slots.start(slots.check("held", 0), preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (40, 40)))
    # the 6 s count from the run's first lock, since a loaded machine may take seconds to start it
    if not slots.wait(locks.exists, 60) or slots.wait(lambda: slots.notes("held") or run.poll() is not None, 6):
        return False, "the run took no lock, or the check started, or the run ended, while every slot was held"
    taken, calls = len(locks.read_text()), len(listed.read_text().splitlines())
    return 0 < taken < 300 and calls == 1, (taken, calls)


def turn(slots):
    long = slots.start("--hunks", "--fresh", "--jobs", "8", "--ref", "main", slots.check("long", 0.5), cwd=slots.changed("crowd", 8), environment=slots.idle())
    # the sweep runs its head check and its trace alone, then its revert jobs together, so the short run starts once those are waiting
    if not slots.wait(lambda: sum(kind == "s" for kind, _, _ in slots.notes("long")) >= 3, 30):
        return False, "the long sweep's revert jobs never started"
    short = slots.start(slots.check("short", 0))
    codes = short.wait(timeout=60), long.wait(timeout=60)
    moment = slots.notes("short")[0][1] if slots.notes("short") else float("inf")
    before = sum(kind == "s" and when < moment for kind, when, _ in slots.notes("long"))
    return codes[0] == 0 and codes[1] in (0, 1) and len(slots.notes("long")) >= 2 * 8 and before < 6, (codes, before, len(slots.notes("long")))


def ordered(slots):
    holder = slots.hold(1)
    draft = slots.folder / "queue" / ".draft"
    draft.parent.mkdir()
    draft.write_text("")
    runs = []
    for name in ("a", "b", "c"):
        runs.append(slots.start(slots.check(name, 0)))
        if not slots.wait(lambda: sum(not ticket.startswith(".") for ticket in os.listdir(draft.parent)) >= len(runs), 10):
            return False, f"run {name} took no ticket"
    holder.kill()
    codes = [run.wait(timeout=40) for run in runs]
    starts = [notes[0][1] if notes else float("inf") for notes in (slots.notes(name) for name in ("a", "b", "c"))]
    return codes == [0, 0, 0] and starts == sorted(starts) and draft.exists(), (codes, starts, draft.exists())


def siblings(slots):
    below = f"{sys.executable} {SCRIPT} {slots.check('below', 0.5)}"
    names = [slots.check("first", 1.5), slots.check("second", 1.5), slots.body("third", below)]
    script = replay_probe.write_text(slots.work, "many.sh", "".join(f"{sys.executable} {SCRIPT} {name} > /dev/null &\n" for name in names) + "wait\necho ok\n")
    run = slots.start(slots.body("outer", f"sh {script}"))
    out = run.communicate(timeout=40)[0]
    notes = slots.notes("first", "second", "below")
    return run.returncode == 0 and len(notes) == 6 and most(notes) == 1, (out, most(notes), len(notes))


def stale(slots):
    seen = []
    for name, data in (("inside", slots.box.repository / "data.txt"), ("outside", slots.work / "data.txt")):
        body = slots.body(name, f"cat {'data.txt' if name == 'inside' else data}")
        data.write_text("bad\n")
        holder = slots.hold(1)
        run = slots.start(body)
        if slots.wait(lambda: run.poll() is not None, 3):
            return False, "the run ended while the slot was held"
        data.write_text("ok\n")
        holder.kill()
        first = run.wait(timeout=20)
        runs = [first]
        for text in ("bad\n", "bad\n", "ok\n"):  # the pass is replayed for the files it ran on, a failure for none
            data.write_text(text)
            again = slots.start(body)
            out = again.communicate(timeout=20)[0]
            runs.append((again.returncode, "cached:" in out))
        seen.append(runs)
    passes = slots.box.repository / ".git" / "teamwork-passes"
    kept = len(list(passes.iterdir()))
    unkeyed = slots.start(slots.body("folder", f"ls -d {slots.work} > /dev/null && echo ok")).wait(timeout=20)
    seen.append((unkeyed, len(list(passes.iterdir())) - kept))  # no key holds what a folder outside has
    return seen == [[0, (1, False), (1, False), (0, True)]] * 2 + [(0, 0)], seen


def patience(slots):
    holder = slots.hold(1)
    run = slots.start("--timeout", "2", slots.check("patient", 0))
    ended = slots.wait(lambda: run.poll() is not None, 4)
    holder.kill()
    out = run.communicate(timeout=20)[0]
    holder = slots.hold(1)
    body = slots.check("piped", 0)
    body.write_text(body.read_text().replace("`python3", "`true | python3"))
    sample = slots.start("--timeout", "2", "--pass", f"1={replay_probe.write_text(slots.work, 'sample', 'ok')}", body)
    stopped = slots.wait(lambda: sample.poll() is not None, 4)
    holder.kill()
    said = sample.communicate(timeout=20)[0]
    return not (ended or stopped) and (run.returncode, sample.returncode) == (0, 0), (ended, stopped, out, said)


def small(slots):
    slots.box.environment["PYTHON_CPU_COUNT"] = "1"
    run = slots.start(slots.check("one", 0))
    out = run.communicate(timeout=20)
    return run.returncode == 0 and len(slots.notes("one")) == 2, out


def outwaited(slots, holder, run, name):
    """Whether RUN, waiting for the slot HOLDER holds past its 3 s limit, starts no check while it waits and runs NAME's check once the slot is free, with what it printed."""
    early = slots.wait(lambda: slots.notes(name) or run.poll() is not None, 5)
    holder.kill()
    out, said = run.communicate(timeout=20)
    return not early and run.returncode == 0 and len(slots.notes(name)) == 2, (early, run.returncode, out, said)


def limit(slots):
    holder = slots.hold(1)
    return outwaited(slots, holder, slots.start("--run-timeout", "3", slots.check("late", 0)), "late")


def queued(slots):
    (slots.folder / "queue").mkdir(parents=True)
    holder = slots.hold(0, "queue/0")
    run = slots.start(slots.check("queued", 0))
    ran = slots.wait(lambda: slots.notes("queued") or run.poll() is not None, 3)
    holder.kill()
    out = run.communicate(timeout=20)[0]
    return not ran and run.returncode == 0 and not (slots.folder / "queue" / "0").exists(), (ran, out)


# once per marker, starts a process of its own session that holds the slot file it names for SECONDS once it can, so the slot passes to it as the job ends
SPAWN = """import os, pathlib, subprocess, sys
marker, slot, seconds = sys.argv[1:]
if not os.path.exists(marker):
    pathlib.Path(marker).touch()
    hold = "import fcntl, os, sys, time; handle = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o600); fcntl.flock(handle, fcntl.LOCK_EX); time.sleep(float(sys.argv[2]))"
    subprocess.Popen([sys.executable, "-c", hold, slot, seconds], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("ok")
"""


def own_wait(slots):
    # read as idle, since a loaded machine would hold its second revert back before it waits for the slot; its head check, trace and first revert
    # take 30 s of the 36 s limit, so only the second revert's wait for the first passes it
    own = slots.start("--hunks", "--fresh", "--jobs", "2", "--run-timeout", "36", "--ref", "main", slots.check("own", 10), cwd=slots.changed("repo-own"),
                      environment=slots.idle())
    own_out = own.communicate(timeout=120)
    spawn = replay_probe.write_text(slots.work, "spawn.py", SPAWN)
    body = slots.body("foreign", f"python3 {spawn} {slots.work / 'spawned'} {slots.folder / '0'} 8")
    foreign = slots.start("--hunks", "--fresh", "--jobs", "1", "--run-timeout", "5", "--ref", "main", body, cwd=slots.changed("repo-foreign", files=1))
    foreign_out = foreign.communicate(timeout=120)
    return own.returncode == 1 and "passed its whole limit of 36 s" in own_out[1] and foreign.returncode == 1 and "passed its whole limit" not in foreign_out[1] \
        and "1 unneeded" in foreign_out[0], (own_out, foreign_out)


def sampled(slots):
    holder = slots.hold(1)
    body = slots.check("sampled", 0)
    body.write_text(body.read_text().replace("`python3", "`true | python3"))
    return outwaited(slots, holder, slots.start("--run-timeout", "3", "--pass", f"1={replay_probe.write_text(slots.work, 'sample', 'ok')}", body), "sampled")


def unwritable(slots):
    seen = []
    for name in ("file", "closed"):
        if name == "file":
            slots.folder.write_text("a file where the folder goes\n")
        else:
            slots.folder.unlink()
            slots.folder.mkdir(mode=0o500)
        run = slots.start(slots.check(name, 0))
        out = run.communicate(timeout=20)
        seen.append((run.returncode == 0 and len(slots.notes(name)) == 2, out))
    slots.folder.chmod(0o700)
    return all(holds for holds, _ in seen), seen


CASES_AT_ONCE = 4  # more cases at once on a loaded machine start a run too late for the waits a case times
CASES = {"overlap": ("2", overlap), "killed": ("1", killed), "default": (None, default), "nested": ("1", nested), "waiting": ("8", waiting), "small": (None, small), "turn": ("1", turn), "ordered": ("1", ordered), "siblings": ("1", siblings), "stale": ("1", stale), "patience": ("1", patience), "limit": ("1", limit), "queued": ("1", queued), "own-wait": ("1", own_wait), "sampled": ("1", sampled), "unwritable": (None, unwritable)}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    wrong = next((index for index in range(0, len(args), 2) if args[index] != "--case"), None)
    if wrong is not None or len(args) % 2:
        usage_parser.refuse_call(__doc__, "--case: wants its name" if wrong is None else usage_parser.misfit(args[wrong:]))
    began = time.monotonic()
    if not args:
        calls = concurrent.futures.ThreadPoolExecutor(CASES_AT_ONCE).map(lambda name: subprocess.run([sys.executable, __file__, "--case", name], capture_output=True, text=True), CASES)
        failed = []
        for name, done in zip(CASES, calls):
            if done.returncode:
                failed.append(name)
                print("\n".join((done.stdout + done.stderr).strip().splitlines()[-20:] + [f"FAIL {name}"]))
        print("FAIL" if failed else "PASS")
        print(f"run time: {time.monotonic() - began:.0f} s")
        return 1 if failed else 0
    cases = replay_probe.Cases(only=args[1::2])
    for name, (count, case) in CASES.items():
        if cases.wanted(name):
            with replay_probe.scratch() as work:
                slots = Slots(work, count)
                try:
                    cases.step(name, *case(slots))
                except Exception as error:
                    cases.step(name, False, repr(error))
                finally:
                    slots.close()
    code = cases.finish()
    print(f"run time: {time.monotonic() - began:.0f} s")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
