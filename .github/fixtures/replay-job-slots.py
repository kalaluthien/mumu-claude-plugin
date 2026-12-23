#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `.github/check-repository.py` on throwaway roots whose fixture runners record when they start and end, with a Claude config of its own, so a folder
of job slots of its own, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` or `FAIL`, the seconds the run took:
- `whole`: while other processes hold both of 2 slots the check starts no runner, and starts one within 5 s of one holder being killed;
- `options`: while another process holds the 1 slot the check runs no `fixtures/replay-option-calls.py`, and runs it once that holder is killed, naming its `option` line beneath its failure, with a byte that is no UTF-8 replaced;
- `skipped`: with the slot held, a `--skip-fixtures` check of a root with an option replay ends without running it;
- `calls`: while another process holds the 1 slot a skill script's `fixtures` call and its step run nothing, and both run once it is killed;
- `longest`: with 1 slot, a check starts a runner with no pass on record first, then each by the seconds of its last pass, the longest first;
- `crowded`: with 1 slot, the three runners of one check on an idle machine run one at a time;
- `busy`: with 2 slots, on a machine whose load is far above its CPU count, the three runners of a check given `MACHINE_HELD` run two at a time, and those of any other check one at a time; each runner sees `CHECK_RUNNER` and no `MACHINE_HELD`;
- `deep`: with 1 slot, a runner that checks a root whose runner checks a third root sees that check pass;
- `queued`: while another process holds a ticket in the slot folder's queue older than any a waiting run takes, the check starts no runner though a slot is free, and removes that ticket once its holder is killed;
- `together`: with 1 slot, the runners of three checks run one at a time;
- `fresh`: on a machine of two CPUs with no slot folder yet, the runners of two checks run one at a time;
- `small`: on a machine of one CPU, with no count file, a check runs its runner;
- `waiting`: a check that waits 6 s for 8 held slots with 40 file descriptors to open starts no runner, locks under 300 times and lists the processes once;
- `turn`: with 1 slot, a check of one runner that queues while the first runner of a check of eight holds the slot, that one reading the machine as idle, so it starts all eight at once, gets in before its fourth runner;
- `ordered`: with the 1 slot held, three checks that take their tickets one after another run their runners in that order once it is freed, and none removes a ticket still being made;
- `siblings`: with 1 slot, two checks one runner starts at once run their runners one at a time;
- `stale`: a runner that passed on a file changed while it waited for its slot runs again once the file is changed back;
- `bytes`: a failing runner that prints a byte that is no UTF-8 is named with that byte replaced;
- `default`: with no count file, or one holding no number, a runner waits while half the CPU count of slots is held and runs while one fewer is;
  with `0` it waits while the first is held;
- `nested`: with 1 slot, a runner that runs the check on a root of its own sees that check pass;
- `unwritable`: a check that cannot make the slot folder, or may not write in it, runs its runner.

usage: replay-job-slots.py [--case <name>]...
With no case named, the cases run CASES_AT_ONCE at a time, each a call of its own, since each keeps its own Claude config and so its own slots. Exits 0 on `PASS`, 1 on `FAIL`, 2 with this text for another argument. Standard library only, Python 3.14."""

import concurrent.futures
import hashlib
import os
import pathlib
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
# a runner appending `s <time>`, then after a while `e <time>`, to LOG
RUNNER = """import time
def note(kind):
    with open(%r, "a") as log:
        log.write(f"{kind} {time.time()}\\n")
note("s")
time.sleep(0.5)
note("e")
"""
NESTED = """import os, subprocess, sys
done = subprocess.run([sys.executable, %r, %r], env={**os.environ, "CLAUDE_CONFIG_DIR": %r}, capture_output=True, text=True, timeout=30)
sys.exit(0 if "1 fixture runners passed" in done.stdout else done.stdout + done.stderr)
"""
# a `sitecustomize` that notes each lock a process takes or tries in the file LOCKS names
COUNT = """import os, sys
def hook(event, args):
    if event == "fcntl.flock":
        with open(os.environ["LOCKS"], "a") as log:
            log.write("x")
sys.addaudithook(hook)
"""
SIBLINGS = """import os, subprocess, sys
checks = [subprocess.Popen([sys.executable, %r, root], env={**os.environ, "CLAUDE_CONFIG_DIR": %r}, stdout=subprocess.PIPE, text=True) for root in %r]
said = [check.communicate(timeout=40)[0] for check in checks]
sys.exit(0 if all("1 fixture runners passed" in out for out in said) else "".join(said))
"""
# a skill script whose `fixtures` call, and one whose one step, runs the runner put after it
CALLS = {"calls": '''"""
usage: calls.py fixtures
"""
import sys
if sys.argv[1:] == ["fixtures"]:
    exec(%r)
''', "steps": '''"""
usage: steps.py steps
"""
import sys
if sys.argv[1:] == ["steps"]:
    print("one")
if sys.argv[1:] == ["one"]:
    exec(%r)
'''}
# a `sitecustomize` under which a check reads the machine as idle, so its load never holds a runner back
IDLE = """import os
os.getloadavg = lambda: (0.0, 0.0, 0.0)
"""
BUSY = IDLE.replace("0.0", "99.0")
HOLD = """import fcntl, os, sys, time
handle = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o600)
fcntl.flock(handle, fcntl.LOCK_EX)
print("held", flush=True)
time.sleep(120)
"""


class Slots:
    def __init__(self, work):
        self.work = work
        self.config = work / "config"
        self.folder = self.config / "check-job-slots"
        self.config.mkdir()
        self.log = work / "runs.log"
        self.started = []

    def root(self, name, runners):
        """A root holding each of RUNNERS, a text, as a fixture runner."""
        folder = self.work / name / "plugin" / "fixtures"
        folder.mkdir(parents=True)
        for number, text in enumerate(runners):
            (folder / f"replay-{number}.py").write_text(text)
        subprocess.run(["git", "init", "-q", str(self.work / name)], check=True)
        subprocess.run(["git", "-C", str(self.work / name), "add", "-A"], check=True)
        return self.work / name

    def count(self, text):
        self.folder.mkdir(exist_ok=True)
        (self.folder / "count").write_text(text)

    def start(self, argv, **options):
        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, **options)
        self.started.append(process)
        return process

    def check(self, root, environment={}, **options):
        return self.start([sys.executable, str(CHECK), str(root)], env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.config), **environment}, **options)

    def hold(self, number):
        (self.folder / str(number)).parent.mkdir(parents=True, exist_ok=True)
        holder = self.start([sys.executable, "-c", HOLD, str(self.folder / str(number))])
        holder.stdout.readline()
        return holder

    def notes(self):
        return sorted((line.split() for line in self.log.read_text().splitlines()), key=lambda note: float(note[1])) if self.log.exists() else []

    def wait(self, holds, seconds):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            if holds():
                return True
            time.sleep(0.05)
        return False

    def close(self):
        for process in self.started:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):  # macOS refuses the signal to a group that is ending
                    pass
            process.communicate()


def most_at_once(notes):
    now = most = 0
    for kind, _ in notes:
        now += 1 if kind == "s" else -1
        most = max(most, now)
    return most


def busy(slots):
    slots.count("2")
    site = slots.work / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(BUSY)
    seen = []
    names = slots.work / "names"
    told = f"import os\nopen({str(names)!r}, 'a').write(' '.join(sorted({{'CHECK_RUNNER', 'MACHINE_HELD'}} & set(os.environ))) + '\\n')\n"
    for name, held in (("landing", {"MACHINE_HELD": "1"}), ("hand", {})):
        slots.log.unlink(missing_ok=True)
        root = slots.root(name, [told + RUNNER.replace("0.5", "2") % str(slots.log)] * 3)
        out = slots.start([sys.executable, str(CHECK), str(root)], env={**{key: value for key, value in os.environ.items() if key != "MACHINE_HELD"}, "CLAUDE_CONFIG_DIR": str(slots.config), "PYTHONPATH": str(site), **held}).communicate(timeout=60)
        seen.append((most_at_once(slots.notes()), len(slots.notes()), out))
    said = names.read_text().splitlines()
    return [one[:2] for one in seen] == [(2, 6), (1, 6)] and said == ["CHECK_RUNNER"] * 6, (seen, said)


def blocked_until_freed(slots, name, held):
    """(whether a check starts no runner while slots 0 to HELD - 1 are held, and runs it within 5 s of the last holder being killed; what was seen)."""
    return blocked_until_freed_by(slots, name, [slots.hold(number) for number in range(held)])


def blocked_until_freed_by(slots, name, holders):
    """As `blocked_until_freed`, for the HOLDERS started."""
    slots.log.unlink(missing_ok=True)
    check = slots.check(slots.root(name, [RUNNER % str(slots.log)]))
    if slots.wait(lambda: slots.notes() or check.poll() is not None, 3):
        return False, f"a runner started, or the check ended, with {len(holders)} files held"
    holders[-1].kill()
    if not slots.wait(slots.notes, 5):
        return False, "no runner within 5 s of a slot being freed"
    out = check.communicate(timeout=30)[0]
    for holder in holders:
        holder.kill()
    return "1 fixture runners passed" in out, out


def whole(slots):
    slots.count("2")
    return blocked_until_freed(slots, "root", 2)


def options(slots):
    slots.count("1")
    root = slots.root("root", [])
    (root / "plugin" / "fixtures" / "replay-option-calls.py").write_text(RUNNER % str(slots.log) + 'import sys\nsys.stdout.buffer.write(b"option x \\xff\\n1 scripts, 1 calls, 1 not answered\\n")\nsys.exit(1)\n')
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    holder = slots.hold(0)
    check = slots.check(root)
    if slots.wait(lambda: slots.notes() or check.poll() is not None, 3):
        return False, "the replay ran, or the check ended, with the slot held"
    holder.kill()
    out = check.communicate(timeout=30)[0]
    return len(slots.notes()) == 2 and "option x \ufffd" in out, out


def queued(slots):
    slots.count("1")
    holds, seen = blocked_until_freed_by(slots, "root", [slots.hold("queue/0")])
    return holds and not (slots.folder / "queue" / "0").exists(), seen


def skipped(slots):
    slots.count("1")
    root = slots.root("root", [])
    (root / "plugin" / "fixtures" / "replay-option-calls.py").write_text(RUNNER % str(slots.log))
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    slots.hold(0)
    check = slots.start([sys.executable, str(CHECK), "--skip-fixtures", str(root)], env={**os.environ, "CLAUDE_CONFIG_DIR": str(slots.config)})
    out = check.communicate(timeout=20)[0]
    return "0 fixture runners passed" in out and not slots.notes(), out


def calls(slots):
    slots.count("1")
    root = slots.root("root", [])
    scripts = root / "plugin" / "skills" / "one" / "scripts"
    scripts.mkdir(parents=True)
    for name, text in CALLS.items():
        (scripts / f"{name}.py").write_text(text % (RUNNER % str(slots.log)))
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    holder = slots.hold(0)
    check = slots.check(root)
    if slots.wait(lambda: slots.notes() or check.poll() is not None, 3):
        return False, "a call ran, or the check ended, with the slot held"
    holder.kill()
    out = check.communicate(timeout=30)[0]
    return "2 fixture runners passed" in out and len(slots.notes()) == 4, out


def crowded(slots):
    slots.count("1")
    (slots.work / "sitecustomize.py").write_text(IDLE)
    out = slots.check(slots.root("root", [RUNNER % str(slots.log)] * 3), {"PYTHONPATH": str(slots.work)}).communicate(timeout=40)[0]
    kinds = "".join(kind for kind, _ in slots.notes())
    return "3 fixture runners passed" in out and kinds == "se" * 3, (kinds, out)


def longest(slots):
    slots.count("1")
    said = slots.work / "order"
    names = "abcdefgh"
    root = slots.root("root", [f"import time\nopen({str(said)!r}, 'a').write({name!r})\ntime.sleep(0.3)\n" for name in names])
    # read as idle, so all of the pool's threads want the one slot at once
    site = slots.work / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(IDLE)
    environment = {**{key: value for key, value in os.environ.items() if key != "MACHINE_HELD"}, "CLAUDE_CONFIG_DIR": str(slots.config), "PYTHONPATH": str(site)}
    slots.start([sys.executable, str(CHECK), str(root)], env=environment).communicate(timeout=60)
    kept = {name: root / ".git" / "check-repository-passes" / "seconds" / hashlib.sha256(f"plugin/fixtures/replay-{number}.py".encode()).hexdigest()[:32] for number, name in enumerate(names)}
    took = [float(path.read_text()) for path in kept.values()]
    for name, seconds in zip(names, (3, 8, 1, None, 6, 2, 7, 5)):
        kept[name].unlink() if seconds is None else kept[name].write_text(str(seconds))
    orders = []
    for held in ({}, {"MACHINE_HELD": "1"}):
        said.unlink()
        slots.start([sys.executable, str(CHECK), "--fresh", str(root)], env={**environment, **held}).communicate(timeout=60)
        orders.append(said.read_text())
        kept["d"].unlink()
        for name, seconds in zip(names, (3, 8, 1, None, 6, 2, 7, 5)):
            if seconds:
                kept[name].write_text(str(seconds))
    return min(took) >= 0.3 and orders == ["dbgehafc"] * 2, (took, orders)


def deep(slots):
    slots.count("1")
    root = slots.root("inner", [RUNNER % str(slots.log)])
    for name in ("middle", "outer"):
        root = slots.root(name, [NESTED % (str(CHECK), str(root), str(slots.config))])
    out = slots.check(root).communicate(timeout=45)[0]
    return "1 fixture runners passed" in out and len(slots.notes()) == 2, out


def one_at_a_time(slots, checks, environment={}):
    """(whether the runners of CHECKS checks started at once all pass, no two running at one moment; what was seen)."""
    started = [slots.check(slots.root(f"root-{number}", [RUNNER % str(slots.log)]), environment) for number in range(checks)]
    said = [check.communicate(timeout=50)[0] for check in started]
    kinds = "".join(kind for kind, _ in slots.notes())
    return all("1 fixture runners passed" in out for out in said) and kinds == "se" * checks, (kinds, said)


def together(slots):
    slots.count("1")
    return one_at_a_time(slots, 3)


def fresh(slots):
    return one_at_a_time(slots, 2, {"PYTHON_CPU_COUNT": "2"})


def small(slots):
    return one_at_a_time(slots, 1, {"PYTHON_CPU_COUNT": "1"})


def waiting(slots):
    slots.count("8")
    for number in range(8):
        slots.hold(number)
    listed, stand_ins = slots.work / "listed", slots.work / "bin"
    stand_ins.mkdir()
    (stand_ins / "ps").write_text(f"#!/bin/sh\necho >> '{listed}'\nexec /bin/ps \"$@\"\n")
    (stand_ins / "ps").chmod(0o755)
    (stand_ins / "sitecustomize.py").write_text(COUNT)
    locks = slots.work / "locks"
    check = slots.check(slots.root("root", [RUNNER % str(slots.log)]), {"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "PYTHONPATH": str(stand_ins), "LOCKS": str(locks)},
                        preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (40, 40)))
    # the 6 s count from the check's first lock, since a loaded machine may take seconds to start it
    if not slots.wait(locks.exists, 60) or slots.wait(lambda: slots.notes() or check.poll() is not None, 6):
        return False, "the check took no lock, or a runner started, or the check ended, while every slot was held"
    taken, calls = len(locks.read_text()), len(listed.read_text().splitlines())
    return 0 < taken < 300 and calls == 1, (taken, calls)


def turn(slots):
    slots.count("1")
    long_log, short_log, queued = slots.work / "long.log", slots.work / "short.log", slots.work / "queued"
    # the first runner keeps the slot until the short check stands in the queue, however slowly a loaded machine starts that check
    gated = (RUNNER % str(long_log)).replace('note("s")\n', f'note("s")\nimport os\nuntil = time.time() + 90\nwhile time.time() < until and not os.path.exists({str(queued)!r}):\n    time.sleep(0.05)\n')
    (slots.work / "sitecustomize.py").write_text(IDLE)
    long = slots.check(slots.root("long", [gated] * 8), {"PYTHONPATH": str(slots.work)})
    if not slots.wait(long_log.exists, 20):
        return False, "the long check never started"
    short = slots.check(slots.root("short", [RUNNER % str(short_log)]))
    if not slots.wait(lambda: any(f"-{short.pid}-" in ticket and not ticket.startswith(".") for ticket in os.listdir(slots.folder / "queue")), 40):
        return False, "the short check took no ticket"
    queued.touch()
    said = short.communicate(timeout=40)[0], long.communicate(timeout=40)[0]
    moment = float(short_log.read_text().split()[1])
    before = sum(line.startswith("s") and float(line.split()[1]) < moment for line in long_log.read_text().splitlines())
    return "1 fixture runners passed" in said[0] and "8 fixture runners passed" in said[1] and before < 4, (before, said)


def ordered(slots):
    slots.count("1")
    holder = slots.hold(0)
    draft = slots.folder / "queue" / ".draft"
    draft.parent.mkdir(exist_ok=True)
    draft.write_text("")
    logs, checks = [], []
    for name in ("a", "b", "c"):
        logs.append(slots.work / f"{name}.log")
        checks.append(slots.check(slots.root(name, [RUNNER % str(logs[-1])])))
        if not slots.wait(lambda: sum(not ticket.startswith(".") for ticket in os.listdir(draft.parent)) >= len(checks), 10):
            return False, f"check {name} took no ticket"
    holder.kill()
    said = [check.communicate(timeout=40)[0] for check in checks]
    starts = [float(log.read_text().split()[1]) if log.exists() else float("inf") for log in logs]
    return all("1 fixture runners passed" in out for out in said) and starts == sorted(starts) and draft.exists(), (starts, draft.exists(), said)


def siblings(slots):
    slots.count("1")
    inner = [str(slots.root(f"inner-{number}", [RUNNER.replace("0.5", "1.5") % str(slots.log)])) for number in range(2)]
    out = slots.check(slots.root("outer", [SIBLINGS % (str(CHECK), str(slots.config), inner)])).communicate(timeout=50)[0]
    kinds = "".join(kind for kind, _ in slots.notes())
    return "1 fixture runners passed" in out and kinds == "sese", (kinds, out)


def stale(slots):
    slots.count("1")
    root = slots.root("root", ["import subprocess, sys\nsys.exit(subprocess.run(['grep', '-q', 'good', 'plugin/data.txt']).returncode)\n"])
    data = root / "plugin" / "data.txt"
    data.write_text("bad\n")
    holder = slots.hold(0)
    check = slots.check(root)
    if slots.wait(lambda: check.poll() is not None, 3):
        return False, "the check ended while the slot was held"
    data.write_text("good\n")
    holder.kill()
    first = check.communicate(timeout=30)[0]
    data.write_text("bad\n")
    second = slots.check(root).communicate(timeout=30)[0]
    return "1 fixture runners passed (0 replayed)" in first and "0 fixture runners passed (0 replayed)" in second, (first, second)


def bytes_replaced(slots):
    out = slots.check(slots.root("root", ["import sys\nsys.stdout.buffer.write(b'bad \\xff byte\\n')\nsys.exit(1)\n"])).communicate(timeout=30)[0]
    return "bad \ufffd byte" in out, out


def default(slots):
    half = max(1, (os.cpu_count() or 1) // 2)
    seen = []
    for place, (count, held) in enumerate(((None, half), ("many", half), ("0", 1))):
        if count is not None:
            slots.count(count)
        seen.append(blocked_until_freed(slots, f"root-{place}", held))
    return all(holds for holds, _ in seen), seen


def nested(slots):
    slots.count("1")
    inner = slots.root("inner", [RUNNER % str(slots.log)])
    out = slots.check(slots.root("outer", [NESTED % (str(CHECK), str(inner), str(slots.config))])).communicate(timeout=45)[0]
    return "1 fixture runners passed" in out and len(slots.notes()) == 2, out


def unwritable(slots):
    seen = []
    for name in ("file", "closed"):
        if name == "file":
            slots.folder.write_text("a file where the folder goes\n")
        else:
            slots.folder.unlink()
            slots.folder.mkdir(mode=0o500)
        slots.log.unlink(missing_ok=True)
        out = slots.check(slots.root(name, [RUNNER % str(slots.log)])).communicate(timeout=30)[0]
        seen.append(("1 fixture runners passed" in out and len(slots.notes()) == 2, out))
    slots.folder.chmod(0o700)
    return all(holds for holds, _ in seen), seen


CASES_AT_ONCE = 4  # more cases at once on a loaded machine start a check too late for the waits a case times
CASES = {"whole": whole, "together": together, "fresh": fresh, "small": small, "waiting": waiting, "bytes": bytes_replaced, "options": options, "skipped": skipped, "calls": calls, "crowded": crowded, "longest": longest, "busy": busy, "deep": deep, "queued": queued, "turn": turn, "ordered": ordered, "siblings": siblings, "stale": stale, "default": default, "nested": nested, "unwritable": unwritable}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) % 2 or set(args[::2]) - {"--case"}:
        print(__doc__, file=sys.stderr)
        return 2
    began, failed = time.monotonic(), []
    if not args:
        calls = concurrent.futures.ThreadPoolExecutor(CASES_AT_ONCE).map(lambda name: subprocess.run([sys.executable, __file__, "--case", name], capture_output=True, text=True), CASES)
        for name, done in zip(CASES, calls):
            print(f"ok {name}" if done.returncode == 0 else (done.stdout + done.stderr).strip().splitlines()[0] if done.stdout.strip() else f"FAIL {name}: exit {done.returncode}, {done.stderr.strip()[-600:]}")
            failed += [] if done.returncode == 0 else [name]
    for name in args[1::2]:
        with tempfile.TemporaryDirectory() as work:
            slots = Slots(pathlib.Path(work).resolve())
            try:
                holds, seen = CASES[name](slots) if name in CASES else (False, "no case of this name")
            except Exception as error:
                holds, seen = False, repr(error)
            finally:
                slots.close()
        print(f"ok {name}" if holds else f"FAIL {name}: {' '.join(str(seen).split())[:600]}", flush=True)
        failed += [] if holds else [name]
    print(f"run time: {time.monotonic() - began:.0f} s")
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
