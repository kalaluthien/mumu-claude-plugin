#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py `--hunks` on a temporary git repository whose change adds a script of surviving and killed mutants under three
checks, the first killing nothing and the last the most. Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and
exit 1 on any failure:
- `same-findings-fewer-checks`: the sweep prints the summary, finding lines and exit status that the sweep of a923dc2f, which ran the checks
  of each revert and mutant one after another in order, printed for this change, with `return "small"` named as an unneeded line and counted
  among the unneeded, under a load the sweep reads as 0; with `--jobs 1 --fresh` it prints the same and runs fewer checks than that sweep's
  76, since the check that killed most runs first;
- `second-sweep-replayed`: a second sweep of the same head runs no check, replays all 33 and prints the same summary and findings, while a
  sweep with a reworded check, an edited file outside the repository that a check reads, or after a committed edit to the data file the
  checks read, runs every revert and mutant again.
- `timeout-not-kept`: a mutant killed by a check that timed out is swept again by the next sweep, running that check once to trace it and once
  on the mutant, while the revert and the other two mutants are replayed.
- `reached-lines`: the sweep prints the findings and exit status of a sweep whose checks and runners all run outside the trace, while a traced check
  runs for the mutants of the lines it runs, a runner told apart by its cases only the cases that run them, and a check or runner the trace cannot
  follow, whole or in one case, or whose own process runs the line, runs whole; a check that prints a runner's `PASS` is held.
- `reach-kept`: on a change adding two Python files, each run by one check, and a note no check reads, a sweep after a committed edit to the second
  and the note replays every mutant of the first and sweeps the rest again, and one after an edit to the note alone, which no revert reads, replays
  every revert and mutant, each printing the findings a `--fresh` sweep prints.
- `key-inputs`: on a change adding a module that imports one of a package, a second module, a note, a shell script and a program with its executable
  bit, each run or read by a check, a later sweep replays no revert or mutant after it runs with another timeout, after the change moves onto a base with a
  new file, after an edit to the shell script or the program, with a check naming a folder outside the repository, even of the same head, or after an edit to a file outside it that a check reads; after an
  edit to the package's module it replays the second module's mutants alone, and with a check reading a data file of the change by `grep` it replays
  the mutants but no revert after an edit to the note.
- `checkout-pass-kept`: a sweep after `run-criteria.py <task>` passed in a clean checkout runs no check at the head, replaying both, and one after it
  passed with an untracked file there runs them.
- `index-pass-runs`: a sweep after `run-criteria.py <task>` passed with a file taken out of the index but kept, as `git rm --cached` leaves it, runs both.

usage: replay-hunk-speed.py [--case <name>]..."""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
OLD_RUNS = 76  # the checks a923dc2f's sweep ran for this change, in order
CHECK = "{n}. [check] **The tool's check number {n} prints ok**: `echo run >> {counter}; {test} && echo ok` prints `ok`; on base nothing.\n"
TESTS = [
    "python3 -c pass",
    "python3 tool.py | grep -q .",
    'test "$(python3 tool.py)" = "big 5 True low 31"',
]
TOOL = '''LIMITS = (3, 10, 20)
SIZES = (1, 2, 4, 8, 16)


def grade(count):
    if count > LIMITS[0]:
        return "big"
    return "small"


def level(count):
    if count >= LIMITS[2] * 2:
        return "high"
    return "low"


words = open("data.txt").read().split()
print(grade(len(words)), len(words), len(words) >= 1, level(len(words) + 0), sum(SIZES))
'''
# its number made 1 sleeps past the timeout, so that mutant is killed by a timeout; 60 made 0 changes nothing and survives
SLOW = "import time; time.sleep(0 * 60); print('hi')\n"
SLOW_CHECK = "## Definition of done\n\n1. [check] **The slow tool greets**: `echo run >> {counter}; python3 slow.py` prints `hi`; on base nothing.\n"
LINE = "tool.py:{}: surviving mutant: no criterion fails when the number `{}` becomes `{}`, so make a criterion fail on it or drop it"
OLD_LINES = sorted([
    "hunks: 1 reverted against main, 2 conditions made False, 23 mutants made, 7 unneeded",
    LINE.format(1, 3, 0), LINE.format(1, 10, 0), LINE.format(12, 2, 0), LINE.format(18, 1, 0), LINE.format(18, 0, 1),
    "tool.py:12: unneeded condition: no criterion reaches this branch, so drop it or make a criterion refuse through it",
    "tool.py:8: unneeded line: no criterion fails when the line `return \"small\"` is removed, so drop it or make a criterion need it",
])
FINDING = re.compile(r"^(hunks: .*|.*: (surviving mutant|unneeded (hunk|condition|line)).*)$", re.M)


def sweep(box, counter, *flags, tests=TESTS):
    """(exit code, summary and finding lines, checks run, all it printed) of a `--hunks` sweep whose checks run TESTS."""
    counter.write_text("")
    body = "## Definition of done\n\n" + "".join(CHECK.format(n=n, counter=counter, test=test) for n, test in enumerate(tests, 1))
    done = box.python(SCRIPT, "--hunks", "--each", "--ref", "main", *flags, replay_probe.write_text(box.work, "body.md", body), timeout=900)
    text = done.stdout + done.stderr
    return done.returncode, sorted(match[0] for match in FINDING.finditer(text)), len(counter.read_text().split()), text


# each check, and each case of the added runner, calls one function, but for a third check of the shapes no run line tells of; none calls `unused`
PARTS = """import dataclasses


def first(number):
    return number + 1


def second(number):
    return number + 2


def third(number):
    return number + 3


def fourth(number):
    total = number + 100
    total = total - 96
    return total


def unused(number):
    return number + 5


def quoted(number):
    return number + 6


def shelled(number):
    return number + 7


def grepped(number):
    return number + 8


def shaded(number):
    return number + 9


def whole(number):
    return number + 10


def lonely(number):
    spare = 0
    return number + 11


def hidden(number):
    return number + 12


def named(number):
    return number + 13


def perturbed(number):
    return number + 14


def rewritten(number):
    return number + 22


def twice(number):
    return number + 25


def piped(number):
    return number + 26


def bound(number):
    total = number

    def add():
        nonlocal total
        total += 28

    return add


def lazy(number):
    number += 29
    yield number


def warned(number):
    return number + 23


def older(number):
    return number + 24


def sourced(number):
    return number + 15


def apart(number):
    return number + 16


def emptied(number):
    return number + 17


def stripped(number):
    return number + 18


def printed(number):
    return number + 19


def shell_run(number):
    return number + 20


@dataclasses.dataclass
class Pair:
    left: int
    right: int = 2


def count():
    yield 7


total = 8


def kept(number):
    if number > 9:
        total = 9
    else:
        total = number
    return total


def folded(number):
    if number > (2 *
                 3): return 0
    return number + 30


def unset(number):
    return number + 31


def inner(number):
    return number + 32


def loose(number):
    return number + 34


def sandboxed(number):
    return number + 35


def cleared(number):
    return number + 36


def ignoring(number):
    return number + 37


def unread(number):
    return number + 38


def replaced(number):
    return number + 39


def reset(number):
    return number + 40


# an operand dropped with the line end it spans, where a blank line would end the statement
def joined(number):
    return number > 0 and \\
        number < 9 if number else 33


def shifted():
    return 0
"""
# a check that only compiles this file, where a removed binding fails
COMPILED = """def bound():
    total = 1

    def add():
        nonlocal total

    return add
"""
# each check kills the mutants of one function, in a way a wrong narrowing would not run it for
PART_CHECKS = (
    ("first", """{prefix}python3 -c 'import parts; print(parts.first(2))'""", "3"),
    ("second", """{prefix}python3 -c 'import parts; print(parts.second(2))'""", "4"),
    ("shapes", """{prefix}python3 -c 'import parts; print(parts.Pair(1, 3).right, list(parts.count()), parts.kept(2))'""", "3 [7] 2"),
    ("quoted", """{prefix}python3 -c 'print("number + 6" in open("parts.py").read())'""", "True"),
    ("shelled", """case "$(git cat-file blob $(git hash-object -w parts.py))" in *"number + 7"*) echo True;; esac""", "True"),
    ("grepped", """{prefix}python3 -c 'import parts' && grep -c 'number + 8' parts.py""", "1"),
    ("shaded", """{prefix}python3 -c 'import parts' && env -u PYTHONPATH python3 -c 'import parts; print(parts.shaded(1))'""", "10"),
    # fails under the trace before it runs its line, so what that trace saw is no reach
    ("perturbed", """{prefix}python3 -c 'import sys; getattr(sys, "monitoring").get_tool(3) and sys.exit(1); import parts; print(parts.perturbed(1))'""", "15"),
    ("sourced", """{prefix}python3 -c 'import importlib.util as util; print("number + 15" in util.find_spec("parts").loader.get_source("parts"))'""", "True"),
    # a copy reads no text, so only the mutants of the line it runs need this check
    ("copied", """{prefix}python3 -c 'import parts, shutil; shutil.copy("parts.py", "copied.txt"); print(parts.first(3))'""", "4"),
    # a target written where the check opened another file of its size before, removed so no later run finds it there
    ("rewritten", """{prefix}python3 -B -c 'import os, shutil; open("later.py", "w").write("#" * os.path.getsize("parts.py")); open("later.py", "a").close(); shutil.copy("parts.py", "later.py"); import later; os.remove("later.py"); print(later.rewritten(1))'""", "23"),
    # a path holding two targets, whose lines loaded from the first run after the second is written
    ("twice", """{prefix}python3 -B -c 'import os, shutil; shutil.copy("parts.py", "both.py"); import both; shutil.copy("ended.py", "both.py"); print(both.twice(1)); os.remove("both.py")'""", "26"),
    # a flag of a later command in a pipe is none of the interpreter's
    ("piped", """{prefix}python3 -c 'import parts; print(parts.piped(1))' | sort -S 1M""", "27"),
    # a generator no check iterates runs no line, yet is none without its `yield`
    ("lazy", """{prefix}python3 -c 'import parts; print(type(parts.lazy(1)).__name__)'""", "generator"),
    # a swept file of CRLF line ends
    ("ended", """{prefix}python3 -c 'import ended; print(ended.ended(1))'""", "22"),
    # a child the trace does not see, or one that reads the file as text, each started another way
    *((way, "{prefix}python3 fixtures/start-child.py " + way, value) for way, value in
      (("apart", "17"), ("emptied", "18"), ("stripped", "19"), ("printed", "True"), ("shell_run", "21"), ("warned", "24"), ("older", "25"), ("unset", "32"),
       ("cleared", "37"), ("ignoring", "38"), ("unread", "39"), ("replaced", "40"), ("reset", "41"))),
    # a check that runs a runner, whose cases the sweep does not run apart
    ("idle", "{prefix}python3 fixtures/replay-parts.py | sort -u", "PASS"),
    # a constant of a header's last line, run as its first
    ("folded", "{prefix}python3 -c 'import parts; print(parts.folded(1))'", "31"),
    # a line number, which a removed line before it moves
    ("shifted", "{prefix}python3 -c 'import parts; print(parts.shifted.__code__.co_firstlineno)'", str(PARTS.splitlines().index("def shifted():") + 1)),
    # a loader compiling the file without running it
    ("compiled", """{prefix}python3 -c 'import importlib.util as util; print(util.spec_from_file_location("c", "compiled.py").loader.get_code("c") is not None)'""", "True"),
)
CHILD = '''import os, subprocess, sys
way = sys.argv[1]
code = f'import sys; sys.path.insert(0, "."); import parts; print(parts.{way}(1))'
stripped = f"env -u PYTHONPATH python3 -c '{code}'"
if way == "apart":
    subprocess.run([sys.executable, "-B", "-I", "-c", code])
elif way == "warned":
    subprocess.run([sys.executable, "-B", "-W", "ignore", "-I", "-c", code])
elif way == "older":
    # the system's Python, taken to be macOS's, older than the 3.12 the trace needs
    subprocess.run(["/usr/bin/python3", "-B", "-c", code])
elif way == "emptied":
    subprocess.run([sys.executable, "-B", "-c", code], env={"PATH": os.environ["PATH"]})
elif way == "stripped":
    subprocess.run(["sh", "-c", stripped])
elif way == "unset":
    os.unsetenv("PYTHONPATH")
    subprocess.run([sys.executable, "-B", "-c", code])
elif way == "reset":
    os.putenv("PYTHONPATH", os.devnull)
    subprocess.run([sys.executable, "-B", "-c", code])
elif way == "cleared":
    subprocess.run(["sh", "-c", f"env -i {sys.executable} -B -c '{code}'"])
elif way == "ignoring":
    # GNU env's long form, which macOS's env lacks, its short flag held in a variable so only the long form shows
    subprocess.run(["sh", "-c", f"env() {{ shift; flag=-i; command env $flag \\"$@\\"; }}; env --ignore-environment {sys.executable} -B -c '{code}'"])
elif way == "unread":
    subprocess.run([sys.executable, "-B", "-E", "-c", code])
elif way == "replaced":
    os.execve(sys.executable, [sys.executable, "-B", "-c", code], {"PATH": os.environ["PATH"]})
elif way == "printed":
    sys.stdout.write("True\\n" if subprocess.run(["grep", "-q", "number + 19", "parts.py"]).returncode == 0 else "False\\n")
else:
    os.system(stripped)
'''
RUNNER_HEAD = """\"\"\"usage: {name} [--case <name>]...\"\"\"
import os, subprocess, sys
sys.path[:0] = [os.getcwd(), {lib!r}]
import parts
import replay_probe
wanted = sys.argv[2::2]


def isolated():
    subprocess.run([sys.executable, "-I", "-c", ""], check=True)


def ran(name, held):
    open({counter!r}, "a").write(name + chr(10))
    if not held:
        sys.exit("fail " + name)
"""
RUNNERS = {
    # told apart by case, listed in two runs, so a pick may name none of one
    "replay-parts.py": """if not wanted:
    sys.exit(max([replay_probe.run_every(__file__, "--case", [name]) for name in ("third", "fourth")]))
if "third" in wanted:
    ran("third", parts.third(2) == 5)
if "fourth" in wanted:
    # in a sandbox's environment, as a case runs the scripts it checks, with a call never checked, so its mutants run every case that reaches them
    import tempfile
    with tempfile.TemporaryDirectory() as home:
        done = subprocess.run([sys.executable, "-c", "import parts; print(parts.fourth(2)); parts.sandboxed(1)"], env=replay_probe.isolated(home), capture_output=True, text=True)
    ran("fourth", done.stdout == "6" + chr(10))
# run, never checked, so its mutants survive a pick of this case alone
if "third" in wanted:
    parts.loose(1)
""",
    # a trace of the runner's own process that cannot be trusted
    "replay-whole.py": """if not wanted:
    isolated()
    sys.exit(replay_probe.run_every(__file__, "--case", ["one"]))
ran("whole", parts.whole(1) == 11)
""",
    # a case whose trace cannot be trusted
    "replay-hidden.py": """if not wanted:
    sys.exit(replay_probe.run_every(__file__, "--case", ["one"]))
isolated()
ran("hidden", parts.hidden(1) == 13)
""",
    # a line the runner's own process runs beside its cases, and a case running cases of its own
    "replay-named.py": """if not wanted:
    ran("named", parts.named(1) == 14)
    sys.exit(replay_probe.run_every(__file__, "--case", ["one", "two"]))
if wanted == ["two"]:
    sys.exit(replay_probe.run_every(__file__, "--case", ["inner"]))
if wanted == ["inner"]:
    ran("inner", parts.inner(1) == 33)
    sys.exit()
ran("lonely", parts.lonely(1) == 12)
""",
}
LIB = str(pathlib.Path(__file__).resolve().parents[3] / "lib")
# the runs of each check and runner of the traced sweep in one job; one more is a lost narrowing, one fewer a check wrongly skipped
TRACED_RUNS = {"apart": 105, "cleared": 57, "compiled": 13, "copied": 23, "emptied": 72, "ended": 10, "first": 42, "folded": 50,
               "fourth": 79, "grepped": 89, "hidden": 97, "idle": 68, "ignoring": 55, "inner": 49, "lazy": 35, "lonely": 52, "named":
               55, "older": 71, "perturbed": 85, "piped": 38, "printed": 68, "quoted": 88, "replaced": 51, "reset": 49, "rewritten":
               40, "second": 46, "shaded": 91, "shapes": 56, "shell_run": 67, "shelled": 91, "shifted": 44, "sourced": 78, "stripped":
               70, "third": 78, "twice": 53, "unread": 53, "unset": 59, "warned": 73, "whole": 93}


def reached_lines(cases):
    with replay_probe.scratch("hunk-reach-") as work:
        box = replay_probe.Sandbox(work)
        counter = work / "runs.txt"
        # bytecode written, as in a session, so a mutant run on another text's `.pyc` shows
        del box.environment["PYTHONDONTWRITEBYTECODE"]
        box.environment["PYTHONPYCACHEPREFIX"] = str(work / "pycache")
        box.git("checkout", "-qb", "change")
        (box.repository / "parts.py").write_text(PARTS)
        (box.repository / "ended.py").write_bytes(b"def ended(number):\r\n    return number + 21\r\n")
        (box.repository / "compiled.py").write_text(COMPILED)
        (box.repository / "fixtures").mkdir()
        (box.repository / "fixtures" / "start-child.py").write_text(CHILD)
        runs = []
        # a check or runner that runs outside the trace is run for every mutant, so the second sweep is what the first must find
        for prefix, escape in (("", ""), ("env -u PYTHONPATH ", "isolated()\n")):
            for name, code in RUNNERS.items():
                (box.repository / "fixtures" / name).write_text(RUNNER_HEAD.format(name=name, lib=LIB, counter=str(counter)) + escape + code)
            box.git("add", "-A")
            box.git("commit", "-qm", "change")
            counter.write_text("")
            body = "## Definition of done\n\n" + "".join(
                f"{number}. [check] **The {name} check holds**: `echo {name} >> {counter}; {command.format(prefix=prefix)}` prints `{value}`; on base nothing.\n"
                for number, (name, command, value) in enumerate(PART_CHECKS, 1))
            done = box.python(SCRIPT, "--hunks", "--each", "--ref", "main", "--jobs", "1", "--fresh", replay_probe.write_text(work, "body.md", body), timeout=900)
            ran = counter.read_text().split()
            runs.append((done.returncode, sorted(match[0] for match in FINDING.finditer(done.stdout)), {name: ran.count(name) for name in sorted(set(ran))}, done.stdout + done.stderr))
        reached, full = runs
        cases.step("reached-lines", reached[:2] == full[:2] and any("unneeded" in line or "surviving" in line for line in reached[1]) and reached[2] == TRACED_RUNS,
                   f"runs {reached[2]} of {full[2]}, same findings {reached[:2] == full[:2]}\n{reached[1]}\n{full[1]}\n{reached[3][-1500:] if reached[:2] != full[:2] else ''}")


def main(args):
    parser = usage_parser.parser(__doc__)
    parser.add_argument("--case", action="append")
    options, rest = parser.parse_known_args(args)
    if rest:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(rest))
    cases = replay_probe.Cases(only=options.case or ())
    if cases.wanted("reached-lines"):
        reached_lines(cases)
    if any([cases.wanted(name) for name in ("reach-kept", "checkout-pass-kept", "index-pass-runs")]):
        reach_kept(cases)
    if cases.wanted("key-inputs"):
        key_inputs(cases)
    if any([cases.wanted(name) for name in ("same-findings-fewer-checks", "second-sweep-replayed", "timeout-not-kept")]):
        swept_again(cases)
    return cases.finish()


KEPT_TESTS = ["python3 -c 'import a, sys; sys.exit(a.one(1) != 2)'", "python3 -c 'import b, sys; sys.exit(b.two(3) != 6)'"]


def reach_kept(cases):
    with replay_probe.scratch("hunk-reach-kept-") as work:
        box = replay_probe.Sandbox(work)
        box.git("checkout", "-qb", "change")
        (box.repository / "a.py").write_text("def one(number):\n    return number + 1\n")
        (box.repository / "b.py").write_text("def two(number):\n    return number * 2\n")
        (box.repository / "notes.md").write_text("Two helpers.\n")
        box.git("add", "a.py", "b.py", "notes.md")
        box.git("commit", "-qm", "change")
        counter = work / "runs.txt"
        body = replay_probe.write_text(box.work, "body.md", "## Definition of done\n\n" + "".join(CHECK.format(n=n, counter=counter, test=test) for n, test in enumerate(KEPT_TESTS, 1)))
        at_head = box.python(SCRIPT, body, timeout=300)
        first = sweep(box, counter, tests=KEPT_TESTS)
        made = re.findall(r"mutant \d+ of (\d+) in a\.py", first[3])
        (box.repository / "b.py").write_text("def two(number):\n    return 2 * number\n")
        (box.repository / "notes.md").write_text("Two small helpers.\n")
        box.git("commit", "-qam", "edit")
        (box.repository / "scratch.txt").write_text("untracked\n")
        dirty = box.python(SCRIPT, body, timeout=300)
        again = sweep(box, counter, tests=KEPT_TESTS)
        fresh = sweep(box, counter, "--fresh", tests=KEPT_TESTS)
        (box.repository / "notes.md").write_text("Two tiny helpers.\n")
        box.git("commit", "-qam", "note")
        noted = sweep(box, counter, tests=KEPT_TESTS)
        swept = len(re.findall(r"run-criteria: (?:reverting|mutant) ", noted[3]))
        cases.step("reach-kept", made and f"cached: {made[0]} reverts and mutants replayed" in again[3] and again[:2] == fresh[:2] and again[2] < fresh[2]
                   and noted[:2] == fresh[:2] and f"cached: {swept} reverts and mutants replayed" in noted[3],
                   f"a.py mutants: {made}; runs {again[2]} against fresh {fresh[2]}\n{again[3]}\n-- fresh:\n{fresh[3]}\n-- after a note's edit:\n{noted[3]}")
        cases.step("checkout-pass-kept", at_head.returncode == dirty.returncode == 0 and "cached: 2 checks replayed" in first[3] and "checks replayed" not in again[3],
                   f"{at_head.stdout}\n{first[3]}\n-- after an untracked file:\n{again[3]}")
        (box.repository / "scratch.txt").unlink()
        (box.repository / "notes.md").write_text("Two helpers, kept.\n")
        box.git("commit", "-qam", "again")
        box.git("rm", "-q", "--cached", "notes.md")
        staged = box.python(SCRIPT, body, timeout=300)
        unstaged = sweep(box, counter, tests=KEPT_TESTS)
        box.git("reset", "-q")
        cases.step("index-pass-runs", staged.returncode == 0 and "checks replayed" not in unstaged[3], f"{staged.stdout}\n-- after `git rm --cached`:\n{unstaged[3]}")


# a check outside the change that runs the shell script and the program from Python, so the trace follows it and sees they run by programs it does not trace
CALLER = "import subprocess, sys\nruns = [subprocess.run(argv, capture_output=True, text=True).stdout for argv in ([\"sh\", \"run.sh\"], [\"./program\"])]\nsys.exit(runs != [\"ok\\n\", \"yes\\n\"])\n"


def replayed(text):
    """The reverts and mutants a sweep's output says it replayed."""
    found = re.search(r"cached: (\d+) reverts and mutants replayed", text)
    return int(found[1]) if found else 0


def key_inputs(cases):
    with replay_probe.scratch("hunk-key-inputs-") as work:
        box = replay_probe.Sandbox(work)
        box.git("checkout", "-qb", "change")
        files = {"pkg/__init__.py": "", "pkg/c.py": "BASE = 1\n", "a.py": "from pkg.c import BASE\n\n\ndef one(number):\n    return number + BASE\n",
                 "b.py": "def two(number):\n    return number * 2\n", "notes.md": "Two helpers.\n", "words.txt": "one\n", "run.sh": "echo ok\n",
                 "program": "#!/bin/sh\necho yes\n"}
        for name, text in files.items():
            (box.repository / name).parent.mkdir(parents=True, exist_ok=True)
            (box.repository / name).write_text(text)
        (box.repository / "program").chmod(0o755)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        counter = work / "runs.txt"
        outside = work / "outside"
        outside.mkdir()
        caller = replay_probe.write_text(work, "caller.py", CALLER)
        tests = [*KEPT_TESTS, f"python3 {caller}"]

        def edited(name, text, *flags, tests=tests):
            """The sweep's output after a commit that makes NAME hold TEXT."""
            (box.repository / name).write_text(text)
            box.git("commit", "-qam", f"edit {name}")
            return sweep(box, counter, *flags, tests=tests)[3]

        first = sweep(box, counter, tests=tests)[3]
        b_mutants = int(re.findall(r"mutant \d+ of (\d+) in b\.py", first)[0])
        seen = {"timeout": edited("notes.md", "Two small helpers.\n", "--timeout", "901")}
        box.git("checkout", "-q", "main")
        (box.repository / "extra.txt").write_text("more\n")
        box.git("add", "extra.txt")
        box.git("commit", "-qm", "base")
        box.git("checkout", "-q", "change")
        box.git("rebase", "-q", "main")
        seen["base"] = sweep(box, counter, tests=tests)[3]
        seen["package"] = edited("pkg/c.py", "BASE = 1  # one\n")
        seen["shell script"] = edited("run.sh", "echo ok  # same\n")
        seen["program"] = edited("program", "#!/bin/sh\necho yes  # same\n")
        far = [*tests, f"ls {outside} >/dev/null"]
        sweep(box, counter, tests=far)
        seen["outside folder"] = sweep(box, counter, tests=far)[3]
        far_file = replay_probe.write_text(work, "far.txt", "one\n")
        read_far = [*tests, f"cat {far_file} >/dev/null"]
        sweep(box, counter, tests=read_far)
        far_file.write_text("two\n")
        seen["outside file"] = sweep(box, counter, tests=read_far)[3]
        read = [*tests, "python3 -c pass && grep -qx one words.txt"]
        before = sweep(box, counter, tests=read)[3]
        seen["data read"] = edited("notes.md", "Two tiny helpers.\n", tests=read)
        reverts = len(re.findall(r"run-criteria: reverting ", before))
        swept = len(re.findall(r"run-criteria: (?:reverting|mutant) ", before))
        wanted = {"timeout": 0, "base": 0, "package": b_mutants, "shell script": 0, "program": 0, "outside folder": 0, "outside file": 0, "data read": swept - reverts}
        got = {name: replayed(text) for name, text in seen.items()}
        cases.step("key-inputs", got == wanted, f"replayed {got}, not {wanted}\n" + "\n".join(f"-- {name}:\n{text}" for name, text in seen.items()))


def swept_again(cases):
    with replay_probe.scratch("hunk-speed-") as work:
        box = replay_probe.Sandbox(work, commit=False)
        # the sweep's jobs see an idle machine, since under load its pacing runs them one at a time
        site = work / "site"
        site.mkdir()
        (site / "sitecustomize.py").write_text("import os\nos.getloadavg = lambda: (0.0, 0.0, 0.0)\n")
        box.environment["PYTHONPATH"] = str(site)
        (box.repository / "data.txt").write_text("one two three four five\n")
        box.git("add", "-A")
        box.git("commit", "-qm", "base")
        box.git("checkout", "-qb", "change")
        (box.repository / "tool.py").write_text(TOOL)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        counter, outside = work / "runs.txt", work / "outside.txt"
        outside.write_text("one\n")
        tests = [f"cat {outside} >/dev/null", *TESTS[1:]]
        after = sweep(box, counter, tests=tests)
        alone = sweep(box, counter, "--jobs", "1", "--fresh", tests=tests)
        cases.step("same-findings-fewer-checks", after[:2] == alone[:2] == (1, OLD_LINES) and alone[2] < OLD_RUNS,
                   f"{alone[2]} checks run in one job against {OLD_RUNS}\n{after[3]}")
        again = sweep(box, counter, tests=tests)
        runs = {"reworded": sweep(box, counter, tests=[*tests[:2], "true && " + tests[2]])}
        outside.write_text("two\n")
        runs["outside file"] = sweep(box, counter, tests=tests)
        (box.repository / "data.txt").write_text("one two three four five\n\n")
        box.git("commit", "-qam", "data")
        runs["data edited"] = sweep(box, counter, tests=tests)
        swept = [name for name, run in runs.items() if run[2] < 33 + 3 * (name != "data edited")]
        cases.step("second-sweep-replayed", again[:2] == after[:2] and again[2] == 0 and "cached: 33 reverts and mutants replayed" in again[3]
                   and all(run[1][1:] == after[1][1:] for name, run in runs.items() if name != "data edited") and not swept,
                   f"again ran {again[2]} checks; swept too little: {swept}; " + ", ".join(f"{name} {run[2]}" for name, run in runs.items()) + f"\nagain:\n{again[3]}")
        slow = replay_probe.Sandbox(work / "slow")
        slow.git("checkout", "-qb", "change")
        (slow.repository / "slow.py").write_text(SLOW)
        slow.git("add", "-A")
        slow.git("commit", "-qm", "change")
        body = replay_probe.write_text(work, "slow.md", SLOW_CHECK.format(counter=counter))
        runs = []
        for _ in range(2):
            counter.write_text("")
            done = slow.python(SCRIPT, "--hunks", "--each", "--timeout", "3", "--ref", "main", body, timeout=300)
            runs.append((done.returncode, len(counter.read_text().split()), done.stdout + done.stderr))
        cases.step("timeout-not-kept", runs[0][0] == runs[1][0] and runs[1][1] == 2 and "cached: 3 reverts and mutants replayed" in runs[1][2],
                   f"checks run: {[run[1] for run in runs]}\n{runs[1][2]}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
