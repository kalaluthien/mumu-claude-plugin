#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay fixture runners started at once on a line of places of their own, as workers, judges and loops start them, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS runner places` or `FAIL runner places`; exit 1 on any failure:
- `bound`: of nine runners started at once `policy.RUNNER_PLACES` run together and no more, each other one says what it waits for, and all nine end, while one
  whole check's turn follows another (`nine`); each runs at nice 19, behind that check's 10 (`behind`);
- `freed`: a runner that waits for hung ones starts once one of them is killed by SIGKILL, and not before;
- `spared`: beside hung runners holding every place, one inside a whole check's turn, given an empty home and no Claude config as that check gives it, starts at once, says
  nothing and keeps that turn's nice value (`check`), and one of a check outside a turn starts at once at nice 19, since that check's slots bound it (`by-hand`), as do one that a runner with a place starts
  in a sandbox (`nested`), one of the session that mends a base fault (`mend`), also when it waited as the mend was named (`named-late`), one whose line cannot be
  written (`unwritable`) and a call that only prints usage (`usage`), while one inside a turn at another resource waits (`other-turn`), as do one of another session while
  that mend is open (`stranger`) and one of its session once the mend landed (`mended`);
- `criteria`: a check of `run-criteria.py` waits for a place before its command starts, and that command's runner asks for none (`waits`); inside a run that holds a place it waits for none (`inside`);
  its command's group ending as it is killed, which macOS refuses, is no fault (`refused-kill`);
  one asked to stop while it waits, and again while it handles that, ends without running the check (`stopped`), and so does the wait of a job thread, which no signal reaches (`thread`);
- `line`: the places are the same whatever HOME and CLAUDE_CONFIG_DIR a run is given.

usage: replay-runner-places.py [--case <name>]"""
import json
import os
import pathlib
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import policy  # noqa: E402
import replay_probe  # noqa: E402
import turns  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
WAIT = 60  # seconds a step may take before the case fails
# a runner that notes when it began, at which nice value, and when it ended: after a second, or once its release file is there
RUNNER = f'''import os, pathlib, subprocess, sys, time
sys.path.insert(0, {str(ROOT / "lib")!r})
import replay_probe
if "--help" in sys.argv:
    sys.exit(print("usage"))
log, name, release = sys.argv[1:4]
def note(what):
    with open(log, "a") as handle:
        handle.write(f"{{name}} {{what}}\\n")
note(f"start {{os.getpriority(os.PRIO_PROCESS, 0)}}")
if sys.argv[4:]:
    with replay_probe.scratch() as work:
        subprocess.run([sys.executable, *sys.argv[4:]], env=replay_probe.isolated(work) | {{"TEAMWORK_PLACES": os.environ["TEAMWORK_PLACES"]}})
elif release == "-":
    time.sleep(1)
while release != "-" and not os.path.exists(release):
    time.sleep(0.05)
note("end")
'''

# a `sitecustomize` that sends a second SIGTERM while a signal's handler, a function named `end`, holds the lock of the event it sets
AGAIN = '''import os, signal, sys, threading
real = threading.Event.set
def set_event(event):
    if sys._getframe(1).f_code.co_name == "end":
        with event._cond:
            os.kill(os.getpid(), signal.SIGTERM)
    real(event)
threading.Event.set = set_event
'''


class Runs:
    """Runners started in the scratch folder WORK, each noting its start and end in one log."""

    def __init__(self, work):
        self.work, self.log = work, replay_probe.write_text(work, "runs.log", "")
        self.sandbox = replay_probe.Sandbox(work)
        self.environment = {key: value for key, value in self.sandbox.environment.items() if key not in ("TEAMWORK_PLACE", turns.CHECK_RUNNER, "MACHINE_HELD")} | {"TEAMWORK_PLACES": str(work / "places")}  # never this runner's own place, nor the machine's line
        (work / "fixtures").mkdir()
        self.runner = replay_probe.write_text(work / "fixtures", "replay-toy.py", RUNNER)
        self.started = []

    def start(self, name, *more, release="-", wrap=lambda argv: argv, **variables):
        argv = wrap([sys.executable, str(self.runner), str(self.log), name, str(release), *more])
        self.started.append(run := replay_probe.Group(argv, cwd=self.sandbox.repository, env={**self.environment, **variables}, stdout=subprocess.DEVNULL, stderr=(self.work / f"{name}.err").open("w")))
        return run

    def fill(self):
        """A hung runner in each place, all started."""
        hung = [self.start(f"hung{n}", release=self.work / "never") for n in range(policy.RUNNER_PLACES)]
        if not self.until(lambda: len(self.notes()) == len(hung)):
            sys.exit(f"replay-runner-places: the places never filled: {self.notes()}")
        return hung

    def said(self, name):
        return (self.work / f"{name}.err").read_text()

    def notes(self):
        return self.log.read_text().splitlines()

    def begun(self, name):
        return any(line.startswith(f"{name} start") for line in self.notes())

    def waits(self, name):
        """Whether the runner NAME says it waits, and has not begun two looks later."""
        said = self.until(lambda: "waits for one of" in self.said(name) or self.begun(name))
        time.sleep(1.2)
        return said and not self.begun(name)

    def until(self, done, within=WAIT):
        end = time.monotonic() + within
        while not done() and time.monotonic() < end:
            time.sleep(0.05)
        return bool(done())

    def end(self):
        for run in self.started:
            run.kill()
            run.wait()


def bound_case(runs, cases):
    checks = 'for n in 1 2 3; do "$0" turn machine -- sleep 1 || exit 1; done'
    landing = subprocess.Popen(["sh", "-c", checks, str(SCRIPTS / "use-landing.py")], cwd=runs.sandbox.repository, env=runs.environment, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    nine = [runs.start(f"run{n}") for n in range(9)]
    ended = runs.until(lambda: all(run.poll() is not None for run in nine))
    codes, (_, refused) = [run.poll() for run in nine], landing.communicate(timeout=WAIT)
    now = most = 0
    for line in runs.notes():
        now += 1 if " start " in line else -1
        most = max(most, now)
    told = [runs.said(f"run{n}") for n in range(9)]
    waited = sum("replay-toy.py waits for one of" in said and "held by replay-toy.py (pid " in said for said in told)
    cases.step("nine", ended and codes == [0] * 9 and most == policy.RUNNER_PLACES and waited >= 9 - 2 * policy.RUNNER_PLACES and landing.returncode == 0,
               f"{codes}, {most} at once, {waited} said they wait, checks {landing.returncode} {refused}; {runs.notes()} {told}")
    values = {line.split()[-1] for line in runs.notes() if " start " in line}
    cases.step("behind", values == {"19"}, values)


def freed_case(runs, cases):
    hung = runs.fill()
    waiter = runs.start("waiter")
    waited = runs.waits("waiter")
    hung[1].send_signal(signal.SIGKILL)
    cases.step("freed", waited and runs.until(lambda: waiter.poll() is not None) and waiter.returncode == 0 and runs.begun("waiter"), f"{waited} {runs.notes()} {runs.said('waiter')}")


def spared_case(runs, cases):
    fault = runs.sandbox.repository / ".git" / "teamwork" / "landing-faults"

    def spared(name, run):
        return runs.until(lambda: run.poll() is not None, 20) and run.returncode == 0 and runs.begun(name) and not runs.said(name)

    def of_mender(name, named=True):
        go = runs.work / f"{name}.go"
        run = runs.start(name, wrap=lambda argv: replay_probe.as_claude(["/bin/sh", "-c", f'until [ -e {go} ]; do sleep 0.1; done; "$@"; exit $?', "sh", *argv], ["--name", "mender"], runs.work / "stand-in"))
        if named:
            name_mend(run)
        go.touch()
        return run

    def name_mend(run):
        (fault / "faults.json").write_text(json.dumps({"runners": {}, "mend": 7, "of": ["sick.py"], "named": time.time(), "session": run.pid}))
    outer = runs.start("outer", str(runs.runner), str(runs.log), "inner", "-", release=runs.work / "outer.go")
    runs.until(lambda: runs.begun("outer"))
    for n in range(policy.RUNNER_PLACES - 1):
        runs.start(f"hung{n}", release=runs.work / "never")
    runs.until(lambda: sum(" start " in note and "inner" not in note for note in runs.notes()) == policy.RUNNER_PLACES)
    (home := runs.work / "empty").mkdir()
    late = runs.start("late", str(runs.runner), str(runs.log), "deep", "-", wrap=lambda argv: [
        str(SCRIPTS / "use-landing.py"), "turn", policy.WHOLE_MACHINE, "--", "sh", "-c", f'echo "$MACHINE_HELD" > {runs.work}/held; exec "$@"', "sh", "env", "-u", "CLAUDE_CONFIG_DIR", f"HOME={home}", *argv])
    lowered = replay_probe.sh("nice", "-n", str(policy.TURN_NICE), sys.executable, "-c", "import os; print(os.getpriority(os.PRIO_PROCESS, 0))", cwd=ROOT, environment=runs.environment).stdout.strip()
    cases.step("check", spared("late", late) and "deep end" in runs.notes() and f"late start {lowered}" in runs.notes() and (runs.work / "held").read_text() == "1\n", f"{lowered}: {runs.notes()} {runs.said('late')}")
    cases.step("by-hand", spared("hand", runs.start("hand", CHECK_RUNNER="1")) and "hand start 19" in runs.notes(), f"{runs.notes()} {runs.said('hand')}")
    cases.step("unwritable", spared("barred", runs.start("barred", TEAMWORK_PLACES="/dev/null/places")), f"{runs.notes()} {runs.said('barred')}")
    cases.step("nested", runs.until(lambda: "inner end" in runs.notes()) and not runs.said("outer"), f"{runs.notes()} {runs.said('outer')}")
    cases.step("usage", subprocess.run([sys.executable, str(runs.runner), "--help"], cwd=runs.sandbox.repository, env=runs.environment, capture_output=True, timeout=20).stdout == b"usage\n")
    runs.start("cargo", wrap=lambda argv: [str(SCRIPTS / "use-landing.py"), "turn", "cargo", "--", "sh", "-c", f'echo "$MACHINE_HELD" > {runs.work}/other; exec "$@"', "sh", *argv])
    cases.step("other-turn", runs.waits("cargo") and (runs.work / "other").read_text() == "\n", f"{runs.notes()} {runs.said('cargo')}")
    fault.mkdir(parents=True)
    change = {"number": 7, "title": "Mend it", "body": "", "headRefName": "mend", "base": "main", "state": "OPEN", "verdicts": [], "createdAt": "2026-01-01T00:00:00Z"}
    runs.sandbox.put_change(7, change)
    cases.step("mend", spared("mender", of_mender("mender")), f"{runs.notes()} {runs.said('mender')}")
    runs.start("stranger")
    cases.step("stranger", runs.waits("stranger"), f"{runs.notes()} {runs.said('stranger')}")
    waiter = of_mender("waiter", named=False)
    waited = runs.waits("waiter")
    name_mend(waiter)
    cases.step("named-late", waited and runs.until(lambda: waiter.poll() is not None, 20) and "waiter end" in runs.notes(), f"{waited} {runs.notes()} {runs.said('waiter')}")
    runs.sandbox.put_change(7, {**change, "state": "CLOSED", "mergeOid": "0" * 40, "mergedAt": "2026-01-01T00:00:00Z"})
    of_mender("after")
    cases.step("mended", runs.waits("after"), f"{runs.notes()} {runs.said('after')}")


def criteria_case(runs, cases):
    hung = runs.fill()
    body = replay_probe.write_text(runs.work, "body.md", replay_probe.BODY.replace("`basename PASS` prints", f"`{sys.executable} {runs.runner} {runs.log} checked - && basename PASS` prints"))

    def ask(name, **variables):
        runs.started.append(run := replay_probe.Group([str(SCRIPTS / "run-criteria.py"), "run", str(body)], cwd=runs.sandbox.repository, env={**runs.environment, **variables},
                                                      stdout=subprocess.PIPE, stderr=(runs.work / f"{name}.err").open("w"), text=True))
        return run
    inside = ask("inside", TEAMWORK_PLACE="1")
    cases.step("inside", runs.until(lambda: inside.poll() is not None, 20) and inside.returncode == 0 and not runs.said("inside"), f"{inside.poll()} {runs.said('inside')} {runs.notes()}")
    runs.log.write_text("".join(line + "\n" for line in runs.notes() if not line.startswith("checked")))
    (site := runs.work / "site").mkdir()
    (again := runs.work / "again").mkdir()
    (again / "sitecustomize.py").write_text(AGAIN)
    (site / "sitecustomize.py").write_text("import os\ndef refused(*_):\n    raise PermissionError(1, 'Operation not permitted')\nos.killpg = refused\n")
    plain = replay_probe.write_text(runs.work, "plain.md", replay_probe.BODY)
    refused = subprocess.run([str(SCRIPTS / "run-criteria.py"), "run", str(plain)], cwd=runs.sandbox.repository, env={**runs.environment, "TEAMWORK_PLACE": "1", "PYTHONPATH": str(site)}, capture_output=True, text=True, timeout=WAIT)
    cases.step("refused-kill", refused.returncode == 0 and "Operation not permitted" not in refused.stdout + refused.stderr, f"{refused.returncode} {refused.stdout} {refused.stderr}")
    cut = ask("cut", PYTHONPATH=str(again))
    held = runs.until(lambda: "waits for one of" in runs.said("cut"))
    for pid in replay_probe.sh("pgrep", "-g", str(cut.pid), cwd=runs.work, environment=runs.environment).stdout.split():
        os.kill(int(pid), signal.SIGTERM)
    cases.step("stopped", held and runs.until(lambda: cut.poll() is not None, 20) and cut.returncode and not runs.begun("checked"), f"{held} {cut.poll()} {runs.said('cut')} {runs.notes()}")
    code = "import turns\nwith turns.place('a job thread', lambda: True): print('in')"
    thread = subprocess.run([sys.executable, "-c", code], cwd=runs.work, env={**runs.environment, "PYTHONPATH": str(ROOT / "lib")}, capture_output=True, text=True, timeout=WAIT)
    cases.step("thread", thread.stdout == "in\n", thread.stderr)
    asked = ask("checked")
    waited = runs.waits("checked")
    for one in hung[:1]:
        one.kill()
    out, _ = asked.communicate(timeout=WAIT)
    cases.step("waits", waited and asked.returncode == 0 and "checked end" in runs.notes() and runs.said("checked").count("waits for") == 1 and "waits for" not in out,
               f"{waited} {asked.returncode} {out} {runs.said('checked')} {runs.notes()}")


def line_case(runs, cases):
    clean = {key: value for key, value in runs.environment.items() if key != "TEAMWORK_PLACES"}
    seen = {replay_probe.sh(sys.executable, "-c", "import turns; print(turns.places_folder())", cwd=runs.work,
                            environment={**clean, "HOME": home, "CLAUDE_CONFIG_DIR": home, "PYTHONPATH": str(ROOT / "lib")}).stdout.strip() for home in ("/one", "/two")}
    cases.step("line", len(seen) == 1 and not next(iter(seen)).startswith(("/one", "/two")), seen)


GROUPS = {"bound": bound_case, "freed": freed_case, "spared": spared_case, "criteria": criteria_case, "line": line_case}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", GROUPS)
    cases = replay_probe.Cases("runner places")
    with replay_probe.scratch("runner-places-") as work:
        runs = Runs(work)
        try:
            GROUPS[args[1]](runs, cases)
        finally:
            runs.end()
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
