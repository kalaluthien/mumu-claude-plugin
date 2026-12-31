#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Lint a task's criteria, or run its `[check]`s at the head, on the base, against each hunk of the change or on a sample, and print the table the worker
comments on the task.

usage: run-criteria.py lint [--title <title>] [--reason <what changed>] [<task | body-file>]
usage: run-criteria.py run <task | body-file>
usage: run-criteria.py base [--ref <base>] <task | body-file>
usage: run-criteria.py sweep [--ref <base>] [--since <sha>] <task | body-file>
usage: run-criteria.py progress
usage: run-criteria.py since <sha> <task | body-file>
usage: run-criteria.py sample <n>=<sample-file>... <body-file>

A task is its number, `#n` or url, read from the board of the checkout `--repository <folder>` names, else of the current one; a body file is read from that folder.
Each check runs in that checkout's root, or in a copy of it, and is killed with every process below it or in its group past {CHECK_SECONDS} s of its own time, or once its processes hold more than {CHECK_MEMORY} % of the machine's memory, either of which is a `fail`, in a `sweep` too, where the hunk then counts as needed; in a copy `CARGO_TARGET_DIR` is unset, so each builds in its own `target/`. A stopped call kills its checks and removes its temporary folders.
`lint` prints `<position>: <defects>` per criterion or line of the body's form task-grammar.md refuses, each defect's fix once, and a `write: <defect>` line for each that `use-board.py file` would refuse in the body or `--title`, or `edit` in `--reason`; exit 1 on any but `no covers`, `no failure path` and `bare timeout`, which warn.
`run` prints `REPORTED: criteria at <sha>` and a row per criterion: `pass` or `fail` for a `[check]` in the scenario form (exit 0, last line `PASS`, no line `FAIL` or opening `fail `), `judged` for a `[score]`, `unclear` for one in no scenario form or printing a line that opens `UNCLEAR:`. `run` also calls `unclear`, and never starts, a check saying `slot: <command in a code span>` whose command, a test that the caller holds a scarce resource, exits non-zero.
`run` then prints `BLOCKED due: <name>` for a criterion that failed {SAME_FAILS} times with the same output, the task's earlier tables counted, and how many criteria were `added or reworded` or `dropped since the first table`; exit 1 on any `fail`. `run` keys a criterion's kind, name and details by its `sha-256`.
`run` saves the first pipe stage of a live check, one that runs `claude -p` in that stage alone and says `watches: <path>...`, and replays it until the stage or a watched file changes. `run` counts each new session toward the task's `decide --live-runs <n>`, else {LIVE_RUNS}, per worktree; at the cap the check does not run and `BLOCKED due: live runs` follows.
`base` runs each `[check]` in an export of the base, `--ref` else the first of `origin/HEAD`, `origin/main`, `main`, and never fetches: `base ok` when its last line is `FAIL`, or every output line says a file the export lacks is missing, `wrong base` otherwise, `unclear` for a git check, as the export has no `.git`, or as `run` says; exit 1 on any `wrong base`.
`sweep` runs the `[check]`s that pass in a clone of the head, then reverts each file the change made and each hunk of a file some check needs, and prints `<file>:<line>: unneeded hunk` for each revert no check fails, exit 1 on any, and in its summary the head it swept, by which a judge knows a kept answer for the one it would get. `sweep --since <sha>` reverts only the hunks changed since that sha. `sweep` leaves a Markdown hunk to the judge.
`sweep` runs a check saying `paid: <n>` at most n times, its head run among them, and a live check up to its cap; a revert only such a check could judge prints `<file>:<line>: not swept by <n>`.
`sweep`, started again after a stop on the same head, base, options and criteria, goes on from each pass or fail it kept.
`sweep` keeps its clones in `run-criteria-clones-<first commit>` of the temporary folder, where the next one of the same repository or a clone of it makes them anew at its own head and gives them what the last ones built in `target/`, unless a check was killed there; removing that folder frees its disk and costs one cold build.
`sweep` runs {PACE[start]} checks at once at first, never more than half of the cores or of `PYTHON_CPU_COUNT`; every {PACE[every]} s it takes one more while the loads of one and five minutes are below {PACE[up]}% of a core for each core, one fewer above {PACE[down]}%.
`sweep` waits until no other of the same repository runs, first come first served, those of its clones too, and says whose go before it, as `progress` says that it waits; it sweeps the head it was started at, and one started inside a turn waits for none.
`progress` prints what each `run`, `base`, `sweep` and whole check of this repository did, runs now and has left, one stopped within the last day as partial, and disturbs none.
`since` prints `<n>: judge again` with the parts of its `covers:` that changed since the sha, or `<n>: unchanged since <sha>: keep its verdict`; a part is a path, a folder or `<path>#<section>`, a Markdown heading's anchor. `since` has a criterion with no `covers:` judged again, and when every one has it, prints `<file>:<line>: covered by no criterion` for each changed line outside them.
`sample` runs criterion n at the head with its first pipe stage replaced by `cat <sample-file>`: `pass ok` when it passes, `wrong pass` when it does not, `unclear` with no sample or a first stage it cannot split surely, or as `run` says; exit 1 on any `wrong pass`."""
import concurrent.futures
import contextlib
import filecmp
import hashlib
import json
import os
import pathlib
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import machine  # noqa: E402
import model  # noqa: E402
import own_time  # noqa: E402
import policy  # noqa: E402
import progress  # noqa: E402
import rules  # noqa: E402
import shell  # noqa: E402
import store  # noqa: E402
import turns  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(CHECK_SECONDS=policy.CHECK_SECONDS, CHECK_MEMORY=policy.CHECK_MEMORY, LIVE_RUNS=policy.LIVE_RUNS, SAME_FAILS=policy.SAME_FAILS, PACE=policy.PACE)
HEADER = f"{model.INFORM}: {model.CRITERIA_REPORT}"
CELL = 160
NO_FORM = "no `[check]` in the scenario form"
CAPPED = "live-run cap of {} reached"
EXECUTABLE, LINK, SUBMODULE = "100755", "120000", "160000"  # the modes git gives them
# only a program that runs the missing file says so; a read of it names its own program first
MISSING_FILE = re.compile(r"can't open file '(?P<python>[^']+)': \[Errno 2\]|^(?:ba|z)?sh(?:: \w+ \d+)?: (?P<shell>[^:]+): No such file or directory$"
                          r'|^error: Module not found "(?P<bun>[^"]+)"$')
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
WRONG_BASE_FIX = """
To fix a `wrong base` row, make the check's last line exactly `FAIL` on the base: run that line on the base and read what it prints; pin what varies,
such as `LC_ALL=C` before a sorted list, and put `2>&1` before a pipe into `grep -c`.
A check that gives an old script a new word passes there when the script ignores the word: match a line only the new code prints.
A check that runs a case file the change adds a case to passes there too, since the base holds the old file: write the scenario in the command."""


def git(*argv, cwd=None):
    return subprocess.run(["git", *argv], cwd=cwd, capture_output=True, text=True).stdout.strip()


def commit(text):
    found = git("rev-parse", "--verify", "--quiet", f"{text}^{{commit}}")
    if not found:
        raise ValueError("names no commit here; fetch it first")
    return found


def task_of(text):
    """The task TEXT names: a body file's text with no comments, else the board's task with its comments."""
    path = pathlib.Path(text)
    if "\n" not in text and len(text) < 1024 and path.is_file():
        return {"body": path.read_text(), "comments": []}
    try:
        number = board.task_ref(text).number
    except board.ForeignRef as e:
        raise ValueError(f"is no file here, and {e}") from e
    found = board.fresh(number)
    if found is None:
        raise LookupError(f"is no file here, and the board holds no task #{number}")
    return found


def sample_of(text):
    position, _, file = text.partition("=")
    if not position.isdigit() or not pathlib.Path(file).is_file():
        raise ValueError("wants <n>=<sample-file>, a criterion's number and a file")
    return int(position), os.path.abspath(file)


def run(command, cwd):
    """(exit status, or None once it had policy.CHECK_SECONDS of its own time or held too much memory, stdout and stderr as one text) of COMMAND in bash. It takes a place on the machine first, so its time starts after the wait."""
    with turns.place("run-criteria.py", ending.is_set) as environment:
        return run_placed(command, cwd, {**os.environ, **environment})


def run_placed(command, cwd, environment):
    process = subprocess.Popen(["bash", "-c", command], cwd=cwd, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               encoding="utf-8", errors="backslashreplace", start_new_session=True)
    running.add(process.pid)
    cut.append(cwd)
    if ending.is_set():  # a job thread started it as the signal came
        os.killpg(process.pid, signal.SIGKILL)
    most = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") * policy.CHECK_MEMORY / 100
    held = [0]

    def looked(clock):
        held.append(sum(one.memory for one in {**own_time.group(process.pid), **clock.seen}.values()))
        return held[-1] > most
    try:
        out, _ = own_time.finish(process, policy.CHECK_SECONDS, waiting=turns.waits, looked=looked)
        status = process.returncode
        if not ending.is_set():
            cut.remove(cwd)
    except own_time.Spent as e:
        out, status = f"timed out after {policy.CHECK_SECONDS} s of its own time; make the check faster: {e.clock.told()}", None
        if held[-1] > most:
            out = f"ended as its processes held {held[-1] / 2**30:.1f} GB, more than {policy.CHECK_MEMORY} % of this machine's memory: {e.clock.told()}"
            print(f"run-criteria.py: a check was {out}", file=sys.stderr, flush=True)  # a sweep shows no output of a check
        shell.stop_all(process)  # one of the tree may have a group of its own
    with contextlib.suppress(ProcessLookupError, PermissionError):  # macOS answers a group whose last process just ended with the second
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()  # never the output after a timeout, which a process that left the group may hold open
    running.discard(process.pid)
    return status, out.strip()


running, ending = set(), threading.Event()
cut = []  # the folder of each check that runs or was killed, whose build may be half written
kept_run = []
STARTED = os.getcwd()  # before `--repository` moves the process


def end(number, _frame):
    """Kills each running check, then unwinds by SystemExit, so each `with` block removes its temporary folder and the pool starts no queued job."""
    for each in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(each, signal.SIG_IGN)  # a second signal would cut the removal short, or wait for ever on the lock of `ending`
    ending.set()
    if kept_run:
        kept_run[-1].stop(number)
    for pid in list(running):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(pid, signal.SIGKILL)
    sys.exit(128 + number)


def remove_dead():
    """Removes the temporary folders of each run a SIGKILL ended, each named with its run's pid."""
    for path in pathlib.Path(tempfile.gettempdir()).glob("run-criteria-*"):
        try:
            if found := re.match(r"run-criteria-[a-z]+-(\d+)-", path.name):
                os.kill(int(found[1]), 0)
        except ProcessLookupError:
            shutil.rmtree(path, ignore_errors=True)
        except OSError:  # another user's process
            pass


class Live:
    def __init__(self, root, task, strict=True):
        cap = model.live_runs(task)
        self.cap = policy.LIVE_RUNS if cap is None else cap
        folder = store.home() or pathlib.Path(root)
        self.saved = folder / "live"
        self.counted = folder / "live-runs" / pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=root)).name
        self.replayed, self.capped, self.strict, self.lock = 0, False, strict, threading.Lock()

    def used(self):
        return len(self.counted.read_text().split()) if self.counted.exists() else 0

    def run(self, first, rest, paths, cwd):
        """(status, output) of the stages after FIRST on its transcript; status None with CAPPED at the cap.
        A watched path missing at the head is a typo that would pin the key; on the base it may not exist yet."""
        with self.lock:
            missing = [path for path in paths if self.strict and not pathlib.Path(cwd, path).exists()]
            if missing:
                return 1, f"watched path not found: {' '.join(missing)}"
            digest = hashlib.sha256(first.encode())
            for path in paths:
                top = pathlib.Path(cwd, path)
                for file in [top] if top.is_file() else sorted(file for file in top.rglob("*") if file.is_file() and ".git" not in file.parts):
                    digest.update(str(file.relative_to(cwd)).encode() + b"\0" + file.read_bytes())
            self.saved.mkdir(parents=True, exist_ok=True)
            transcript, status = self.saved / digest.hexdigest()[:16], 0
            if transcript.exists():
                self.replayed += 1
            elif self.used() >= self.cap:
                self.capped = True
                return None, CAPPED.format(self.cap)
            else:
                status, out = run(first, cwd)
                self.counted.parent.mkdir(parents=True, exist_ok=True)
                with self.counted.open("a") as counted:
                    counted.write(transcript.name + "\n")
                if status is None:
                    return status, out
                transcript.write_text(out)
        result = run(f"cat {shlex.quote(str(transcript))} |{rest}", cwd)
        if status:  # a failed session, such as a rate limit, is never replayed
            transcript.unlink(missing_ok=True)
        return result

    def report(self):
        if not (self.replayed or self.used() or self.capped):
            return ""
        due = f"\nBLOCKED due: live runs reached the cap of {self.cap}; ask your manager by `BLOCKED:` to raise it." if self.capped else ""
        return f"\nlive runs: {self.used()} of {self.cap} started, {self.replayed} replayed from a saved transcript{due}"


def execute(detail, cwd, live):
    """(status, output) of a `[check]`, its live first stage replayed from a saved transcript; an `UNCLEAR:` line, never a run, outside its slot."""
    if (gate := rules.slot(detail)) is not None:
        status, out = run(gate, cwd) if gate else (1, "`slot:` names no command in a code span")
        if status != 0:
            return 3, f"{rules.UNCLEAR} not run outside its slot: `{gate}` exited {status}: {out}"
    stages = rules.live_stage(detail)
    return live.run(*stages, rules.watched(detail), cwd) if stages else run(rules.command_of(detail), cwd)


def keep(verb, task, root, again, inputs=None):
    named = f"#{task['number']}" if task.get("number") else f"body file {hashlib.sha256(task['body'].encode()).hexdigest()[:8]}"
    kept_run.append(progress.Run(f"{verb} of {named}", root, again, inputs))
    return kept_run[-1]


def criteria(task):
    """[(label, kind, name, detail)] of the task's criteria, a `[task]` part never among them."""
    return [(str(n), kind or "", name or detail, detail if name else "") for n, (_, kind, name, detail) in enumerate(model.done_items(task["body"])[0], 1)]


def cell(text):
    text = " / ".join(line.strip() for line in text.splitlines() if line.strip()).replace("|", "\\|")
    mark = "… " + hashlib.sha256(text.encode()).hexdigest()[:12]  # so two outputs cut to one prefix stay two
    return text if len(text) <= CELL else text[:CELL - len(mark)] + mark


def table(header, columns, rows):
    print(f"{header}\n\n| " + " | ".join(columns) + " |\n|" + " --- |" * len(columns))
    for cells in rows:
        print("| " + " | ".join([cells[0], cells[1].replace("|", "\\|"), *cells[2:]]) + " |")


def close(notes, live, kept):
    if tail := notes + live.report():
        print(tail)
    kept.end()


def root_of():
    root = git("rev-parse", "--show-toplevel") or os.getcwd()
    started = git("rev-parse", "--show-toplevel", cwd=STARTED)
    if started and started != root:
        print(f"run-criteria.py: checks run in {root}, which --repository names, not in {started}, where the call started", file=sys.stderr)
    return root


def own_copies(folder):
    # mise refuses an untrusted mise.toml, so a pinned toolchain would fail every check in a copy
    os.environ["MISE_TRUSTED_CONFIG_PATHS"] = os.pathsep.join(filter(None, [os.environ.get("MISE_TRUSTED_CONFIG_PATHS"), str(pathlib.Path(folder).resolve())]))
    # copies sharing one target folder overwrite each other's builds
    os.environ.pop("CARGO_TARGET_DIR", None)


def base_of(ref):
    known = [ref, git("symbolic-ref", "--short", "refs/remotes/origin/HEAD"), *(name for name in ("origin/main", "main") if git("rev-parse", "--verify", "--quiet", name))]
    return next(filter(None, known), None) or sys.exit("run-criteria.py: found no origin/HEAD, origin/main or main; name the base with --ref")


def lint(options):
    if options.task is None and options.title is None and options.reason is None:
        shell.refuse(__doc__, "run-criteria.py: lint: give a task, a body file, --title or --reason")
    flagged = rules.lint(options.task["body"], board.script_text) if options.task else []
    written = (board.defects("file", options.task["body"]) if options.task else []) + \
        (board.defects("title", options.title) if options.title is not None else []) + (board.defects("reason", options.reason) if options.reason is not None else [])
    for position, _, found in flagged:
        print(f"{position}: {', '.join(found)}")
    for name in dict.fromkeys(name for _, _, found in flagged for name in found):
        print(f"- {name}: {rules.FIX[name]}")
    for found in written:
        print(f"write: {found}")
    return 1 if written or any(set(found) - rules.WARNINGS for _, _, found in flagged) else 0


def row(label, kind, name, detail, cwd, live):
    if kind == "score":
        return label, name, "judged", "not run: a score is judged"
    if kind != "check" or rules.command_of(detail) is None:
        return label, name, "unclear", f"not run: {NO_FORM}"
    status, out = execute(detail, cwd, live)
    return label, name, rules.check_verdict(status, out), cell(out)


def table_rows(comment):
    rows = [[part.strip() for part in re.split(r"(?<!\\)\|", line)[1:-1]] for line in comment["text"].splitlines()]
    return [cells for cells in rows if len(cells) == 5 and cells[0] != "#" and not set(cells[0]) <= set("- ")]


def tables(task):
    """The rows of each criteria table reported on TASK, its opening line being the report's own or, beside another line, one of the text."""
    return [table_rows(comment) for comment in task["comments"] if comment["kind"] == "report"
            and (comment["line"].startswith(model.CRITERIA_REPORT) or f"\n{model.CRITERIA_REPORT}" in comment["text"] and table_rows(comment))]


def run_at_head(options):
    root, task = root_of(), options.task
    live, rows, kept = Live(root, task), [], keep("run", task, root, "the same command runs every check again")
    kept.plan(f"{label}. {name}" for label, _, name, _ in criteria(task))
    for label, kind, name, detail in criteria(task):
        with kept.item(f"{label}. {name}") as said:
            cells = row(label, kind, name, detail, root, live)
            said += cells[2:]
        rows.append((*cells, hashlib.sha256("\0".join((kind, name, detail)).encode()).hexdigest()[:16]))
    dirty = " with uncommitted changes" if git("status", "--porcelain", cwd=root) else ""
    table(f"{HEADER}{git('rev-parse', 'HEAD', cwd=root)}{dirty}", ("#", "criterion", "result", "output", "sha-256"), rows)
    earlier = {}
    for cells in (cells for rows_of in tables(task) for cells in rows_of):
        if cells[2] == "pass":
            earlier.pop(cells[4], None)
        elif cells[2] == "fail":
            earlier.setdefault(cells[4], []).append(cells[3])
    notes = [f"BLOCKED due: {name} failed with the same output {times} times; ask your manager by `BLOCKED:`."
             for _, name, result, out, mark in rows if result == "fail" and (times := earlier.get(mark, []).count(out) + 1) >= policy.SAME_FAILS]
    if tables(task):
        first = {cells[4]: cells[0] for cells in tables(task)[0]}
        notes += [f"added or reworded since the first table: {label}" for label, *_, mark in rows if mark not in first]
        notes += [f"dropped since the first table: {label}" for mark, label in first.items() if mark not in {cells[4] for cells in rows}]
    close("".join(f"\n{note}" for note in notes), live, kept)
    return 1 if any(cells[2] == "fail" for cells in rows) else 0


def run_on_base(options):
    root, task, ref = root_of(), options.task, base_of(options.ref)
    live, rows, kept = Live(root, task, strict=False), [], keep("base", task, root, "the same command runs every check again")
    kept.plan(f"{label}. {name}" for label, _, name, _ in criteria(task))
    with tempfile.TemporaryDirectory(prefix=f"run-criteria-base-{os.getpid()}-") as folder:
        own_copies(folder)
        copy = pathlib.Path(folder, "tree")
        copy.mkdir()
        archive = pathlib.Path(folder, "tree.tar")
        if subprocess.run(["git", "archive", "--output", archive, ref], cwd=root).returncode or subprocess.run(["tar", "-x", "-f", archive, "-C", copy]).returncode:
            sys.exit(f"run-criteria.py: could not export {ref}")
        for label, kind, name, detail in criteria(task):
            if kind != "check" or rules.command_of(detail) is None:
                rows.append((label, name, "unclear", f"not run: {NO_FORM}"))
                continue
            with kept.item(f"{label}. {name}") as said:
                status, out = execute(detail, copy, live)
                missing = [MISSING_FILE.search(line) for line in out.splitlines()]
                absent = out and all(missing) and not any((copy / next(filter(None, hit.groups()))).exists() for hit in missing)
                unclear = "not a git repository" in out or rules.check_verdict(status, out) == "unclear"
                rows.append((label, name, "unclear" if unclear else "base ok" if out.splitlines()[-1:] == ["FAIL"] or absent else "wrong base", cell(out)))
                said += rows[-1][2:]
    table(f"{model.INFORM}: base outputs at {ref} {git('rev-parse', '--short', ref, cwd=root)}", ("#", "criterion", "result", "output on base"), rows)
    wrong = any(cells[2] == "wrong base" for cells in rows)
    close(WRONG_BASE_FIX if wrong else "", live, kept)
    return 1 if wrong else 0


def patches(root, old, new):
    """[(file, line, patch)] of each hunk between OLD and NEW, read as latin-1, so each byte stays one character."""
    diff = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/", "-U0", old, new], cwd=root, capture_output=True)
    found = []
    for section in re.split(r"(?m)^(?=diff --git )", diff.stdout.decode("latin-1")):
        head, *hunks = re.split(r"(?m)^(?=@@ )", section)
        file = re.search(r"^\+\+\+ b/(.+?)\t?$|^--- a/(.+?)\t?$", head, re.M)
        for hunk in hunks:
            old, new = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", hunk).groups()
            found.append((next(name for name in file.groups() if name), int(new) or int(old), hunk.rstrip("\n") + "\n"))
    return found


def hunk_lines(patch):
    """The head lines a one-hunk patch spans; one that only removes spans the line before it."""
    start, count = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))?", patch).groups()
    return range(int(start), int(start) + int(count or "1")) or [int(start)]


def take_back(text, patch):
    """TEXT, read as latin-1, with the lines the one-hunk PATCH removed put back where it added them."""
    lines = re.findall(r"[^\n]*\n|[^\n]+", text)
    header, _, body = patch.partition("\n")
    start, count = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))?", header).groups()
    count = 1 if count is None else int(count)
    removed, before = [], ""
    for line in re.findall(r"[^\n]*\n|[^\n]+", body):
        if line[0] == "-":
            removed.append(line[1:])
        elif line[0] == "\\" and before == "-":
            removed[-1] = removed[-1].removesuffix("\n")
        before = line[0]
    first = int(start) if count == 0 else int(start) - 1
    lines[first:first + count] = removed
    return "".join(lines)


def changed_lines(root, since):
    """{file: head lines} each hunk between SINCE and the head touches; an empty set stands for a file changed whole, with no hunk read."""
    found = {file: set() for file in git("diff", "--no-renames", "--name-only", since, "HEAD", cwd=root).splitlines()}
    for file, _, patch in patches(root, since, "HEAD"):
        found.setdefault(file, set()).update(hunk_lines(patch))
    return found


def own_code():
    """A sha-256 of the code that runs and judges a check, since another version may judge it otherwise."""
    files = [pathlib.Path(__file__).resolve(), *sorted(pathlib.Path(rules.__file__).resolve().parent.glob("*.py"))]
    return hashlib.sha256(sys.version.encode() + b"".join(file.read_bytes() for file in files)).hexdigest()


def clone(copy, root, head, refs):
    """Whether COPY is now a clone of ROOT at HEAD with REFS, lines of `git update-ref --stdin`, which fail once an object is gone."""
    subprocess.run(["git", "init", "-q", copy], check=True)
    # read in place, so a clone duplicates none
    objects = pathlib.Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root), "objects")
    (copy / ".git/objects/info/alternates").write_text(f"{objects}\n")
    return not (subprocess.run(["git", "-C", copy, "update-ref", "--stdin"], input=refs.encode(), capture_output=True).returncode
                or subprocess.run(["git", "-C", copy, "checkout", "-q", head], capture_output=True).returncode)


def take_build(copy, left):
    """Gives the new clone COPY the `target` of LEFT, the clone before it at the same path, and each file that is as it was there its time there, so a build sees just the change."""
    for name in git("ls-files", "-z", cwd=copy).split("\0"):
        new, old = copy / name, left / name
        if new.is_file() and old.is_file() and not (new.is_symlink() or old.is_symlink()) and filecmp.cmp(old, new, shallow=False):
            os.utime(new, ns=(old.stat().st_atime_ns, old.stat().st_mtime_ns))
    git("update-index", "-q", "--refresh", cwd=copy)  # else `git diff-index` takes each such file for a changed one
    if (left / "target").is_dir() and not (copy / "target").exists():
        (left / "target").rename(copy / "target")


def built(copy):
    return {str(path) for path in (copy / "target").rglob("*")}


class Pace:
    """The clones of a sweep, at most MOST at once, each made by MAKE of its number when first needed: as many run as `policy.PACE` lets the machine's load give, looked at before each check starts."""

    def __init__(self, most, make):
        self.most, self.make, self.spare, self.made, self.out = most, make, [], 0, 0
        self.allowed = 1 if max(machine.loads()) > policy.PACE["down"] else min(policy.PACE["start"], most)
        self.looked, self.changed = time.time(), threading.Condition()

    def look(self):
        if time.time() - self.looked >= policy.PACE["every"]:
            self.looked, load = time.time(), max(machine.loads())
            self.allowed = max(1, self.allowed - 1) if load > policy.PACE["down"] else min(self.most, self.allowed + (load < policy.PACE["up"]))

    @contextlib.contextmanager
    def clone(self):
        """A clone no other check uses, inside."""
        with self.changed:
            while self.look() or self.out >= self.allowed:
                self.changed.wait(10)  # the load may fall while no check ends
            self.out += 1
            copy, number = self.spare.pop() if self.spare else None, self.made
            self.made += copy is None
        try:
            copy = copy or self.make(number)
            yield copy
        finally:
            with self.changed:
                self.out -= 1
                self.spare += [copy] if copy else []
                self.changed.notify_all()


def first_commit(root, head):
    """What names the repository of ROOT: a clone, such as a judge's, shares its first commit and nothing else that does."""
    return "".join(git("rev-list", "--max-parents=0", head, cwd=root).split()[-1:])[:12]


@contextlib.contextmanager
def sweeps_turn(root, head, kept):
    """The turn of a sweep of HEAD, held inside, its wait shown in KEPT; yields what starts its time anew at each check, so the limit is one check's and a long sweep keeps its turn."""
    if os.environ.get(turns.HELD):  # one that waits inside a turn could wait for the very session that waits for that turn
        yield lambda: None
        return
    line, asked = f"sweep-{first_commit(root, head)}", time.time()
    kept.note(start=(wait := f"wait for the turn at {line}"))
    with turns.hold(line, agent.writer().name, ["run-criteria.py"], turns.most()) as turn:
        kept.note(over=wait)
        turns.log({"at": shell.stamp(), "resource": line, "repository": turns.repository(), "command": "run-criteria.py", "waited": round(time.time() - asked, 1), "ran": 0.0})  # its checks log their own runs
        yield turn.mark


def sweep(options):
    root, task, ref = root_of(), options.task, base_of(options.ref)
    # read once, so a commit made meanwhile is no part of what this sweep answers for
    head = git("rev-parse", "HEAD", cwd=root)
    base = git("merge-base", ref, head, cwd=root)
    hunks = [hunk for hunk in patches(root, base, head) if not hunk[0].endswith(".md")]
    if options.since:
        changed = changed_lines(root, options.since)
        hunks = [hunk for hunk in hunks if hunk[0] in changed and (not changed[hunk[0]] or set(hunk_lines(hunk[2])) & changed[hunk[0]])]
    checks = [(label, detail) for label, kind, _, detail in criteria(task) if kind == "check" and rules.command_of(detail)]
    kept = keep("sweep" + (f" since {options.since[:12]}" if options.since else ""), task, root, "the same command goes on from its passes and fails", {"head": head, "base": base, "since": options.since, "checks": checks, "code": own_code()})
    live, runs, lock = Live(root, task), dict(kept.was.begun), threading.Lock()
    with tempfile.TemporaryDirectory(prefix=f"run-criteria-sweep-{os.getpid()}-") as folder, contextlib.ExitStack() as holding:
        own_copies(folder)
        refs = kept.was.refs
        if refs and not clone(pathlib.Path(folder, "tried"), root, head, refs):
            kept.restart()
            refs, runs = "", {}
        if not refs:
            refs = git("for-each-ref", "--format=create %(refname) %(objectname)", cwd=root) + "\n"
            kept.note(refs=refs)

        def judged(label, detail, copy, *change):
            """The check's verdict on COPY, whose CHANGE from the head is a file and what stands in it, the one a stopped sweep kept if any; None when its paid runs or the live cap are spent."""
            key = hashlib.sha256(json.dumps([label, *change]).encode()).hexdigest()[:32]
            if key in kept.was.kept:
                return kept.was.kept[key]
            with lock:
                if (most := rules.paid(detail)) is not None and runs.get(label, 0) >= most:
                    return None
                renew()
                runs[label] = runs.get(label, 0) + 1
                kept.note(begun=label)
            status, out = execute(detail, copy, live)
            verdict = rules.check_verdict(status, out)
            # a status past 127 is a signal's; a session's stage replays from its own transcript
            if verdict in ("pass", "fail") and status is not None and 0 <= status < 128 and not rules.live_stage(detail):
                kept.note(kept=key, said=verdict)
            return None if status is None and out.startswith("live-run cap") or verdict == "unclear" else verdict

        renew = holding.enter_context(sweeps_turn(root, head, kept))  # only now, so it sweeps what it was asked at, whatever is committed while it waits
        # beside the temporary folders and not in the repository, whose own `mise.toml` or cargo config a tool would read above the clone
        (home := pathlib.Path(tempfile.gettempdir(), f"run-criteria-clones-{first_commit(root, head)}")).mkdir(exist_ok=True)
        if (held := progress.locked(home / "lock")) is None:  # another sweep is in them, as one inside a turn waits for none
            home = pathlib.Path(folder)
        else:
            holding.callback(os.close, held)  # before the turn goes on to a sweep that wants them
        own_copies(home)

        def set_up(n):
            copy, told, left = home / str(n), home / f"{n}.built", pathlib.Path(folder, f"left-{n}")
            # the system clears the temporary folder file by file, and a build that lost one may fail where a new one passes
            whole = told.exists() and built(copy).issuperset(told.read_text().splitlines())
            told.unlink(missing_ok=True)
            if copy.exists():
                copy.rename(left)
            if not clone(copy, root, head, refs):
                sys.exit(f"run-criteria.py: could not clone {root} at {head}")
            if whole:
                take_build(copy, left)
            holding.callback(lambda: copy in cut or told.write_text("\n".join(built(copy))))
            return copy
        pace = Pace(max(1, (os.cpu_count() or 2) // 2), set_up)
        passing, unjudged = [], []
        files = list(dict.fromkeys(file for file, _, _ in hunks))
        kept.plan([f"check {label} at the head" for label, _ in checks] + files, more=True)
        for label, detail in checks:
            with pace.clone() as copy, kept.item(f"check {label} at the head") as said:
                verdict = judged(label, detail, copy)
                said.append(verdict or "unclear")
            if verdict == "pass":
                passing.append((label, detail))
            else:
                print(f"{label}: {'fails' if verdict else 'could not be judged'} at the head, not swept")
            if verdict is None:  # it may need what the others do not, so that is named not swept and never unneeded
                unjudged.append(label)
        if not passing:
            print("no check passes at the head, so nothing was swept")
            kept.end()
            return 1

        def revert(item, file, text, form=""):
            with pace.clone() as copy, kept.item(item) as said:
                result = reverted(copy, file, text, form)
                said.append(result)
            return result

        def reverted(copy, file, text, form):
            """`needed`, `unneeded` or `not swept` and why, of writing TEXT, by git's mode FORM a link's target or a file's bytes, or removing FILE for None, in the clone COPY."""
            change = (file, None if text is None else hashlib.sha256(text).hexdigest())
            path, skipped = copy / file, next(iter(unjudged), None)
            link = os.readlink(path) if path.is_symlink() else None
            # none of these could be taken back and put back, and one below a link would be written elsewhere
            if form == SUBMODULE or link is None and path.is_dir() or any(folder.is_symlink() or folder.is_file() for folder in path.parents if folder.is_relative_to(copy) and folder != copy):
                return "not swept: a folder, a submodule or another file has its place"
            kept, mode = (path.read_bytes(), path.stat().st_mode) if link is None and path.exists() else (None, None)
            try:
                path.unlink(missing_ok=True)
                if text is not None:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if form == LINK:
                        path.symlink_to(os.fsdecode(text))
                    else:
                        path.write_bytes(text)
                        if mode is not None or form == EXECUTABLE:  # a check may start the file by its path
                            path.chmod(mode or 0o755)
                for label, detail in passing:
                    verdict = judged(label, detail, copy, *change)
                    if verdict == "fail":
                        return "needed"
                    skipped = skipped or (label if verdict is None else None)
                return f"not swept by {skipped}" if skipped else "unneeded"
            finally:
                path.unlink(missing_ok=True)
                if link is not None:
                    path.symlink_to(link)
                elif kept is not None:
                    path.write_bytes(kept)
                    path.chmod(mode)

        found = []
        with concurrent.futures.ThreadPoolExecutor(pace.most) as pool:
            def form(commit, file):
                return git("ls-tree", commit, "--", file, cwd=root).partition(" ")[0]

            def whole(file):
                shown = subprocess.run(["git", "cat-file", "blob", f"{base}:{file}"], cwd=root, capture_output=True)  # `git show` would list a folder that stood there
                return revert(file, file, None if shown.returncode else shown.stdout, form(base, file))
            wholes = dict(zip(files, pool.map(whole, files)))
            each = [hunk for hunk in hunks if wholes[hunk[0]] == "needed" and sum(other[0] == hunk[0] for other in hunks) > 1
                    and LINK not in (form(base, hunk[0]), form(head, hunk[0]))]  # a link is one line, taken back whole
            kept.plan(f"{file} line {line}" for file, line, _ in each)
            heads = {file: subprocess.run(["git", "show", f"{head}:{file}"], cwd=root, capture_output=True).stdout.decode("latin-1") for file in {hunk[0] for hunk in each}}
            results = dict(zip(each, pool.map(lambda hunk: revert(f"{hunk[0]} line {hunk[1]}", hunk[0], take_back(heads[hunk[0]], hunk[2]).encode("latin-1")), each)))
        for hunk in hunks:
            result = results.get(hunk) or wholes[hunk[0]]
            if result not in ("needed", "unneeded"):
                found.append(f"{hunk[0]}:{hunk[1]}: {result}")
            elif result == "unneeded":
                found.append(f"{hunk[0]}:{hunk[1]}: unneeded hunk")
    since = f" changed since {options.since[:12]}" if options.since else ""
    print(f"sweep of {len(hunks)} hunks{since} at {head[:12]} against {ref}: {sum(line.endswith('unneeded hunk') for line in found)} unneeded")
    print("\n".join(found) + live.report())
    kept.end()
    return 1 if any(line.endswith("unneeded hunk") for line in found) else 0


def show_progress(_options):
    now, found = time.time(), progress.runs()
    print("\n".join(line for one in found for line in progress.lines(one, now)) or "no run under way, and none stopped within the last day")
    return 0


def section_span(text, section):
    """(first, last) line of the Markdown section whose heading's anchor is SECTION, up to the next heading as high; None when absent."""
    lines, fenced, headings = text.splitlines(), False, []
    for line in lines:
        fenced ^= line.lstrip().startswith(("```", "~~~"))
        headings.append(None if fenced else HEADING.match(line))
    for number, match in enumerate(headings, 1):
        if match and re.sub(r" ", "-", re.sub(r"[^\w\- ]", "", match[2].lower())) == section:
            return number, next((before for before, other in enumerate(headings[number:], number) if other and len(other[1]) <= len(match[1])), len(lines))
    return None


def since(options):
    root, sha = root_of(), options.sha
    changed, found = changed_lines(root, sha), criteria(options.task)
    wholes, spans, touched = set(), {}, {}
    print(f"since {sha[:12]}: {len(changed)} files changed")
    for label, _, name, detail in found:
        parts = rules.covered_parts(detail)
        for part in parts:
            path, _, section = part.partition("#")
            path = path.rstrip("/")
            if not section:
                wholes.add(path)
                touched.setdefault(label, []).extend(part for file in changed if file == path or file.startswith(path + "/"))
                continue
            span = section_span(git("show", f"HEAD:{path}", cwd=root), section)
            if span is None:
                print(f"{label}: covers `{part}`, which the head lacks: name a section by its Markdown heading's anchor")
                touched.setdefault(label, []).append(part)
                continue
            spans.setdefault(path, set()).update(range(span[0], span[1] + 1))
            if path in changed and (not changed[path] or any(span[0] <= line <= span[1] for line in changed[path])):
                touched.setdefault(label, []).append(part)
        print(f"{label}: judge again: it names no `covers:`, so it covers every part" if not parts else
              f"{label}: judge again: {', '.join(f'`{part}`' for part in dict.fromkeys(touched[label]))} changed" if touched.get(label) else
              f"{label}: unchanged since {sha[:12]}: keep its verdict")
    if all(rules.covered_parts(detail) for *_, detail in found):
        for file, lines in changed.items():
            outside = set() if any(file == path or file.startswith(path + "/") for path in wholes) else lines - spans.get(file, set()) if lines else set() if file in spans else {1}
            if outside:
                print(f"{file}:{min(outside)}: covered by no criterion: judge this change, and name its part in a `covers:`")
    return 0


def sample(options):
    root, given = root_of(), dict(options.pair)
    found = criteria(options.body_file)
    if set(given) - set(range(1, len(found) + 1)):
        shell.refuse(__doc__, f"run-criteria.py: sample: names a criterion the task lacks; it has {len(found)}")
    rows = []
    for label, kind, name, detail in found:
        command = rules.command_of(detail) if kind == "check" else None
        rest, why = rules.after_first_pipe(command) if command else (None, NO_FORM)
        if rest is None or int(label) not in given:
            rows.append((label, name, "unclear", cell(f"not run: {why if int(label) in given else 'no sample given'}")))
            continue
        status, out = run(f"cat {shlex.quote(given[int(label)])} |{rest}", root)
        verdict = rules.check_verdict(status, out)
        rows.append((label, name, {"pass": "pass ok", "unclear": "unclear"}.get(verdict, "wrong pass"), cell(out)))
    table(f"{model.INFORM}: pass outputs at {git('rev-parse', 'HEAD', cwd=root)}", ("#", "criterion", "result", "output on sample"), rows)
    return 1 if any(cells[2] == "wrong pass" for cells in rows) else 0


if __name__ == "__main__":
    remove_dead()
    for number in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(number) != signal.SIG_IGN:  # a run under `nohup` keeps ignoring the hangup
            signal.signal(number, end)
    shell.command(__doc__, {"lint": (lint, "--title= --reason= <task>?"), "run": (run_at_head, "<task>"),
                            "base": (run_on_base, "--ref= <task>"), "sweep": (sweep, "--ref= --since= <task>"),
                            "progress": (show_progress, ""), "since": (since, "<sha> <task>"), "sample": (sample, "<pair>+ <body-file>")},
                  types={"task": task_of, "body_file": task_of, "pair": sample_of, "sha": commit, "since": commit, "ref": commit})
