#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Stop `run-criteria.py sweep`, `run` and `base` at several points on a temporary git repository, start them again and read their progress meanwhile. Print
`ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure.
`resume`:
- `kill-<n>`, `term-<n>`: a sweep ended by SIGKILL or SIGTERM as its n-th check runs prints, started again, what an unbroken sweep prints, and runs again no check that
  had finished, by a log each check writes outside its clone;
- `term-early`: one ended by SIGTERM just after a check gave its verdict prints that too, and runs again no check that passed;
- `twice`: a sweep stopped twice goes on from what both left.
`sound`:
- `head`, `base`, `criterion`, `option`, `library`, `code`: after a change of one of them the next sweep runs every check;
- `finished`: a sweep after a finished one runs every check;
- `moved-base`: a check that reads the base branch, moved after the stop, sees it where the stopped sweep saw it;
- `gone-ref`: a ref of the stopped sweep whose object is gone makes the next one start anew;
- `no-verdict`: a check that is unclear, killed or past its time leaves no kept verdict, and neither does a fail within a moment of the signal, which a pass outlives;
- `paid`: a check saying `paid: 3` runs three times over both sweeps;
- `paid-cut`: where the one paid run of a check was cut short at the head, the next sweep says the check could not be judged and names what only it needs `not swept`, never unneeded;
- `unjudged`: a check unclear at the head judges no revert, so a hunk only it fails without is named `not swept`, neither needed nor unneeded;
- `failed-head`: beside one that fails at the head, a hunk no other check needs is still named unneeded;
- `live`: the verdict on a live session's stage is not kept;
- `none-pass`: a sweep of checks that all fail at the head says that nothing was swept and exits 1;
- `between`: a `--since` sweep and one of another body between a stopped sweep and its next start leave what the stopped one kept.
`progress`:
- `during`: while a sweep runs, `progress` names what is done, running and left, and changes no byte of its file;
- `stopped-<n>`: a sweep killed at each of three points reads as stopped and partial, with what it finished and what it cut short;
- `child`: a sweep killed while its check lives on reads as stopped;
- `torn`: a record its writer's end cut short is passed over, by `progress` and by the next sweep;
- `run`, `base`: each shows its criteria while it runs, and leaves no file at its end;
- `beside`: a second sweep of the same name while the first runs answers whole and keeps apart;
- `other-tool`: a file another tool writes beside its own data is read too;
- `old`: a stopped run a day old goes at the next run, a younger one stays;
- `none`: with no file it says so.

usage: replay-stopped-run.py [--case <resume | sound | progress>]"""
import json
import os
import pathlib
import shutil
import signal
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BODY = ("A summary of the probe.\n\n## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; meets: the caller\n\n## Definition of done\n\n"
        "1. [check] **The first file says new when it is read**: `{command} a` prints `PASS`; on base `FAIL`{more}.\n"
        "2. [check] **The second file says new when it is read**: `{command} b` prints `PASS`; on base `FAIL`.\n")
# logs what it reads, waits while the gate stands when it is the HOLD-th to come or a later one, by its own place in `order`, then passes when the file named by its argument says new
CHECK = """import os, pathlib, sys, time
state = pathlib.Path(os.environ.get("TEAMWORK_PROBE_STATE") or sys.argv[1])
seen = sys.argv[2] + " " + " ".join(pathlib.Path(name).read_text().strip().replace("\\n", "+") for name in ("a", "b", "c"))
with (state / "log").open("a") as log:
    log.write(seen + "\\n")
with (state / "order").open("a") as order:
    order.write(f"{os.getpid()}\\n")
hold = state / "hold"
if hold.exists() and (state / "order").read_text().split().index(str(os.getpid())) + 1 >= int(hold.read_text()):
    try:
        with (state / "held").open("x") as held:
            held.write(str(os.getpid()))
    except FileExistsError:
        pass
    while hold.exists():
        time.sleep(0.02)
print("PASS" if "new" in pathlib.Path(sys.argv[2]).read_text() else "FAIL")
"""


class Probe:
    """A repository whose change touches a, b and the two hunks of c, and the state its checks write outside every clone."""

    def __init__(self, folder):
        self.box = replay_probe.Sandbox(folder, commit=False)
        self.folder, self.work, self.git = folder, self.box.repository, self.box.git
        self.state = folder / "state"
        self.state.mkdir()
        (self.work / "check.py").write_text(CHECK)
        self.write("old", "1\n2\n3\n4\n5\n")
        self.git("checkout", "-q", "-b", "change")
        self.write("new", "X\n2\n3\n4\nY\n")
        self.runs = self.work / ".git" / "teamwork" / "runs"

    def write(self, word, third):
        for name, text in (("a", word + "\n"), ("b", word + "\n"), ("c", third)):
            (self.work / name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", word)

    def body(self, more="", command=None):
        return replay_probe.write_text(self.folder, "body.md", BODY.format(command=command or f"python3 check.py {self.state}", more=more))

    def log(self):
        path = self.state / "log"
        return path.read_text().splitlines() if path.exists() else []

    def fresh(self):
        for name in ("log", "order", "hold", "held"):
            (self.state / name).unlink(missing_ok=True)

    def call(self, *words, script=SCRIPT, **options):
        done = self.box.python(script, *words, cwd=self.work, **options)
        return done.returncode, done.stdout

    def sweep(self, body, *options):
        return self.call("sweep", "--ref", "main", *options, body)

    def until(self, done):
        end = time.monotonic() + 60
        while not done() and time.monotonic() < end:
            time.sleep(0.02)
        return done()

    def start(self, at, body, *words):
        """A run of WORDS, a sweep by default, whose AT-th check waits, and the pid of that run."""
        self.fresh()
        (self.state / "hold").write_text(str(at))
        process = self.box.start([sys.executable, SCRIPT, *(words or ("sweep", "--ref", "main")), body], self.folder / "run.log", cwd=self.work)
        self.until(lambda: (self.state / "held").exists() and (self.state / "held").read_text())
        heads = [head_of(path) for path in self.runs.glob("*.jsonl")]
        return process, heads[0]["pid"] if heads else None

    def kept(self):
        """The verdicts the runs of the folder kept."""
        return {record["kept"] for path in self.runs.glob("*.jsonl") for record in records(path) if "kept" in record}

    def stop(self, at, number, body, *words, settle=0.0, kept=0):
        """The checks that had begun when a run was ended by the signal NUMBER as its AT-th waited and KEPT verdicts stood, since one that came before may still run, SETTLE seconds later."""
        process, pid = self.start(at, body, *words)
        self.until(lambda: len(self.kept()) >= kept)
        time.sleep(settle)
        if pid:
            os.kill(pid, number)
        process.wait(timeout=60)
        begun = self.log()
        (self.state / "hold").unlink()
        self.until(lambda: ended(int((self.state / "held").read_text())))
        for name in ("log", "order"):
            (self.state / name).unlink()
        return begun

    def clear(self):
        for path in self.runs.glob("*.jsonl"):
            path.unlink()


def head_of(path):
    return [record for record in records(path) if "run" in record][-1]


def records(path):
    found = []
    for line in path.read_text().splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            pass
    return found


def ended(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def resume(cases, probe):
    body = probe.body()
    whole = probe.sweep(body)
    every = sorted(probe.log())
    cases.step("whole", whole[0] == 1 and "c:1: unneeded hunk" in whole[1] and len(every) == 7, (whole, every))
    for number, name in ((signal.SIGKILL, "kill"), (signal.SIGTERM, "term")):
        for at in (2, 4, 6):
            # what ended in the last 2 s before a signal the run saw is not trusted, so the run waits longer than that first
            begun = probe.stop(at, number, body, settle=2.5 if name == "term" else 0, kept=at - 1)
            found = [record for path in probe.runs.glob("*.jsonl") for record in records(path)]
            said = probe.kept()
            again = probe.sweep(body)
            # nothing a check says once the run knows it ends is written; a check that began and left no verdict was cut short, so it alone may run twice
            cases.step(f"{name}-{at}", again == whole and len(said) == at - 1 and len(probe.log()) == 7 - len(said) and not list(probe.runs.glob("*.jsonl"))
                       and (name == "kill" or "stopped" in found[-1]),
                       (at, begun, len(said), probe.log(), again))
            probe.fresh()
    probe.stop(3, signal.SIGTERM, body)
    again = probe.sweep(body)
    cases.step("term-early", again == whole and len(probe.log()) == 5, (probe.log(), again))
    probe.fresh()
    probe.stop(3, signal.SIGKILL, body)
    first = len(probe.kept())
    probe.stop(2, signal.SIGKILL, body, kept=first + 1)
    second = len(probe.kept())
    again = probe.sweep(body)
    cases.step("twice", again == whole and second > first >= 2 and len(probe.log()) == 7 - second, (first, second, probe.log(), again))


def sound(cases, probe):
    body = probe.body()

    def stopped_then(name, change, call=None):
        """Whether the sweep CALL after CHANGE runs its checks at the head again though a stopped one had finished both."""
        probe.stop(4, signal.SIGKILL, body)
        change()
        code, out = (call or (lambda: probe.sweep(body)))()
        ran = probe.log()
        cases.step(name, sum(line.split()[1:3] == ["new", "new"] and line.split()[3] == "X+2+3+4+Y" for line in ran) == 2, (code, out, ran))
        probe.clear()
        probe.fresh()

    def commit():
        (probe.work / "notes.md").write_text("words\n")
        probe.git("add", ".")
        probe.git("commit", "-q", "-m", "words")
    stopped_then("head", commit)
    stopped_then("criterion", lambda: probe.body(more=" always"))
    probe.body()
    stopped_then("option", lambda: None, lambda: probe.sweep(body, "--since", "main"))
    stopped_then("base", lambda: None, lambda: probe.call("sweep", "--ref", "HEAD", body))
    copy = probe.folder / "copy"
    for part in (pathlib.Path("lib"), SCRIPT.parent.relative_to(SCRIPT.parents[3])):
        shutil.copytree(SCRIPT.parents[3] / part, copy / part, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
    (copy / "lib" / "rules.py").open("a").write("# another version\n")
    stopped_then("library", lambda: None, lambda: probe.call("sweep", "--ref", "main", body, script=copy / SCRIPT.relative_to(SCRIPT.parents[3])))
    code = "import runpy, sys; sys.version += ' other'; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    stopped_then("code", lambda: None, lambda: probe.box.run([sys.executable, "-c", code, SCRIPT, "sweep", "--ref", "main", body], cwd=probe.work).stdout and (0, ""))
    probe.sweep(body)
    probe.fresh()
    probe.sweep(body)
    cases.step("finished", len(probe.log()) == 7, probe.log())
    probe.fresh()

    reads = probe.body(command=f"git log -1 --format=%s main >> {probe.state}/main; python3 check.py {probe.state}")
    probe.stop(3, signal.SIGKILL, reads)
    probe.git("branch", "-f", "main", probe.git("commit-tree", "main^{tree}", "-p", "main", "-m", "moved").strip())
    probe.sweep(reads)
    seen = (probe.state / "main").read_text().split()
    cases.step("moved-base", len(seen) >= 7 and set(seen) == {"old"}, seen)
    probe.git("branch", "-f", "main", "main~1")
    probe.fresh()

    probe.git("branch", "gone", probe.git("commit-tree", "main^{tree}", "-m", "alone").strip())
    lone = probe.git("rev-parse", "gone").strip()
    probe.stop(4, signal.SIGKILL, body)
    probe.git("branch", "-D", "gone")
    (probe.work / ".git" / "objects" / lone[:2] / lone[2:]).unlink()
    code, out = probe.sweep(body)
    cases.step("gone-ref", code == 1 and len(probe.log()) == 7 and "c:1: unneeded hunk" in out, (code, out, probe.log()))
    probe.fresh()

    def kept_after(command, settle=0.0, number=signal.SIGKILL):
        """How many verdicts a sweep keeps whose first check runs COMMAND, stopped as its second, an ordinary one, waits."""
        probe.stop(1, number, probe.body(command=f"case $0 in *) if [ ! -e {probe.state}/once ]; then touch {probe.state}/once; {command}; fi;; esac; python3 check.py {probe.state}"), settle=settle)
        found = probe.kept()
        (probe.state / "once").unlink(missing_ok=True)
        probe.clear()
        probe.fresh()
        return len(found)
    ordinary, unclear, cut = kept_after("echo FAIL; exit 0"), kept_after("echo UNCLEAR: held; exit 0"), kept_after("kill -9 $$")
    late = ("import json, progress; at = 100.0; print(json.dumps([sorted(progress.state('\\n'.join(json.dumps(one) for one in "
            "[{'run': 'x', 'at': 1}, {'kept': 'early', 'said': 'fail', 'at': 97}, {'done': 'early', 'said': 'x', 'at': 97}, {'kept': 'late', 'said': 'fail', 'at': 99}, {'kept': 'passed', 'said': 'pass', 'at': 99}, {'done': 'whole', 'said': 'pass', 'at': 99}, "
            "{'done': 'late', 'said': 'x', 'at': 99}, {'stopped': 15, 'at': at}])).__dict__[field]) for field in ('kept', 'done')]))")
    fresh = probe.box.evaluate(late)
    slow = ("import json, os, policy, runpy, sys; policy.CHECK_SECONDS = 1; sys.argv = sys.argv[1:]\ntry:\n    runpy.run_path(sys.argv[0], run_name='__main__')\nfinally:\n    pass")
    (probe.state / "hold").write_text("99")
    body = probe.body(command=f"sleep 3; python3 check.py {probe.state}")
    done = probe.box.run([sys.executable, "-c", slow.replace("import json", f"import sys; sys.path.insert(0, {str(SCRIPT.parents[3] / 'lib')!r}); import progress; progress.Run.end = lambda self: None; import json"),
                          SCRIPT, "sweep", "--ref", "main", body], cwd=probe.work)
    timed = [record for path in probe.runs.glob("*.jsonl") for record in records(path) if "kept" in record]
    begun = [record for path in probe.runs.glob("*.jsonl") for record in records(path) if "begun" in record]
    cases.step("no-verdict", (ordinary, unclear, cut) == (1, 0, 0) and fresh == [["early", "passed"], ["early", "whole"]] and not timed and len(begun) == 2, (ordinary, unclear, cut, fresh, timed, begun, done.stdout, done.stderr))
    probe.clear()
    probe.fresh()

    session = replay_probe.write_text(probe.state, "claude", "#!/bin/sh\ncat a\n")
    session.chmod(0o755)
    live = probe.body().read_text().replace(f"`python3 check.py {probe.state} a` prints `PASS`; on base `FAIL`", f"`{session} -p a | sed s/new/PASS/` prints `PASS`; on base `FAIL`; watches: a")
    probe.stop(2, signal.SIGKILL, replay_probe.write_text(probe.folder, "body.md", live), kept=1)
    ran = [record["begun"] for path in probe.runs.glob("*.jsonl") for record in records(path) if "begun" in record]
    cases.step("live", len(probe.kept()) == 1 and ran[:2] == ["1", "2"], (probe.kept(), ran, live))
    probe.clear()
    probe.fresh()

    neither = probe.sweep(probe.body(command="echo FAIL; true"))
    cases.step("none-pass", neither[0] == 1 and "nothing was swept" in neither[1] and "sweep of" not in neither[1], neither)
    probe.fresh()

    paid = probe.body(more="; paid: 3")
    begun = probe.stop(4, signal.SIGKILL, paid)
    probe.sweep(paid)
    ran = [line for line in begun + probe.log() if line.startswith("a ")]
    cases.step("paid", len(ran) == 3, ran)
    probe.fresh()

    once = probe.body(more="; paid: 1")
    probe.stop(1, signal.SIGKILL, once)
    code, out = probe.sweep(once)
    ran = [line for line in probe.log() if line.startswith("a ")]
    cases.step("paid-cut", not ran and "1: could not be judged at the head, not swept" in out and "a:1: not swept by 1" in out and "c:1: not swept by 1" in out and "unneeded hunk" not in out
               and code == 0, (code, out, ran))
    probe.fresh()

    reads = f"`python3 check.py {probe.state} a`"
    split = probe.body().read_text().replace(reads.replace(" a`", " b`"), "@").replace(reads, "`[ $(cat b) = old ] && echo FAIL || echo UNCLEAR: held`").replace("@", reads)
    code, out = probe.sweep(replay_probe.write_text(probe.folder, "body.md", split))
    cases.step("unjudged", code == 0 and "1: could not be judged at the head, not swept" in out and "a:1: not swept" not in out and "b:1: not swept by 1" in out and "c:1: not swept by 1" in out, (code, out))
    probe.fresh()
    code, out = probe.sweep(replay_probe.write_text(probe.folder, "body.md", split.replace("echo UNCLEAR: held", "echo FAIL")))
    cases.step("failed-head", code == 1 and "1: fails at the head, not swept" in out and "a:1:" not in out and "b:1: unneeded hunk" in out and "not swept by" not in out, (code, out))
    probe.fresh()

    body = probe.body()
    probe.stop(4, signal.SIGKILL, body)
    kept = len(probe.kept())
    probe.sweep(body, "--since", "main")
    probe.sweep(probe.body(more=" always"))
    probe.body()
    probe.fresh()
    probe.sweep(body)
    cases.step("between", kept >= 2 and len(probe.log()) == 7 - kept, (kept, probe.log()))


def shown(probe):
    return probe.call("progress")[1]


def progress(cases, probe):
    cases.step("none", shown(probe).startswith("no run under way"), shown(probe))
    body = probe.body()
    process, pid = probe.start(3, body)
    path = next(probe.runs.glob("*.jsonl"))
    # the reverts beside the one that waits end first, however many clones the machine gives
    probe.until(lambda: (size := path.stat().st_size) and time.sleep(1) is None and path.stat().st_size == size)
    before, out, after = path.read_bytes(), shown(probe), path.read_bytes()
    first = out.splitlines()[0]
    probe.fresh()
    process.wait(timeout=60)
    counts = [int(part.split()[0]) for part in first.partition(": running for ")[2].partition(": ")[2].split(", ")[:3]]
    cases.step("during", before == after and first.startswith("sweep of body file ") and sum(counts) == 5 and counts[0] >= 2 and counts[1] >= 1 and first.endswith("more may follow")
               and "- pass: check 1 at the head, check 2 at the head" in out and "- running: " in out and "partial" not in out and not list(probe.runs.glob("*.jsonl")),
               (before == after, counts, out, list(probe.runs.glob("*"))))
    for at, finished in ((1, 0), (2, 1), (4, 2)):
        probe.stop(at, signal.SIGKILL, body)
        out = shown(probe)
        count = int(out.split(" done, ")[0].rsplit(" ", 1)[1])
        cases.step(f"stopped-{at}", "so partial and no verdict" in out and count >= finished and "- cut short: " in out and "running" not in out and "unneeded hunk" not in out, out)
        probe.clear()
    process, pid = probe.start(1, body)
    os.kill(pid, signal.SIGKILL)
    process.wait(timeout=60)
    child = int((probe.state / "held").read_text())
    out, lives = shown(probe), not ended(child)
    probe.fresh()
    probe.until(lambda: ended(child))
    cases.step("child", lives and ": stopped " in out and "running" not in out, (lives, out))

    probe.clear()
    probe.stop(4, signal.SIGKILL, body)
    path = next(probe.runs.glob("*.jsonl"))
    kept = sum("kept" in record for record in records(path))
    with path.open("a") as handle:
        handle.write('{"kept": "torn", "sa')
    out = shown(probe)
    probe.stop(1, signal.SIGKILL, body)
    starts = sum("run" in record for record in records(path))
    kept = sum("kept" in record for record in records(path))
    code, swept = probe.sweep(body)
    cases.step("torn", ": stopped " in out and starts == 2 and code == 1 and len(probe.log()) == 7 - kept, (out, starts, code, swept, kept, probe.log()))
    probe.fresh()

    for verb, words in (("run", ("run",)), ("base", ("base", "--ref", "main"))):
        process, pid = probe.start(2, body, *words)
        out = shown(probe)
        probe.fresh()
        process.wait(timeout=60)
        cases.step(verb, f"{verb} of body file" in out and "1 done, 1 running, 0 left" in out.splitlines()[0] and "2. The second file" in out and not list(probe.runs.glob("*.jsonl")), out)

    process, pid = probe.start(3, body)
    second = probe.folder / "second"
    second.mkdir()
    code, out = probe.call("sweep", "--ref", "main", body, TEAMWORK_PROBE_STATE=second)  # its checks wait at no gate
    names = len(list(probe.runs.glob("*.jsonl")))
    alive = shown(probe)
    probe.fresh()
    process.wait(timeout=60)
    cases.step("beside", code == 1 and "c:1: unneeded hunk" in out and names == 1 and len((second / "log").read_text().splitlines()) == 7 and alive.count("running for") == 1 and not list(probe.runs.glob("*.jsonl")), (code, out, names, alive))

    other = probe.work / ".git" / "other-passes" / "runs"
    other.mkdir(parents=True)
    now = time.time()
    lines = [{"run": "whole check", "root": "/x", "pid": 1, "at": now - 300, "again": "the next one replays"}, {"left": ["p", "q", "r", "s"], "more": True, "at": now - 300}, {"start": "p", "at": now - 300},
             {"done": "p", "said": "pass", "detail": "", "at": now - 200}, {"start": "q", "at": now - 200}, {"done": "q", "said": "fail", "detail": "fixture q: exit 1", "at": now - 180}, {"start": "r", "at": now - 180}]
    (other / "1.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))
    out = shown(probe)
    cases.step("other-tool", "whole check in /x: stopped 3 min ago, so partial and no verdict: 2 done, 1 cut short, 1 left, more may follow; the next one replays" in out
               and "- pass: p\n- fail: q\n  fixture q: exit 1\n- cut short: r (0 s)\n- left: s" in out, out)
    (other / "1.jsonl").unlink()

    for name, age in (("old", 90000), ("young", 80000)):
        (probe.runs / f"{name}.jsonl").write_text(json.dumps(lines[0]) + "\n")
        os.utime(probe.runs / f"{name}.jsonl", (now - age, now - age))
    probe.call("run", body)
    cases.step("old", [path.name for path in probe.runs.glob("*.jsonl")] == ["young.jsonl"], list(probe.runs.glob("*")))


CASES = {"resume": resume, "sound": sound, "progress": progress}


def main(args):
    if args[:1] != ["--case"] and args or args and (len(args) != 2 or args[1] not in CASES):
        shell.refuse(__doc__, f"replay-stopped-run.py: {replay_probe.misfit(args, known=('--case',)) if args[:1] != ['--case'] else 'unknown case'}")
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    with replay_probe.scratch("stopped-run-") as folder:
        cases = replay_probe.Cases()
        CASES[args[1]](cases, Probe(folder))
        return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
