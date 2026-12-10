#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py with a temporary folder of its own and end it, or leave it stale files. Print `ok <case>` or `fail <case>: <detail>` per case,
then `PASS` or `FAIL`, and exit 1 on any failure:
- `term`, `hup`: a `--hunks` run sent SIGTERM, or SIGHUP, while the check of each revert sleeps exits 128 plus the signal's number within 30 s, leaving
  no `run-criteria-*` entry in the temporary folder and no sleeping check alive;
- `hup-ignored`: a run started with SIGHUP ignored, as `nohup` starts one, passes though sent SIGHUP;
- `late`: the SIGTERM handler of a run past its whole limit, whose `ps` call exits, still exits 143 and removes the run's temporary entries;
- `stale`: a run removes a folder and a file named with the pid of a process that ended, and a folder with no pid two days old, and keeps one named with a
  living pid, one with no pid written now and one of another name.

usage: replay-killed-run.py [killed | stale]"""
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
BODY = ("## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; before: nothing prints; after: it prints ok; meets: the caller's need.\n\n"
        "## Definition of done\n\n1. [check] **The probe prints ok when it runs**: `{command}` prints `ok`; on base nothing.\n")
SECONDS = 30


def main(args):
    if args not in ([], ["killed"], ["stale"]):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    cases = replay_probe.Cases()
    with replay_probe.scratch("killed-run-") as folder:
        sandbox = replay_probe.Sandbox(folder, commit=False)
        git, work = sandbox.git, sandbox.repository
        git("init", "-q", "-b", "main")
        (work / "a.txt").write_text("old\n")
        git("add", ".")
        git("commit", "-qm", "base")
        git("checkout", "-qb", "change")
        (work / "a.txt").write_text("new\n")
        git("commit", "-qam", "change")
        if args != ["stale"]:
            killed(cases, sandbox, folder)
        if args != ["killed"]:
            stale(cases, sandbox, folder)
    return cases.finish()


def until(done):
    end = time.monotonic() + SECONDS
    while not done() and time.monotonic() < end:
        time.sleep(0.05)
    return done()


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def start(sandbox, folder, name, command, *options):
    """(the running run-criteria.py on the check COMMAND, its temporary folder, its log), NAME telling its files apart."""
    temporary, body, log = folder / f"tmp-{name}", folder / f"{name}.md", folder / f"{name}.log"
    temporary.mkdir()
    body.write_text(BODY.format(command=command))
    return sandbox.start([sys.executable, SCRIPT, *options, body], log, TMPDIR=temporary), temporary, log


def end(process):
    try:
        return process.wait(timeout=SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        return None


def killed(cases, sandbox, folder):
    for name, number in (("term", signal.SIGTERM), ("hup", signal.SIGHUP)):
        marker = folder / f"{name}.pid"
        # the head passes at once and the revert sleeps, so the signal meets a run waiting on its thread pool
        command = f"if grep -q new a.txt; then echo ok; else echo $$ > {marker}; exec sleep 120; fi"
        process, temporary, log = start(sandbox, folder, name, command, "--hunks", "--ref", "main")
        began = until(lambda: marker.exists() and marker.read_text().strip())
        held = [path.name for path in temporary.glob("run-criteria-hunks-*")]
        process.send_signal(number)
        code = end(process)
        left = [path.name for path in temporary.glob("run-criteria-*")]
        sleeper = int(marker.read_text()) if began else None
        gone = bool(sleeper) and until(lambda: not alive(sleeper))
        cases.step(name, bool(began and held) and code == 128 + number and not left and gone, (code, held, left, gone, log.read_text()))
        if sleeper and not gone:
            os.kill(sleeper, signal.SIGKILL)
    marker = folder / "ignored.pid"
    before = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    process, _, log = start(sandbox, folder, "ignored", f"echo $$ > {marker}; sleep 2; echo ok")
    signal.signal(signal.SIGHUP, before)
    began = until(marker.exists)
    process.send_signal(signal.SIGHUP)
    code = end(process)
    cases.step("hup-ignored", began and code == 0, (code, log.read_text()))
    late(cases, folder)


LATE = """import importlib.util, os, pathlib, sys, tempfile, time
spec = importlib.util.spec_from_file_location("run_criteria", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.argv = sys.argv[:1]
spec.loader.exec_module(module)
module.run_limit, module.started = 1, time.monotonic() - 10**6
pathlib.Path(tempfile.gettempdir(), f"run-criteria-hunks-{os.getpid()}-late").mkdir()
module.end_on_signal(15, None)
"""


def late(cases, folder):
    # a signal past the run's limit is hard to time in a real run, so the handler is called in a process that loaded the script
    temporary = folder / "tmp-late"
    temporary.mkdir()
    done = subprocess.run([sys.executable, "-c", LATE, SCRIPT], capture_output=True, text=True, timeout=SECONDS, env=os.environ | {"TMPDIR": str(temporary)})
    left = [path.name for path in temporary.iterdir()]
    cases.step("late", done.returncode == 143 and not left, (done.returncode, left, done.stderr[-300:]))


def stale(cases, sandbox, folder):
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait(timeout=SECONDS)
    temporary = folder / "tmp-stale"
    temporary.mkdir()
    removed = [f"run-criteria-hunks-{ended.pid}-a", "run-criteria-hunks-abcd1234"]
    kept = [f"run-criteria-hunks-{os.getpid()}-b", "run-criteria-base-efgh5678", f"other-{ended.pid}-c"]
    for name in removed + kept:
        (temporary / name / "tree").mkdir(parents=True)
    removed.append(f"run-criteria-files-{ended.pid}-d")
    (temporary / removed[-1]).write_text("")
    old = time.time() - 2 * 86400
    os.utime(temporary / "run-criteria-hunks-abcd1234", (old, old))
    body = folder / "stale.md"
    body.write_text(BODY.format(command="echo ok"))
    done = sandbox.python(SCRIPT, body, TMPDIR=temporary)
    left = sorted(path.name for path in temporary.iterdir())
    cases.step("stale", done.returncode == 0 and left == sorted(kept), (done.returncode, left, done.stdout, done.stderr))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
