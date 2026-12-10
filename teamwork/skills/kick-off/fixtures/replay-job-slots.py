#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py in scratch repositories that share one Claude config, so one folder of job slots, with checks that record when they start and end.
Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, the seconds the run took, and exit 1 on any failure:
- `overlap`: of three `--hunks` sweeps started at once with 2 slots, at most 2 of their 12 jobs run at any moment, and each sweep prints its findings;
- `killed`: with 1 slot, a second run starts no check while the first holds it, and starts one within 5 s of the first being killed;
- `default`: with no count file, or one holding no number, half the CPU count of checks run at once, and with `0` one does;

With no case named, the cases run CASES_AT_ONCE at a time, each a call of its own, since each keeps its own scratch folder and so its own slots; then it
prints each failing case's last lines and `FAIL <case>`, then `PASS` or `FAIL`.

usage: replay-job-slots.py [--case <name>]..."""
import concurrent.futures
import os
import pathlib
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


CASES_AT_ONCE = 4  # more cases at once on a loaded machine start a run too late for the waits a case times
CASES = {"overlap": ("2", overlap), "killed": ("1", killed), "default": (None, default)}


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
