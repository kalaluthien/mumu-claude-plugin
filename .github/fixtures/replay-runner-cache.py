#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `.github/check-repository.py` on a temporary git repository of three plugins and `.github` whose fixture runners log each run, one of the plugins naming `.github`, each runner starting a Python child the check does not trace, so each keeps the plugin rule. Print `ok <case>`
or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `same-files-once`: a second run on the same files runs no runner and its summary counts all five replayed;
- `one-plugin-runs`: a change to one plugin's file runs that plugin's runners, the runner that names `.github` and the runner of `.github`, no other;
- `root-file-runs`: a change to a file at the root runs every runner;
- `github-runs-all`: a change under `.github/` runs every runner;
- `untracked-file-runs`: a file not yet added to git runs the runners of its plugin and the one naming `.github`;
- `claude-plugin-file-runs`: a change under `.claude-plugin/` runs every runner;
- `second-runner-runs`: a failing second runner of a plugin whose first runner passed is not hidden by it;
- `fresh-runs`: `--fresh` runs every runner on the same files;
- `fresh-named-runs`: `--fresh <runner>` runs only the runner named on the same files;
- `uv-header-replays`: a second run of the check started by its `uv` header, each in a new environment, replays a traced runner, one kept by the plugin rule and a skill script's passed step, runs its failed step again, runs both steps after a change to the skill's folder, and runs every runner and step when the same interpreter path reports another version;
- `no-git-runs`: a folder that is no git checkout runs every runner on every call and keeps no memory;
- `locked-git-dir-runs`: a git dir the run cannot write still runs every runner and prints a summary with 0 failures;
- `failure-runs`: a failing runner runs on every call, and its `fixture` line is printed each time;
- `only-named-runs`: `--only <runner>...` runs those runners afresh and nothing else, names one that fails, also one that fails only beside a copy of itself and while a script fails to list its steps, keeps no pass and leaves out a runner the root lacks;
- `only-bounded`: its copies are told how many cases to run at once, all together between one and four a core, and a runner alone is told none;
- `whole-bounded`: a runner of a whole check is told the cores over the job slots, rounded up, or the number its caller set, be the machine held for the check or not;
- `left-behind-passes`: a check whose runner leaves a process that still writes in the check's temporary folder ends with its summary and exit 0, and with exit 1 once that runner fails;
- `case-lines-shown`: the check prints the `fail <case>` line of a runner that failed a case and the error line of one that crashed after a case line;
- `skip-noted`: the `skip` line of a runner that passed is a `note` line of the check, which it does not fail, also when the pass is replayed, and none once the runner skips nothing, replayed or not.

usage: replay-runner-cache.py"""
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
# each runner starts a Python child without the check's trace, so the check cannot tell what it read and keeps the plugin rule
RUNNER = ("import os, pathlib, subprocess, sys\nopen(os.environ['RUNNERS_LOG'], 'a').write('{name}\\n')\n"
          "subprocess.run([sys.executable, '-c', 'pass'], env={{}}, check=True)\n"
          "sys.exit(1 if pathlib.Path('{name}', '{fail}').exists() else 0)\n")
# a skill script of two steps, the second failing
STEPPED = ("""\"\"\"Probe.\n\nusage: probe.py steps\"\"\"
import os, sys
if sys.argv[1:] == ["steps"]:
    print("one two")
elif sys.argv[1:] in (["one"], ["two"]):
    open(os.environ["RUNNERS_LOG"], "a").write(sys.argv[1] + "\\n")
    sys.exit(sys.argv[1] == "two")
""")
# runs the check named by its first argument as the same interpreter would after an upgrade in place
UPGRADED = "import runpy, sys; sys.version += ' upgraded'; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
# four processes write in the check's temporary folder, named by the first argument, while the check removes it, so one always does, and remove what is left of it
LEFT_BEHIND = """import itertools, os, pathlib, shutil, sys, time
folder, end = pathlib.Path(sys.argv[1]), time.monotonic() + 5
os.fork(), os.fork()
for n in itertools.count():
    try:
        (folder / f'late-{os.getpid()}-{n}').touch()
    except OSError:
        break
    if time.monotonic() > end:
        break
shutil.rmtree(folder, ignore_errors=True)
"""
results = {}


def step(name, ok, detail=""):
    print(f"ok {name}" if ok else f"fail {name}: {' '.join(str(detail).split())[:900]}", flush=True)
    results[name] = ok


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # a reader that stops at the first matching line ends this run quietly, not with a broken-pipe error
    work = pathlib.Path(tempfile.mkdtemp(prefix="runner-cache-"))
    log = work.parent / f"{work.name}-runs.log"
    os.environ.update(HOME=str(work), RUNNERS_LOG=str(log), GIT_AUTHOR_NAME="probe", GIT_AUTHOR_EMAIL="probe@example.com",
                      GIT_COMMITTER_NAME="probe", GIT_COMMITTER_EMAIL="probe@example.com")
    for name in ("alpha", "beta", "gamma"):
        (work / name / "fixtures").mkdir(parents=True)
        (work / name / "fixtures" / "replay-one.py").write_text(RUNNER.format(name=name, fail="fail") + ("# reads .github and every plugin\n" if name == "gamma" else ""))
        (work / name / "notes.txt").write_text("one\n")
    (work / "alpha" / "fixtures" / "replay-two.py").write_text(RUNNER.format(name="alpha", fail="fail-two").replace("'alpha\\n'", "'alpha-two\\n'"))
    (work / ".github").mkdir()
    (work / ".github" / "notes.txt").write_text("one\n")
    (work / ".github" / "fixtures").mkdir()
    (work / ".github" / "fixtures" / "replay-one.py").write_text(RUNNER.format(name="github", fail="fail"))
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=work, check=True)
    subprocess.run(["git", "add", "."], cwd=work, check=True)

    def call(*options):
        log.write_text("")
        done = subprocess.run([sys.executable, str(CHECK), *options, str(work)], capture_output=True, text=True)
        return done.stdout, sorted(log.read_text().split())

    call()
    out, ran = call()
    step("same-files-once", ran == [] and "5 replayed" in out, (ran, out))
    (work / "alpha" / "notes.txt").write_text("two\n")
    out, ran = call()
    step("one-plugin-runs", ran == ["alpha", "alpha-two", "gamma", "github"], (ran, out))
    (work / "notes.txt").write_text("one\n")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    out, ran = call()
    step("root-file-runs", ran == ["alpha", "alpha-two", "beta", "gamma", "github"], (ran, out))
    (work / ".github" / "notes.txt").write_text("two\n")
    out, ran = call()
    step("github-runs-all", ran == ["alpha", "alpha-two", "beta", "gamma", "github"], (ran, out))
    (work / "alpha" / "new.txt").write_text("one\n")
    out, ran = call()
    step("untracked-file-runs", ran == ["alpha", "alpha-two", "gamma", "github"], (ran, out))
    (work / ".claude-plugin").mkdir()
    (work / ".claude-plugin" / "notes.txt").write_text("one\n")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    out, ran = call()
    step("claude-plugin-file-runs", ran == ["alpha", "alpha-two", "beta", "gamma", "github"], (ran, out))
    (work / "alpha" / "fail-two").write_text("")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    call()
    out, ran = call()
    step("second-runner-runs", "fixture alpha/fixtures/replay-two.py: exit 1" in out and ran == ["alpha-two"], (ran, out))
    (work / "alpha" / "fail-two").unlink()
    out, ran = call("--fresh")
    step("fresh-runs", ran == ["alpha", "alpha-two", "beta", "gamma", "github"], (ran, out))
    out, ran = call("--fresh", "beta/fixtures/replay-one.py")
    step("fresh-named-runs", ran == ["beta"], (ran, out))
    (work / "beta" / "fail").write_text("")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    call()
    out, ran = call()
    step("failure-runs", ran == ["beta"] and "fixture beta/fixtures/replay-one.py: exit 1" in out, (ran, out))
    (work / "beta" / "fail").unlink()
    (work / "alpha" / "notes.txt").write_text("three\n")
    subprocess.run(["chmod", "-R", "a-w", str(work / ".git")], check=True)
    out, ran = call()
    subprocess.run(["chmod", "-R", "u+w", str(work / ".git")], check=True)
    step("locked-git-dir-runs", "0 failures" in out and "Traceback" not in out and ran == ["alpha", "alpha-two", "beta", "gamma", "github"], (ran, out))
    headed = pathlib.Path(tempfile.mkdtemp(prefix="runner-uv-"))
    (headed / "p" / "fixtures").mkdir(parents=True)
    (headed / "p" / "fixtures" / "replay-traced.py").write_text("print('PASS')\n")
    (headed / "p" / "fixtures" / "replay-untraced.py").write_text("import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'pass'], env={}, check=True)\n")
    (headed / "p" / "skills" / "s" / "scripts").mkdir(parents=True)
    (headed / "p" / "skills" / "s" / "scripts" / "probe.py").write_text(STEPPED)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=headed, check=True)
    subprocess.run(["git", "add", "."], cwd=headed, check=True)
    # this home hides uv's own Pythons, so uv is handed this one, and a cache of its own builds each environment offline
    uv = {**os.environ, "UV_PYTHON": os.path.realpath(sys.executable), "UV_CACHE_DIR": str(work.parent / f"{work.name}-uv"), "UV_OFFLINE": "1"}
    done, ran = [], []
    for note in ("", "", "two\n"):
        (headed / "p" / "skills" / "s" / "references").mkdir(exist_ok=True)
        (headed / "p" / "skills" / "s" / "references" / "notes.txt").write_text(note)
        subprocess.run(["git", "add", "."], cwd=headed, check=True)
        log.write_text("")
        done.append(subprocess.run([str(CHECK), str(headed)], env=uv, capture_output=True, text=True).stdout)
        ran.append(sorted(log.read_text().split()))
    log.write_text("")
    upgraded = subprocess.run([os.path.realpath(sys.executable), "-c", UPGRADED, str(CHECK), str(headed)], env=uv, capture_output=True, text=True).stdout
    step("uv-header-replays", "(3 replayed)" in done[1] and ran[1:] == [["two"], ["one", "two"]] and "(0 replayed)" in upgraded and sorted(log.read_text().split()) == ["one", "two"],
         (ran, done, upgraded))
    plain = work.parent / f"{work.name}-plain"
    shutil.copytree(work, plain, ignore=shutil.ignore_patterns(".git"))
    log.write_text("")
    done = [subprocess.run([sys.executable, str(CHECK), str(plain)], capture_output=True, text=True) for _ in range(2)]
    ran = sorted(log.read_text().split())
    step("no-git-runs", ran == sorted(["alpha", "alpha-two", "beta", "gamma", "github"] * 2) and not list(plain.rglob("check-repository-passes")), (ran, [d.stdout for d in done]))
    shown = pathlib.Path(tempfile.mkdtemp(prefix="runner-lines-"))
    (shown / "p" / "fixtures").mkdir(parents=True)
    (shown / "p" / "fixtures" / "replay-cases.py").write_text("print('ok first')\nprint('fail second: the count was 3')\nprint('FAIL third: a runner of the older form')\nprint('FAIL')\nraise SystemExit(1)\n")
    (shown / "p" / "fixtures" / "replay-crash.py").write_text("print('ok first', flush=True)\nraise RuntimeError('the sandbox broke')\n")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=shown, check=True)
    subprocess.run(["git", "add", "."], cwd=shown, check=True)
    out = subprocess.run([sys.executable, str(CHECK), str(shown)], capture_output=True, text=True).stdout
    step("case-lines-shown", "fail second: the count was 3" in out and "FAIL third: a runner of the older form" in out and "\n    FAIL\n" not in out and "RuntimeError: the sandbox broke" in out, out)
    crowd = shown / "crowd"
    (shown / "p" / "fixtures" / "replay-crowded.py").write_text(f"import os, time\ntry:\n    os.mkdir({str(crowd)!r})\nexcept FileExistsError:\n    raise SystemExit('two at once')\ntime.sleep(1)\nos.rmdir({str(crowd)!r})\n")
    (shown / "p" / "fixtures" / "replay-sound.py").write_text(f"open({str(shown / 'sound.log')!r}, 'a').write('ran ')\n")
    lister = shown / "p" / "skills" / "s" / "scripts" / "run-steps.py"
    lister.parent.mkdir(parents=True)
    lister.write_text('"""Run steps.\n\nusage: run-steps.py steps"""\nraise SystemExit("no steps today")\n')
    subprocess.run(["git", "add", "."], cwd=shown, check=True)
    names = [f"p/fixtures/replay-{name}.py" for name in ("crowded", "sound", "crash", "gone")]
    steps = "p/skills/s/scripts/run-steps.py steps"
    done = [subprocess.run([sys.executable, str(CHECK), "--only", *runners, str(shown)], capture_output=True, text=True) for runners in (names, names[1:2], names[1:2], [steps])]
    ran = (shown / "sound.log").read_text().split()
    step("only-named-runs", [one.returncode for one in done] == [1, 0, 0, 1] and [line for line in done[0].stdout.splitlines() if not line.startswith(" ")] == [
        f"fixture {names[0]}: exit 1, two at once", f"fixture {names[2]}: exit 1, ok first", "4 runners, 2 failed"] and f"fixture {steps}: exit 1" in done[3].stdout and len(ran) >= 6 and len(ran) % 3 == 0, ([one.stdout for one in done], ran))
    (shown / "p" / "fixtures" / "replay-told.py").write_text(f"import os\nopen({str(shown / 'told.log')!r}, 'a').write(os.environ.get('CHECK_CASES', 'none') + ' ')\n")
    subprocess.run(["git", "add", "."], cwd=shown, check=True)
    bare = {key: value for key, value in os.environ.items() if key not in ("CHECK_CASES", "MACHINE_HELD")}
    said = subprocess.run([sys.executable, str(CHECK), "--only", "p/fixtures/replay-told.py", str(shown)], env=bare, capture_output=True, text=True)
    alone, *told = (shown / "told.log").read_text().split()
    step("only-bounded", said.returncode == 0 and alone == "none" and "none" not in told and os.cpu_count() <= sum(map(int, told)) <= 4 * os.cpu_count(), (alone, told, said))
    (shown / "config" / "check-job-slots").mkdir(parents=True)
    (shown / "told.log").write_text("")
    for slots, given in ((max(1, os.cpu_count() - 1), {}), (1, {"MACHINE_HELD": "1"}), (1, {"CHECK_CASES": "7"})):
        (shown / "config" / "check-job-slots" / "count").write_text(str(slots))
        said = subprocess.run([sys.executable, str(CHECK), "--fresh", "p/fixtures/replay-told.py", str(shown)], env={**bare, "CLAUDE_CONFIG_DIR": str(shown / "config"), **given}, capture_output=True, text=True)
    told = (shown / "told.log").read_text().split()
    step("whole-bounded", told == [str(min(2, os.cpu_count())), str(os.cpu_count()), "7"], (told, said))
    left = pathlib.Path(tempfile.mkdtemp(prefix="runner-left-"))
    (left / "p" / "fixtures").mkdir(parents=True)
    leaver = left / "p" / "fixtures" / "replay-leaver.py"
    # the check puts its temporary folder first on PYTHONPATH; the writers get no environment, so none of them is traced into it
    leaver.write_text(f"import os, pathlib, subprocess, sys, time\nfolder = pathlib.Path(os.environ['PYTHONPATH'].split(os.pathsep)[0])\n"
                      f"subprocess.Popen([sys.executable, '-c', {LEFT_BEHIND!r}, str(folder)], env={{}}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)\n"
                      "while len({path.name.split('-')[1] for path in folder.glob('late-*')}) < 4:\n    time.sleep(0.01)\n")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=left, check=True)
    subprocess.run(["git", "add", "."], cwd=left, check=True)
    passed = subprocess.run([sys.executable, str(CHECK), str(left)], capture_output=True, text=True)
    leaver.write_text(leaver.read_text() + "sys.exit(1)\n")
    failed = subprocess.run([sys.executable, str(CHECK), str(left)], capture_output=True, text=True)
    step("left-behind-passes", (passed.returncode, failed.returncode) == (0, 1) and "1 fixture runners passed (0 replayed)" in passed.stdout and ", 0 failures" in passed.stdout and "fixture p/fixtures/replay-leaver.py: exit 1" in failed.stdout, (passed, failed))
    said = []
    for text in ("print('ok walls\\nskip: live: claude may not run here')\n", None, "print('ok walls')\n", None):
        if text:
            leaver.write_text(text)
        done = subprocess.run([sys.executable, str(CHECK), str(left)], capture_output=True, text=True)
        said.append((done.returncode, [line for line in done.stdout.splitlines() if line.startswith("note p/")], "(1 replayed)" in done.stdout))
    noted = ["note p/fixtures/replay-leaver.py: skip: live: claude may not run here"]
    step("skip-noted", said == [(0, noted, False), (0, noted, True), (0, [], False), (0, [], True)], said)
    print("PASS" if all(results.values()) else "FAIL")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="runner-cache-", ignore_cleanup_errors=True) as scratch:
        os.environ["TMPDIR"] = tempfile.tempdir = scratch  # so all this run and its checks make goes with it
        os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(scratch, "config")  # job slots of its own, or each check here would wait behind the machine's
        sys.exit(main(sys.argv[1:]))
