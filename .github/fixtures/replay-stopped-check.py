#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Kill `.github/check-repository.py` midway on a temporary git repository of four fixture runners, one passing, one failing, one waiting and one more, and read
what it leaves. Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `running`: while the check runs, its one file names the parts it did, the runner that passed, the one that failed with its failure, the waiting one as started and
  every runner as planned, and the check alone holds the file's lock;
- `stopped`: killed by SIGKILL, while the runner it started lives on, the file stays as it was and no process holds its lock;
- `goes-on`: the next check replays the runners that passed, runs the failed and the cut one, prints the failure, and removes its own file at its end;
- `old`: a file a stopped check left over a day ago goes at the next check, a younger one stays.

usage: replay-stopped-check.py"""
import fcntl
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
RUNNER = "import os, pathlib, sys, time\nstate = pathlib.Path(os.environ['PROBE_STATE'])\n(state / 'log').open('a').write('{name}\\n')\n{body}\nprint('PASS')\n"
BODIES = {"fail": "print('fail one: it broke'); print('FAIL'); sys.exit(1)", "more": "", "pass": "",
          "wait": "(state / 'held').write_text(str(os.getpid()))\nwhile (state / 'hold').exists():\n    time.sleep(0.02)"}
# the check on an idle machine, since a loaded one starts one runner at a time and the waiting one would keep the others from starting
IDLE = "import os, runpy, sys; os.getloadavg = lambda: (0.0, 0.0, 0.0); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
failed = []


def step(name, ok, detail=""):
    print(f"ok {name}" if ok else f"fail {name}: {' '.join(str(detail).split())[:1500]}", flush=True)
    if not ok:
        failed.append(name)


def until(done, seconds=120):
    end = time.monotonic() + seconds
    while not done() and time.monotonic() < end:
        time.sleep(0.05)
    return done()


def lives(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def held(path):
    with path.open() as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="stopped-check-") as folder:
        replay(pathlib.Path(folder).resolve())
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


def replay(folder):
    work, state = folder / "repo", folder / "state"
    state.mkdir()
    for name, body in BODIES.items():
        (work / name / "fixtures").mkdir(parents=True)
        (work / name / "fixtures" / f"replay-{name}.py").write_text(RUNNER.format(name=name, body=body))
    subprocess.run(["git", "init", "-q", "-b", "main", work], check=True)
    subprocess.run(["git", "-C", work, "add", "."], check=True)
    # job slots of its own, so its runners wait for none of the machine's
    slots = folder / "claude" / "check-job-slots"
    slots.mkdir(parents=True)
    (slots / "count").write_text("4")
    environment = {**os.environ, "PROBE_STATE": str(state), "CLAUDE_CONFIG_DIR": str(folder / "claude"), "TMPDIR": str(folder)}  # the killed check leaves its temporary folder
    runs, runner = work / ".git" / "check-repository-passes" / "runs", "{0}/fixtures/replay-{0}.py".format
    call = [sys.executable, "-c", IDLE, str(CHECK), str(work)]

    def records():
        return [json.loads(line) for path in runs.glob("*.jsonl") for line in path.read_text().splitlines()]

    def said():
        return {record["done"]: record for record in records() if "done" in record}

    (state / "hold").touch()
    process = subprocess.Popen(call, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ready = until(lambda: (state / "held").exists() and (state / "held").read_text() and {runner("pass"), runner("fail"), runner("more")} <= set(said()))
    if not ready:
        (state / "hold").unlink()
        process.wait()
        return step("running", False, "the check ended or stood still before its runners were done")
    path = next(runs.glob("*.jsonl"))
    found, done = records(), said()
    started = {record["start"] for record in found if "start" in record}
    planned = [item for record in found if "left" in record for item in record["left"]]
    step("running", held(path) and found[0]["run"] == "whole check" and found[0]["root"] == str(work) and found[0]["pid"] == process.pid and {"each file", "script calls"} <= set(done)
         and done[runner("pass")]["said"] == "pass" and done[runner("fail")]["said"] == "fail" and "fail one: it broke" in done[runner("fail")]["detail"]
         and runner("wait") in started - set(done) and {runner(name) for name in BODIES} <= set(planned), found)
    process.send_signal(signal.SIGKILL)
    process.wait()
    before, orphan = path.read_bytes(), int((state / "held").read_text())
    step("stopped", lives(orphan) and not held(path) and path.read_bytes() == before, (lives(orphan), held(path)))
    (state / "hold").unlink()
    until(lambda: not lives(orphan))
    (state / "log").unlink()
    ended = subprocess.run(call, env=environment, capture_output=True, text=True)
    ran = sorted((state / "log").read_text().split())
    step("goes-on", ran == ["fail", "wait"] and "(2 replayed)" in ended.stdout and "fail one: it broke" in ended.stdout and list(runs.glob("*.jsonl")) == [path], (ran, ended.stdout, ended.stderr))
    young = runs / "young.jsonl"
    young.write_bytes(before)
    for file, age in ((path, 90000), (young, 80000)):
        os.utime(file, (time.time() - age, time.time() - age))
    subprocess.run(call, env=environment, capture_output=True)
    step("old", list(runs.glob("*.jsonl")) == [young], list(runs.glob("*.jsonl")))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
