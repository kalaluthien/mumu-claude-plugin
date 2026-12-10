#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run each `[check]` of a task's Definition of done at the head, in the worktree's root, and print a table to comment on the task, which the
judge reads instead of running each check again.

usage: run-criteria.py [--timeout <s>] [--run-timeout <s>] [[--fresh] [--base [--ref <ref>] | --hunks [--each] [--jobs <n>] [--ref <ref>] [--since <sha>]] | --since <sha> | --pass <n>=<sample-file>...] [--repository <folder>] <task | body-file | ->

An option the chosen mode never reads, such as `--each` without `--hunks` or `--ref` at the head, is refused, exit 2, since the run would be another mode than the one typed.
`--repository` names the checkout, main or worktree, whose root the checks run in and whose board the task is read from, with no `cd`; a body-file path is read from that folder. A task is its number, `#n` or url; `-` reads the task as JSON, its `body` and `comments`, each comment
as the board reads it, `kind`, `line` and `text`. A word that names no file and no task on the board prints one line saying which, exit 1.
Each check, at the head, on the base or in a sweep, runs once it holds one of the machine's job slots, which every run on the machine shares: half the
CPU count of them, or the number in `check-job-slots/count` under `CLAUDE_CONFIG_DIR`, else under `~/.claude`.
`--timeout` is each check's limit, 900 s unless given; a check past it is killed with every process it started. It bounds each git, tar
or ps call too: one past it is killed the same way, and the run exits 1 naming it. `--run-timeout` is the whole run's limit, 7200 s unless
given, not counting the time the run waits for a slot while none of its jobs holds one: the check or call running at it is killed the same way, and the run exits 1 naming that limit.
A run ended by SIGTERM or SIGHUP kills what it started, removes its `run-criteria-*` files in the temporary folder and exits 128 plus the signal's number. Each run
first removes those whose owning process is gone, and any named with no pid that is older than a day.

A row is `pass` or `fail` by the output the criterion says it `prints`: a scenario, which prints `PASS`, passes when it exits 0,
its last line is `PASS` and no line is `FAIL` or opens `fail `, any other text when it is the whole output; `unclear` when the
script cannot decide it, such as a `<placeholder>` or two commands, which the judge runs; `judged` for a `[score]`. An output cell over 160 characters is cut and ends with `…` and a hash of the whole output. A timeout is a `fail`. Exit 1 on any `fail`. Each row's `sha-256` is the
first 16 hex digits of the hash of the criterion's kind, name and details, so a judge sees a criterion reworded after
its first judged table. A `[check]` that passed on the same files, not counting ignored ones, and the same commit, branch and index (or with `--base` the base's files), and on the same files outside the repository that it names by an absolute or `~/` path (it always runs when it names such a folder), is not run again by any session of the
repository: its row is its earlier output, and `cached: <n> checks replayed` follows the table. `--fresh` runs every check again; a failed check always runs. An `added or reworded since the first table: <n>` line follows for each criterion whose `sha-256` no row of the task's first table holds, and a
`dropped since the first table: <n>` line for each row of that table whose `sha-256` no criterion holds now, `<n>` its number there; the judge holds those criteria frozen unless a manager's or owner's `DECIDED:` changed it. A `BLOCKED due: <name>` line follows
when a criterion, known by its `sha-256`, fails with the output it had in an earlier table on the task, unless a table since that one passed it: ask your manager by `BLOCKED:`, since
it has failed twice the same way.

`--base` runs each `[check]` in an export of the base instead, `--ref` or else the first of `origin/HEAD`, `origin/main` and `main` that exists, and prints `base ok` when
its output equals the text quoted after `on base`, `wrong base` when it differs,
`text scan` when the quote matches only because a grep, `awk`, `sed` or another file read alone fails it, the rest of the command printing the passing output on base (a scan that reads a pipe, even one a scan feeds, or a file the check wrote is kept, so it is not named), `unclear` when the quote is not one value; a check whose every output line says a file is missing that the export lacks, such as a fixture the change adds, reads as `FAIL` when `FAIL` is quoted; exit 1 on any `wrong base` or `text scan`; a git check (the
export has no `.git`) and a check with a placeholder are `unclear`. The output is compared whole. It never fetches: run `git fetch` first. A body file reads criteria before the task exists, so run it before the first judge.
A body file alone runs its criteria at the head.

A `[check]` whose first pipe stage runs `claude -p` and which says `watches: <path>...` is a live check: its first stage's
output is saved as a transcript, when the session exits 0, under the git common dir's `teamwork-live/`, keyed by that stage and the content of the
watched paths, and the stages after it run on the transcript. A run whose key has a saved transcript starts no session,
so a fix to the later stages, or to a file outside the watched paths, replays; each new session counts toward the cap, the
task's latest `decide --live-runs <n>` or else `LIVE_RUNS` (4), kept in the worktree's git dir, so a worktree's tasks share one count; a watched path
missing at the head fails the check. At the cap the live check fails
without running and a `BLOCKED due: live runs` line follows.

A check run in an export of `--base` or a clone of `--hunks` has every process still running a file of that copy killed when it ends, since a monitor it starts in a session of its own would poll for ever.
`--hunks` holds beside the `[check]`s each fixture runner the change adds or edits, a `replay-*.py` or `replay-*.ts` directly in a `fixtures/` folder, run to exit 0,
so a task of `[score]`s alone is swept too; a runner that fails at the head is not held.
`--hunks` first runs the `[check]`s at the head and, when one fails there and in the checkout, prints `<n>: fails at the head` for it and judges no hunk, exit 1; it then reverts each hunk of the change from the base (`--ref`, else as `--base`) to the head alone in a clone of the head, which holds the checkout's history and refs,
runs the `[check]`s there, prints to stderr one progress line per reverted group and per mutant below, its count and the seconds since the run began, each also appended to `.teamwork/criteria-progress/<checkout folder name>.log` in the main checkout, which the sweep empties as it starts, so `tail -1` of that file reads how far a sweep whose output is piped is, and prints `<file>:<line>: unneeded hunk` for each hunk whose revert turns no row that passes at the
head into another result: a hunk whose revert fails no criterion is unneeded, or its criterion is vacuous. Exit 1 on any such
hunk; a check that fails in the clone but passes in the checkout, such as one that reads a file git does not track, never counts:
`<n>: not swept` is printed for it. A live check the live-run cap stops cannot judge a revert, so the revert counts as needed when every other check passes, and
`<file>: not swept by <n>` is printed for each such file; so too for a check that says `paid: <n>`, which spends money per run, once it ran `<n>` times
in the sweep, its run at the head the first, it being tried after every other check and never traced. A file of more than 4 hunks is reverted whole, then by
halves, and a half whose revert fails a criterion is not judged hunk by hunk: `<file>: <n> hunks not judged one by one` is
printed, and `--each` reverts each hunk alone as every file of 4 hunks or fewer is. A hunk of a Markdown
document, or of a JSON file that changes only a `version` line, whose revert fails no criterion prints `<file>:<line>: unseen hunk` instead, which
exits 0, since no check reads such a line and the judge reads it; a usage line or a docstring no check sees is still named unneeded. In a hunk
that is needed, the test of each `if`, `elif` or `while` statement it adds to a Python file is then made `False` alone, and `<file>:<line>: unneeded condition` is printed
for each whose branch no criterion reaches; each other comparison it adds is then negated alone, each number made 0, or 1 when it is 0, each codec
name given to `decode`, `encode` or `encoding=` made `latin-1`, or `utf-8` when it is that, each error handler given to `decode`, `encode`, `str` or `errors=` made `ignore`, or `replace` when it is `ignore`, and each element of a list or tuple and each operand of `and` or `or` dropped, each path call swapped for its sibling (`resolve` and `absolute` for each other, `realpath` for `abspath`,
`abspath` and `normpath` for each other, `is_dir` or `is_file` for `exists`, `exists` for `is_dir`) each `<side> == <text>` widened to `<text> in <side>` and each `sorted(<items>, ...)` made `list(<items>)`, and of the mutants of one line, the line removal below among them, only the first by `YIELD_ORDER` is made, every one with `--each`, the order that keeps the most lines a recorded survivor led to a code fix on, since over the 100 changes landed up to 133e3c5a5 one per line makes 1475 of 3247 mutants and still makes a kind that survived on 511 of the 584 such lines, 501 when the order is chosen on half of them and tried on the other; once per Python file it sweeps, the file is
made to raise at its first line, which a criterion that only finds two runs equal lets survive, so make a criterion read what a run prints; and
`<file>:<line>: surviving mutant` is printed for each that fails no criterion; in a needed hunk that adds two or more lines to a code file (`.py`, `.sh`, `.ts`, `.tsx`, `.js`, `.cjs` or `.mjs`) outside `fixtures/`, each added line that is not blank, a comment alone, a Python text standing alone, such as a docstring, or a later line of a Python text is then removed alone, a Python removal that is no Python left out, and `<file>:<line>: unneeded line` is printed for each whose removal fails no criterion; a hunk of more than 20 such lines prints `<file>:<line>: <n> lines not judged one by one` instead, and `--each` removes each; exit 1 on any of these, since a refusal, a bound, a weight, an argument or a codec no check
reaches hides inside a hunk a check needs, and a judge would find each in a round of its own; a file under a `fixtures/` folder
gets no mutant, since it is the check, not the change. It runs
the checks once per reverted group and per such mutant; a group that rewrites in place a Python or data file of the change runs only the checks, and of a held runner only the cases, that run or read it at the head, as the trace below shows, with every check that starts a text reader such as grep or cat, which no trace sees into; a Python mutant only the checks, and of a held runner that runs its cases by `run_every` only the cases,
picked by `TEAMWORK_CASES` and run all at once, that run its statement at the head, as a `sitecustomize` traces with one more run of each, so a mutant none runs
survives with no run; a mutant that drops line ends gets blank lines in their place where the file still compiles, so no later line moves; every check that
runs or reads the file runs for a mutant that may act outside its statement, one that no longer compiles, still moves later lines or changes a `yield`, `await` or `:=`,
the whole runner runs for one its own process runs, and every check runs where the trace cannot tell, as with a Python child started untraced, or after the
check changed its own `PYTHONPATH`, or a command that reads the file as text. Trusted unseen are a child that is no Python and no text reader,
such as git, sort, perl or a shell script, with whatever it starts, so a revert of a file only such a child reads is wrongly named unneeded, a Python child whose command line does not show it isolated, as by its shebang or `executable=`,
a Python check that only stats the file or opens it relative to a folder's descriptor, and a line a check runs only under a load or at a time unlike the
trace's, so a mutant only one of these would fail is wrongly named surviving. Each mutant's run stops at the first that fails, the checks that failed most so far first,
in parallel, each job in its own clone of the head, as many as `--jobs`, a count of 1 or more, or else the CPU count, a job starting while the machine's 1-minute load is below its CPU count or none of the sweep's jobs runs, and a waiting start waking when any check job on the machine ends, as LoadGate says, and a live check starts one session at a time; give a long check time with `--timeout`; it never fetches.
Each run removes a kept pass, transcript or sweep result written more than 14 days ago.
A revert's or mutant's result is kept in the git common dir's `teamwork-clone-sweeps/` and replayed, by any session, while the head's files, that file's text, the
passing criteria, the timeout and the files outside the repository they name are the same, unless the check that killed it timed out, met the live-run cap or a missing watched path, or was a live check: `cached: <n> reverts and
mutants replayed` follows, and `--fresh` sweeps them again. When the change touches a Python file it sweeps, a revert's or Python mutant's result is kept too under the files of the merge base
and the files the change touches but those, Python or data, that none of its checks or cases, traced at the head, runs or reads, so a later head that changed only such files replays it; a file of another code
or one with its executable bit counts as read, as does every file when a check's own command reads a data file the change touches as text, while a read the trace
trusts unseen, as above, is no read here either.
The head's checks, and their trace, run a fixture runner's rows all at once, each in a clone of its own, and the rest one at a time.
The checks at the head replay a pass of `run-criteria.py <task>` in the checkout when it has no uncommitted change, since the clone holds the same files.
When every `[check]` names its parts by `covers:` (below), a file only a `[score]` covers is neither reverted nor mutated, since the score judges it, and
`left to the judge's [score]: <file>, ...` names those files.
With `--since <sha>`, the head of the last sweep, it reverts and mutates only the hunks a line of which changed between that sha and the head,
and counts the rest as `unchanged since <sha>, not swept`, since the last sweep already judged them; the checks at the head still run first.

`--since <sha>` runs nothing: it reads the hunks between the sha, the head a judge last judged, and the head, and prints for each criterion
`<n>: judge again` with the parts that changed, or `<n>: unchanged since <sha>: keep its verdict`. A criterion names its parts by a
`covers:` clause of backticked parts, each a path, a folder or `<path>#<section>`, a section being a Markdown heading's anchor (the part up to the next
heading as high) or an HTML element's `id` (the element's lines), so one middle section of a document is a part; a criterion with no
`covers:` covers every part and is always judged again. When every criterion names its parts, each changed line no part holds prints
`<file>:<line>: covered by no criterion`, and a section the head lacks prints a line saying so and counts as changed.
A changed file whose name holds a `"`, a tab or a backslash counts as changed whole, each of its sections with it.

`--pass <n>=<sample-file>` (once per criterion, with a body file) runs criterion `n` at the head with its first pipe stage
replaced by `cat <sample-file>`, so the stages after it meet the input the pass would give. It prints `pass ok` when the
output meets the text after `prints` as a row at the head does, `wrong pass` when it does not, `unclear` for a criterion with no sample or whose first
stage it cannot split surely: before its first pipe, outside quotes, only words, blanks and `. / = : , + @ % ~ < -`
may stand, and the first word is no `if`, `while`, `for` or other compound keyword; inside double quotes no `$(`, `${`, backtick
or backslash; exit 1 on any
`wrong pass`. It finds a check that can never pass, such as `check-schema.py check /dev/stdin`, which reads its input twice."""
import ast
import codecs
import collections
import concurrent.futures
import contextlib
import fcntl
import functools
import hashlib
import html.parser
import json
import os
import pathlib
import pwd
import queue
import re
import select
import shlex
import signal
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import board  # noqa: E402
import board_refs  # noqa: E402
import criteria_check  # noqa: E402
import data_folder  # noqa: E402
import task_state  # noqa: E402
import usage_parser  # noqa: E402

REPORT = task_state.CRITERIA_REPORT
HEADER = f"{task_state.INFORM}: {REPORT}"
CELL = 160
LIVE_RUNS = 4
CAPPED = "live-run cap of {} reached"
FEW_HUNKS = 4  # a file with more hunks is reverted whole, then by halves
FEW_LINES = 20  # a needed hunk adding more judged lines gets a removal of each only under --each, since each costs a run of the checks
# a code file's suffix and how a line holding only a comment starts in it
COMMENTS = {".py": ("#",), ".sh": ("#",), **{suffix: ("//", "/*", "*") for suffix in (".ts", ".tsx", ".js", ".cjs", ".mjs")}}
# a path call and the sibling a mutant swaps it for, each pair differing on a link, a relative path or a file that is no folder
SIBLINGS = {"resolve": "absolute", "absolute": "resolve", "realpath": "abspath", "abspath": "normpath", "normpath": "abspath", "is_dir": "exists", "is_file": "exists",
            "exists": "is_dir"}
RUNNER = re.compile(r"(?:^|/)fixtures/replay-[^/]+\.(?:py|ts)$")
UNWATCHED = {".git", "__pycache__", ".DS_Store"}
TEXT_SCAN_FIX = """
To fix a `text scan` row, make a stage that runs the system fail on base: put the grep after a fixture run's pipe, or
drop it, since a rewrite that keeps its words would pass it."""
WRONG_BASE_FIX = """
To fix a `wrong base` row, quote after `on base` the output of running that exact line on the base, never a guess.
Pin what varies or matches too much: `LC_ALL=C` before a sorted list, a stub for a GitHub read the check does not
test, an anchored name that prefixes a sibling's. Read an exit status without a pipe, and put `2>&1` before a pipe
into `grep -c`, since this script merges stderr only after it."""
WRONG_PASS_FIX = """
To fix a `wrong pass` row, run the criterion's command on the sample by hand and make its output meet `prints`,
`exits` or `more`; a check that reads its input twice can never pass on a pipe."""


call_limit = None  # `--timeout`, which main sets before any call
run_limit, started = None, time.monotonic()  # `--run-timeout`, which main sets, and when the run began
# seconds the run spent with a job waiting for a slot and none holding one, which its limit does not count, since other runs' checks took that time
queued, holders, holders_lock = 0.0, 0, threading.Lock()


def within(limit):
    """LIMIT cut to what is left of the whole run's limit; past that the run exits 1 naming it, since a limit per check never bounds a run of many checks."""
    left = run_limit - (time.monotonic() - started - queued)
    if left <= 0:
        sys.exit(f"run-criteria: the run passed its whole limit of {run_limit} s; give a longer one with --run-timeout <s>, or run fewer checks, such as by --since <sha>")
    return min(limit, left)


def progress(text):
    """A line to stderr and to `progress_log`, which a sweep sets, saying how far the run is, so a run that still moves reads apart from one that hangs."""
    line = f"run-criteria: {text}, {time.monotonic() - started:.0f} s"
    print(line, file=sys.stderr, flush=True)
    if progress_log:
        try:
            with open(progress_log, "a") as log:
                log.write(line + "\n")
        except OSError:
            pass  # a data folder the run cannot write leaves stderr alone to show progress


def temporary_prefix(kind):
    """The name a temporary file or folder of this run opens with, its pid in it, so a later run tells whether its owner still lives."""
    return f"run-criteria-{kind}-{os.getpid()}-"


def remove_temporary(path):
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        with contextlib.suppress(OSError):
            path.unlink()


def sweep_stale():
    """Remove each temporary file or folder a run left whose owner is gone, as one ended by SIGKILL leaves gigabytes of clones; one named with no pid,
    as an earlier version named them, goes once it is older than a day, which is longer than any run lasts."""
    for path in pathlib.Path(tempfile.gettempdir()).glob("run-criteria-*"):
        owner = re.match(r"run-criteria-[a-z]+-([0-9]+)-", path.name)
        try:
            if owner:
                os.kill(int(owner[1]), 0)  # signal 0 only asks whether the process lives
            elif time.time() - path.lstat().st_mtime > 86400:
                remove_temporary(path)
        except ProcessLookupError:
            remove_temporary(path)
        except OSError:  # another user's process, or a path another run removed first
            pass


def end_on_signal(number, _frame):
    """Kill what the run started, remove its temporary files and exit. It never unwinds, since leaving a thread pool waits for every queued job; it
    repeats while a job thread still starts a process or writes into a clone."""
    signal.signal(number, signal.SIG_IGN)
    try:
        for _ in range(5):
            # `descendants` runs `ps` under the run's limits, which exit past them; the exit is caught so the kill and the sweep still end here
            with contextlib.suppress(SystemExit):
                for pid in descendants(os.getpid()):
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(pid, signal.SIGKILL)
            for folder in list(made_copies):
                end_strays(folder)
            left = list(pathlib.Path(tempfile.gettempdir()).glob(f"run-criteria-*-{os.getpid()}-*"))
            if not left:
                break
            for path in left:
                remove_temporary(path)
    finally:
        os._exit(128 + number)


def call(argv, cwd=None, env=None, text=False):
    """ARGV's finished process, its stdout and stderr read; past `call_limit` it is killed with every process it started and the run exits 1 naming it,
    since a git, tar or ps call that never answers would hang the run."""
    limit = within(call_limit)
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=text, start_new_session=True)
    try:
        out, err = process.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()  # never the output, which a process that left the group may hold open
        within(call_limit)
        sys.exit(f"run-criteria: `{' '.join(argv[:2])}` gave no answer in {call_limit} s; give a longer limit with --timeout <s>")
    return subprocess.CompletedProcess(argv, process.returncode, out, err)


# a job's end on any check of the machine touches this file, so a pool waiting on the load wakes at once to measure it again
# the account's home, not HOME, since a fixture that points HOME into the root it checks would find the file there as a change
JOB_ENDS = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".claude"), "check-job-ends")
JOB_WAKE_SECONDS = 30  # the longest a waiting pool sleeps without a job end, as where kqueue is missing
JOB_SPACING = 1  # seconds between one pool's starts once the load reaches half the CPU count, since the 1-minute load lags the jobs just started
# a heavy job holds one of the machine's slots while it runs: a lock on one numbered file there, which the kernel frees when its holder dies
JOB_SLOTS = os.path.join(os.path.dirname(JOB_ENDS), "check-job-slots")
SLOT_SECONDS = 1  # how long a job waiting for a slot sleeps before it tries each again
holding = threading.local()  # whether this thread holds a slot


class LoadGate:
    """Paces a pool's jobs by the machine's load, as `make -l` does: a job starts while the 1-minute load average is below the CPU
    count, or when none of the pool's jobs runs, so every run yields to the others and none waits forever; a job already running
    is never stopped. A waiting start blocks on JOB_ENDS, which every job's end touches."""

    def __init__(self):
        self.lock, self.running, self.started = threading.Lock(), 0, 0.0

    def run(self, job, *args):
        """JOB(*ARGS)'s result, started once the load lets it, touching JOB_ENDS when it ends."""
        while True:
            seen = job_end_stamp()
            with self.lock:
                load, cpus = os.getloadavg()[0], os.cpu_count() or 1
                spaced = load < cpus / 2 or time.monotonic() - self.started >= JOB_SPACING
                if not self.running or spaced and load < cpus:
                    self.running += 1
                    self.started = time.monotonic()
                    break
            wait_for_job_end(JOB_SPACING if not spaced else JOB_WAKE_SECONDS, seen)
        try:
            return job(*args)
        finally:
            with self.lock:
                self.running -= 1
            try:
                os.makedirs(os.path.dirname(JOB_ENDS), exist_ok=True)
                pathlib.Path(JOB_ENDS).touch()
            except OSError:
                pass  # a folder the run cannot write leaves the waiting pools to their timer


def slot_count():
    """How many heavy jobs may run on the machine at once: the number in JOB_SLOTS/count, else half the CPU count, since a job runs more than one process; at least 1."""
    try:
        return max(1, int(pathlib.Path(JOB_SLOTS, "count").read_text()))
    except (OSError, ValueError):
        return max(1, os.cpu_count() // 2)


@functools.cache
def ancestors():
    """The pid of every process above this one."""
    listed = call(["ps", "-A", "-o", "pid=,ppid="], text=True).stdout
    parents = dict(tuple(map(int, line.split())) for line in listed.splitlines())
    found, process = set(), os.getpid()
    while process in parents:
        process = parents[process]
        found.add(str(process).encode())
    return found


def lock_slot(name):
    """(the descriptor that locks the slot file NAME, None), or (None, the pid its holder wrote) while another holds it."""
    handle = os.open(os.path.join(JOB_SLOTS, name), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        holder = os.pread(handle, 20, 0).partition(b"\n")[0]
        os.close(handle)
        return None, holder
    return handle, None


def keep_slot(handle):
    """What frees the slot HANDLE locks, once this process's pid is written in it."""
    os.pwrite(handle, f"{os.getpid()}\n".encode(), 0)  # the line end cuts off what a longer pid left
    return functools.partial(os.close, handle)


def claim_slot(turn):
    """What frees the slot just claimed for a job, or None. A numbered slot goes only to a job whose TURN it is. A job below a process that
    holds a slot may instead claim that slot's `+` file, which one job on the machine holds at a time, and one below that file's holder the next `+`,
    since each holder waits for the job below it and every numbered slot may be held by such a holder."""
    held = {}
    for number in range(slot_count()):
        handle, holder = lock_slot(str(number))
        if handle is None:
            held[str(number)] = holder
        elif turn:
            return keep_slot(handle)
        else:
            os.close(handle)
    for name, holder in held.items():
        while holder in ancestors():
            name += "+"
            handle, holder = lock_slot(name)
            if handle is not None:
                return keep_slot(handle)
    return None


def take_place():
    """(the descriptor that locks this job's ticket in JOB_SLOTS/queue, its name), the name ordering it after every ticket taken before it.
    The ticket is locked before it gets its name, so no job finds it unlocked and removes it as a dead holder's."""
    queue = os.path.join(JOB_SLOTS, "queue")
    os.makedirs(queue, exist_ok=True)
    name = f"{time.time_ns():020d}-{os.getpid()}-{threading.get_ident()}"
    handle = os.open(os.path.join(queue, "." + name), os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(handle, fcntl.LOCK_EX)
    os.rename(os.path.join(queue, "." + name), os.path.join(queue, name))
    return handle, name


def first_in_queue(name):
    """Whether no live ticket in JOB_SLOTS/queue was taken before the ticket NAME; one no process locks is a dead holder's, and goes."""
    queue = os.path.join(JOB_SLOTS, "queue")
    for other in sorted(os.listdir(queue)):
        if other.startswith("."):
            continue  # a ticket still being made, not yet locked, so no sign of a dead holder
        if other >= name:
            return True
        try:
            handle = os.open(os.path.join(queue, other), os.O_RDONLY)
        except FileNotFoundError:
            continue  # its holder took a slot since the listing
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        else:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(os.path.join(queue, other))
        finally:
            os.close(handle)
    return True


# one job of a check stands in the machine's queue at a time, so a check of many jobs takes one turn in it, not one per job
QUEUE_PLACE = threading.Lock()


@contextlib.contextmanager
def job_slot(waiting):
    """Hold a slot for the block, once one is free, calling WAITING before each wait; a block inside another
    of its thread shares that one's slot, and a run that cannot write JOB_SLOTS holds none. A waiting job keeps a ticket in the
    queue until it has a slot, and a numbered slot goes to the job of the oldest ticket, so each waiting run gets a slot in the order it asked."""
    global queued, holders
    if getattr(holding, "slot", False):
        yield
        return
    with QUEUE_PLACE:
        place = None
        try:
            while True:
                try:
                    if place is None:
                        place = take_place()
                    free = claim_slot(first_in_queue(place[1]))
                except OSError:
                    free = lambda: None
                if free:
                    break
                waiting()
                before = time.monotonic()
                time.sleep(SLOT_SECONDS)
                with holders_lock:
                    if not holders:
                        queued += time.monotonic() - before
        finally:
            if place is not None:
                with contextlib.suppress(OSError):
                    os.unlink(os.path.join(JOB_SLOTS, "queue", place[1]))
                os.close(place[0])
    holding.slot = True
    with holders_lock:
        holders += 1
    try:
        yield
    finally:
        holding.slot = False
        with holders_lock:
            holders -= 1
        free()


def job_end_stamp():
    """When JOB_ENDS last changed, in nanoseconds; 0 when it is missing."""
    try:
        return os.stat(JOB_ENDS).st_mtime_ns
    except OSError:
        return 0


def wait_for_job_end(seconds, seen):
    """Return once JOB_ENDS changes from its stamp SEEN or SECONDS pass."""
    if not hasattr(select, "kqueue"):
        time.sleep(seconds)
        return
    try:
        os.makedirs(os.path.dirname(JOB_ENDS), exist_ok=True)
        handle = os.open(JOB_ENDS, os.O_RDONLY | os.O_CREAT, 0o600)  # opened, not touched, so no other pool wakes
    except OSError:
        time.sleep(seconds)
        return
    queue = select.kqueue()
    try:
        events = select.KQ_NOTE_WRITE | select.KQ_NOTE_ATTRIB | select.KQ_NOTE_DELETE | select.KQ_NOTE_RENAME
        queue.control([select.kevent(handle, select.KQ_FILTER_VNODE, select.KQ_EV_ADD | select.KQ_EV_CLEAR, events)], 0)
        # a job that ended after SEEN was measured and before the watch began left only its stamp
        if job_end_stamp() == seen:
            queue.control(None, 1, seconds)
    finally:
        queue.close()
        os.close(handle)


def git_output(*argv, cwd=None):
    return call(["git", *argv], cwd=cwd, text=True).stdout.strip()


def export(root, ref, folder):
    """FOLDER/tree holding REF's files, or None when git or tar fails; the archive goes through a file, since a pipe between them is a read no limit bounds."""
    archive, copy = os.path.join(folder, "tree.tar"), os.path.join(folder, "tree")
    os.mkdir(copy)
    if call(["git", "archive", "--output", archive, ref], cwd=root).returncode or call(["tar", "-x", "-f", archive, "-C", copy]).returncode:
        return None
    return copy


def clone(root, folder):
    """FOLDER/tree, a repository holding ROOT's history and every ref, checked out at its head, or None when git fails; a check that reads git, such as
    a fixture that skips its cases outside a checkout, runs there as in the checkout, and the copy's own objects and refs take what a check writes."""
    copy = os.path.join(folder, "tree")
    if call(["git", "init", copy]).returncode:
        return None
    # the checkout's objects are read in place, so neither the fetch nor each job's copy duplicates them, while a check's writes land in the copy's own
    objects = os.path.join(git_output("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root), "objects")
    pathlib.Path(copy, ".git", "objects", "info", "alternates").write_text(objects + "\n")
    steps = [["git", "-C", copy, "fetch", "--update-head-ok", root, "+refs/*:refs/*"], ["git", "-C", copy, "checkout", git_output("rev-parse", "HEAD", cwd=root)]]
    return copy if not any(call(argv).returncode for argv in steps) else None


def read_file(file):
    try:
        return file.read_text()
    except (OSError, UnicodeDecodeError) as e:
        sys.exit(f"run-criteria: could not read {file}: {e}")


def read_task(source):
    if source == "-":
        return json.load(sys.stdin)
    try:
        number = board_refs.TaskRef.parse(source).number
    except board_refs.Refused as e:
        sys.exit(f"run-criteria: {source} is no file here, and {e}")
    try:
        found = board.fresh(number)
    except LookupError as e:
        sys.exit(f"run-criteria: {e}")
    return found or sys.exit(f"run-criteria: the board holds no task #{number}")


PATH_WORD = r"""(~?/[^\s'"`;|&<>()$]+)"""
OUTSIDE_PATH = re.compile(r"(?<![\w.~/-])" + PATH_WORD)
WRITTEN_PATH = re.compile(r">>?\s*" + PATH_WORD)


def outside_files(command, root):
    """A sha-256 of every file outside ROOT that COMMAND names by an absolute or `~/` path, so a remembered pass holds only while they did not change;
    None when it names a folder outside ROOT, whose files are not read."""
    digest = hashlib.sha256()
    written = set(WRITTEN_PATH.findall(command))  # a file the check writes is its output, not its input
    for word in sorted(set(OUTSIDE_PATH.findall(command)) - written):
        path = pathlib.Path(os.path.expanduser(word))
        try:
            if path.resolve().is_relative_to(pathlib.Path(root).resolve()) or not path.exists():
                continue
            if not path.is_file():  # a folder's files are not read, and a pipe, a FIFO or a device would be read until its writer ends
                return None
            digest.update(str(path).encode() + b"\0" + path.read_bytes())
        except OSError:
            return None
    return digest.hexdigest()[:16]


def content_key(first, paths, cwd):
    """A sha-256 of the first stage and every file under PATHS in CWD, so a saved transcript holds only while neither changed."""
    digest = hashlib.sha256(first.encode())
    for path in paths:
        top = pathlib.Path(cwd, path)
        files = [top] if top.is_file() else sorted(file for file in top.rglob("*") if file.is_file() and not UNWATCHED & set(file.parts))
        for file in files:
            digest.update(str(file.relative_to(cwd)).encode() + b"\0" + file.read_bytes())
    return digest.hexdigest()[:16]


class Live:
    """The saved transcripts and the count of live sessions this worktree started, against the task's cap."""

    def __init__(self, root, task):
        cap = task_state.live_runs(task)
        self.cap = LIVE_RUNS if cap is None else cap
        self.saved = pathlib.Path(git_output("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root) or tempfile.gettempdir(), "teamwork-live")
        self.counted = pathlib.Path(git_output("rev-parse", "--absolute-git-dir", cwd=root) or tempfile.gettempdir(), "teamwork-live-runs")
        self.replayed = 0
        self.capped = False
        self.strict = True  # a watched path missing at the head is a typo that would pin the key; on the base it may not exist yet
        self.lock = threading.Lock()  # parallel sweep jobs start one session at a time, so the cap and a saved transcript hold

    def used(self):
        return len(self.counted.read_text().split()) if self.counted.exists() else 0

    def run(self, first, rest, paths, cwd, timeout):
        """(status, output) of the stages after FIRST on its transcript, which FIRST makes only when none is saved for its key and the cap allows."""
        with self.lock:
            return self.locked_run(first, rest, paths, cwd, timeout)

    def locked_run(self, first, rest, paths, cwd, timeout):
        missing = [path for path in paths if self.strict and not pathlib.Path(cwd, path).exists()]
        if missing:
            return None, f"watched path not found: {' '.join(missing)}"
        self.saved.mkdir(parents=True, exist_ok=True)
        transcript = self.saved / content_key(first, paths, cwd)
        status = 0
        if transcript.exists():
            self.replayed += 1
        elif self.used() >= self.cap:
            self.capped = True
            return None, CAPPED.format(self.cap)
        else:
            status, out = run(first, cwd, timeout)
            with self.counted.open("a") as counted:
                counted.write(transcript.name + "\n")
            if status is None:
                return status, out
            transcript.write_text(out)
        result = run(f"cat {shlex.quote(str(transcript))} |{rest}", cwd, timeout)
        if status:  # a failed session (a rate limit, a login) is judged once and never replayed
            transcript.unlink()
        return result

    def report(self):
        """The lines that follow a table, empty when no live check ran."""
        if not (self.replayed or self.used() or self.capped):
            return ""
        line = f"\nlive runs: {self.used()} of {self.cap} started, {self.replayed} replayed from a saved transcript"
        due = f"\nBLOCKED due: live runs reached the cap of {self.cap}; ask your manager by `BLOCKED:` to raise it." if self.capped else ""
        return line + due


class Memory:
    """The `pass` of each check on one tree of files, kept in the git common dir's `teamwork-passes/`, so a check whose files did not change runs once for every session of the repository."""

    def __init__(self, root, tree, scope, fresh, also=()):
        self.root = root
        self.folder = pathlib.Path(git_output("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root), "teamwork-passes")
        self.prefix = f"{tree}\0{scope}\0" if tree else None  # no tree, no memory
        self.recalled = [f"{tree}\0{other}\0" for other in (scope, *also)] if tree else []  # ALSO: scopes whose pass stands for this one's
        self.fresh = fresh
        self.replayed = 0

    def current(self):
        """The memory of the files as they are now: this one, unless its maker, whose files can change under it, gives it another."""
        return self

    def entry(self, detail, prefix=None):
        return self.folder / hashlib.sha256(((prefix or self.prefix) + detail).encode()).hexdigest()[:32]

    def recall(self, detail):
        """(status, output) of the check's earlier pass on these files, in this scope or one that stands for it, or None."""
        if self.prefix is None or self.fresh:
            return None
        for prefix in self.recalled:
            try:
                entry = json.loads(self.entry(detail, prefix).read_text())
            except (OSError, ValueError):
                continue
            match entry:
                case [int() as status, str() as out] if not isinstance(status, bool):
                    self.replayed += 1
                    return status, out

    def keep(self, detail, status, out):
        if self.prefix is not None:
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                self.entry(detail).write_text(json.dumps([status, out]))
            except OSError:
                pass  # a git dir the run cannot write is no reason to lose the table

    def report(self):
        return f"\ncached: {self.replayed} checks replayed from an earlier pass on the same files; --fresh runs them again" if self.replayed else ""


class Sweep:
    """Whether the rows passing at the head all still pass with one file changed, the checks that failed most tried first, each result kept in the git common dir's `teamwork-clone-sweeps/`."""

    def __init__(self, root, held, options, live, changed):
        self.held = held
        self.changed = changed  # {path: its blob at the head, or None when gone} of each file the change touches
        self.base = git_output("rev-parse", f"{git_output('merge-base', base_ref(options.ref), 'HEAD', cwd=root)}^{{tree}}", cwd=root)
        self.options = options
        self.live = live
        self.kills = collections.Counter()
        self.lock = threading.Lock()
        self.folder = pathlib.Path(git_output("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root), "teamwork-clone-sweeps")
        outside = [outside_files(criteria_check.expectation(criterion[2])[0], root) for _, criterion in held]
        # a check that names a folder outside the repository reads files no key holds, so its results are never kept
        self.outside = None if None in outside else outside
        self.prefix = None if None in outside else json.dumps([git_output("rev-parse", "HEAD^{tree}", cwd=root), options.timeout, held, outside])
        self.replayed = 0
        self.unswept = set()
        # the runs a paid check has left, its run at the head spent, taken without a race by parallel jobs
        self.budgets = {label: threading.Semaphore(max(criteria_check.paid(criterion[2]) - 1, 0))
                        for label, criterion in held if criteria_check.paid(criterion[2]) is not None}
        os.environ.pop("PYTHONPYCACHEPREFIX", None)  # bytecode kept outside a clone would outlive the text it was made from

    def entry(self, prefix, file, state):
        return self.folder / hashlib.sha256(f"{prefix}\0{file}\0".encode() + state).hexdigest()[:32]

    def replay(self, entries):
        """The kept result of the first of ENTRIES that holds one, as True for alive, or None."""
        for entry in entries if not self.options.fresh else []:
            if entry.exists():
                with self.lock:
                    self.replayed += 1
                return entry.read_text() == "alive"

    def alive(self, copy, file, state, change, undo, narrow=None):
        """True when every row NARROW() names, every held row by default, passes in COPY with FILE made STATE by CHANGE, which UNDO takes back; kept
        under the head's files, and for a narrowed mutant also under the base's files and those of the change its rows reach, so a later head that
        changed only files they do not reach replays it; a result killed by a check that is not settled is not kept, so a later sweep runs it again."""
        entries = [self.entry(self.prefix, file, state)] if self.prefix else []
        found = self.replay(entries)
        if found is not None:
            return found
        held, unreached = narrow() if narrow else (self.held, set())
        if narrow and self.outside is not None:
            files = {path: blob for path, blob in self.changed.items() if path not in unreached}
            entries.append(self.entry(json.dumps([self.base, self.options.timeout, held, self.outside, sorted(files.items(), key=str)]), file, state))
            found = self.replay(entries[-1:])
            if found is not None:
                return found
        with self.lock:
            # a paid check last, so a revert another check kills spends nothing
            order = sorted(held, key=lambda held: (criteria_check.paid(held[1][2]) is not None, -self.kills[held[0]]))
        change()
        killer, settled, capped = None, True, None
        try:
            # Python runs a `.pyc` made from another text of the same size and second, whether of the swept file or of a copy a check made
            for cache in list(pathlib.Path(copy).rglob("__pycache__")):
                shutil.rmtree(cache, ignore_errors=True)
            for label, criterion in order:
                result, done = self.judged(label, criterion, copy)
                if result in ("capped", "paid"):
                    capped = (label, result)
                elif result != "pass":
                    killer, settled = label, done
                    break
        finally:
            undo()
        if capped and not killer:
            with self.lock:
                self.unswept.add((file, *capped))
            return False
        if killer:
            with self.lock:
                self.kills[killer] += 1
        if settled:
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                for entry in entries:
                    entry.write_text("killed" if killer else "alive")
            except OSError:
                pass  # a git dir the run cannot write is no reason to lose the sweep
        return killer is None

    def judged(self, label, criterion, copy):
        """(result, settled) of the held row LABEL in COPY; a timeout, the live-run cap or a missing watched path, whose status is None, and a live check,
        whose session may fail for a rate limit or a login, are not settled, so a mutant one of them kills is run again by a later sweep instead of replayed;
        a paid check that used its runs is `paid`, not run."""
        detail = criterion[2]  # a held row passed, so it is a `[check]` with a test
        if label in self.budgets and not self.budgets[label].acquire(blocking=False):
            return "paid", False
        command, test = criteria_check.expectation(detail)
        status, out = execute(command, detail, copy, self.options.timeout, self.live)
        if out == CAPPED.format(self.live.cap):
            return "capped", False
        return criteria_check.verdict(test, status, out), status is not None and not criteria_check.live_stage(detail)

    def report(self):
        return f"\ncached: {self.replayed} reverts and mutants replayed from an earlier sweep of the same files; --fresh sweeps them again" if self.replayed else ""


def git_state(root):
    """The commit, branch and index state of ROOT as text, since a check may read them and equal files do not make them equal."""
    status = call(["git", "status", "--porcelain=v1", "-z"], cwd=root, text=True).stdout
    return "\0".join([git_output("rev-parse", "HEAD", cwd=root), git_output("symbolic-ref", "-q", "HEAD", cwd=root), status])


def tree_of_files(root):
    """The git tree of every file in ROOT not ignored, as a sha, so equal files give an equal tree whoever wrote them; empty when git cannot say."""
    with tempfile.TemporaryDirectory(prefix=temporary_prefix("index")) as folder:
        environment = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(folder, "index"))}
        added = call(["git", "add", "-A"], cwd=root, env=environment)
        written = call(["git", "write-tree"], cwd=root, env=environment, text=True)
        return written.stdout.strip() if not added.returncode and not written.returncode else ""


def execute(command, detail, cwd, timeout, live):
    """(status, output) of a check, its live first stage replayed from a saved transcript when it has one."""
    stages = criteria_check.live_stage(detail)
    return live.run(*stages, criteria_check.watched(detail), cwd, timeout) if stages else run(command, cwd, timeout)


def recalled(memory, detail, command, cwd, timeout, live, passes):
    """(status, output) of a check from MEMORY when it passed on these files, else from running it, kept when PASSES(status, output) holds."""
    outside = outside_files(command, memory.root) if memory else None  # read before the run, which may write a file it names
    key = f"{detail}\0{outside}"
    found = memory.recall(key) if memory and outside else None
    if found:
        return found
    with job_slot(lambda: within(timeout)):
        # a pass is kept under the files the check runs on, which a wait for the slot may have changed
        kept = memory.current() if memory else None
        outside = outside_files(command, memory.root) if memory else None
        status, out = execute(command, detail, cwd, timeout, live)
    if outside and passes(status, out):
        kept.keep(f"{detail}\0{outside}", status, out)
    return status, out


# only a program that runs the missing file says so: a read of it (`grep`, `cat`, `sed`) names its own program first
MISSING_FILE = re.compile(r"can't open file '(?P<python>[^']+)': \[Errno 2\]|^(?:ba|z)?sh(?:: line \d+)?: (?P<shell>[^:]+): No such file or directory$"
                          r'|^error: Module not found "(?P<bun>[^"]+)"$')


def absent_in_export(out, archive):
    """Whether every line of OUT says a file is missing that the export ARCHIVE lacks, as a check's script does that the change adds."""
    found = [MISSING_FILE.search(line) for line in out.splitlines()]
    paths = [pathlib.Path(archive, hit["python"] or hit["shell"] or hit["bun"]) for hit in found if hit]
    return bool(out) and all(found) and all(path.resolve().is_relative_to(pathlib.Path(archive).resolve()) and not path.exists() for path in paths)


def base_row(label, kind, name, detail, archive, timeout, live, memory, exported):
    command, test = criteria_check.expectation(detail)
    quoted = criteria_check.base_quote(detail)
    if kind != "check":
        return label, name, "unclear", "not run: not a `[check]`"
    if test[0] is None:
        return label, name, "unclear", f"not run: {test[1]}"
    # an `exits` check is decided by status, which the quoted text is not
    if test[0] != "prints":
        return label, name, "unclear", "not run: an `exits` check has no quoted output"
    if quoted is None:
        return label, name, "unclear", "not run: no one value after `on base`"
    status, out = recalled(memory, detail, command, archive, timeout, live, lambda status, out: status is not None and out == quoted)
    if "not a git repository" in out:
        return label, name, "unclear", "git needs a checkout, which the export lacks"
    if status is not None and out != quoted and absent_in_export(out, archive):
        out = "FAIL"  # a script the change adds is missing on base, which is the failure the criterion quotes
    if status is not None and out == quoted and criteria_check.verdict(test, status, out) != "pass":
        # what is left of the check once its file scans do nothing still prints the passing output on base, so a scan alone fails it there
        bare = criteria_check.without_scans(command, exported)
        if bare and criteria_check.verdict(test, *recalled(memory, detail + "\0no-scan", bare, archive, timeout, None, lambda status, out: status is not None)) == "pass":
            return label, name, "text scan", "a text scan alone fails it on base; the rest prints the passing output there"
    return label, name, "base ok" if status is not None and out == quoted else "wrong base", cell(out)


def pass_row(label, kind, name, detail, sample, cwd, timeout):
    command, test = criteria_check.expectation(detail)
    if kind != "check" or test[0] is None:
        return label, name, "unclear", "not run: not a `[check]` with a decidable pass"
    rest = criteria_check.after_first_pipe(command)
    if sample is None or rest is None:
        return label, name, "unclear", "not run: no sample, or no pipe to put it before"
    status, out = run(f"cat {shlex.quote(sample)} |{rest}", cwd, timeout)
    return label, name, {"pass": "pass ok", "fail": "wrong pass"}[criteria_check.verdict(test, status, out)], cell(out)


def base_ref(ref):
    if ref:
        return ref
    known = [git_output("symbolic-ref", "--short", "refs/remotes/origin/HEAD"), *(name for name in ("origin/main", "main") if git_output("rev-parse", "--verify", "--quiet", name))]
    return next(filter(None, known), None) or sys.exit("run-criteria: found no origin/HEAD, origin/main or main; name the base with --ref")


def run_on_base(root, ref, rows, timeout, live, memory):
    """Rows of every criterion run in a `git archive` copy of the base, so the head's files never answer."""
    with tempfile.TemporaryDirectory(prefix=temporary_prefix("base")) as folder:
        made_copies.add(pathlib.Path(folder).resolve())
        copy = export(root, ref, folder) or sys.exit(f"run-criteria: could not export {ref}; fetch it first")
        # the list is made before any check runs, so a file a check writes is not taken for one the base holds
        with tempfile.NamedTemporaryFile("w", prefix=temporary_prefix("files")) as exported_files:
            exported_files.write("".join(f"./{path.relative_to(copy)}\n" for path in pathlib.Path(copy).rglob("*") if path.is_file()))
            exported_files.flush()
            return [base_row(str(n), *criterion, copy, timeout, live, memory, exported_files.name) for n, criterion in enumerate(rows, 1)]


# the base exports and sweep clones this run made, whose checks' leftover processes it kills; a check in any other folder under the temporary
# folder, such as a judge's copy, is no copy of this run's, so a process naming that folder is not its to kill
made_copies = set()


def end_strays(folder):
    """Kill every process that runs a file of the temporary copy FOLDER, since a check may start a monitor in a session of its own that outlives it, and a copy with a hunk reverted can miss the call that ends it."""
    listed = call(["ps", "-A", "-o", "pid=,command="]).stdout.decode(errors="replace").split("\n")  # `splitlines` would cut a command line at U+2028 and read its rest as a process
    for line in listed:
        pid, _, command = line.strip().partition(" ")
        if re.fullmatch("[0-9]+", pid) and int(pid) != os.getpid() and str(folder) + os.sep in command:
            try:
                os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError:  # it ended after the listing
                pass


def descendants(pid):
    """Every running process PID started, in its session or not."""
    children = {}
    for line in call(["ps", "-A", "-o", "pid=,ppid="], text=True).stdout.splitlines():
        child, parent = map(int, line.split())
        children.setdefault(parent, []).append(child)
    found, waiting = [], [pid]
    while waiting:
        started = children.get(waiting.pop(), [])
        found += started
        waiting += started
    return found


def run(command, cwd, timeout):
    """Run COMMAND under a job slot, its wait counted against the run's limit and never against TIMEOUT."""
    with job_slot(lambda: within(timeout)):
        return run_in_slot(command, cwd, timeout)


def run_in_slot(command, cwd, timeout):
    """(exit status or None on a timeout, stdout and stderr as one UTF-8 text, a byte that is none written as `\\xNN`)."""
    limit = within(timeout)
    process = subprocess.Popen(["bash", "-c", command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="backslashreplace",
                               start_new_session=True)
    try:
        out, _ = process.communicate(timeout=limit)
        return process.returncode, out.strip()
    except subprocess.TimeoutExpired:
        # read before the kill, since a child that left the check's session keeps its pipe open and is reparented once the session dies
        strays = descendants(process.pid)
        os.killpg(process.pid, signal.SIGKILL)
        for pid in strays:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:  # it ended with the session
                pass
        process.wait()  # never the output, which a process that left the tree before the timeout may hold open for good
        within(timeout)
        return None, f"timed out after {timeout} s; give a longer limit with --timeout <s>"
    finally:
        if any(pathlib.Path(cwd).resolve().is_relative_to(copy) for copy in made_copies):
            end_strays(pathlib.Path(cwd).resolve())


def cell(text):
    text = " / ".join(line.strip() for line in text.splitlines() if line.strip()).replace("|", "\\|")
    if len(text) <= CELL:
        return text
    mark = "… " + hashlib.sha256(text.encode()).hexdigest()[:12]  # so two outputs cut to one prefix stay two
    return text[:CELL - len(mark)] + mark


def row(label, kind, name, detail, cwd, timeout, live, memory=None):
    if kind == "score":
        return label, name, "judged", "not run: a score is judged"
    if kind != "check":
        return label, name, "unclear", "not run: no kind"
    command, test = criteria_check.expectation(detail)
    if test[0] is None:
        return label, name, "unclear", f"not run: {test[1]}"
    status, out = recalled(memory, detail, command, cwd, timeout, live, lambda status, out: criteria_check.verdict(test, status, out) == "pass")
    return label, name, criteria_check.verdict(test, status, out), cell(out)


def table_line(cells):
    return "| " + " | ".join([cells[0], cells[1].replace("|", "\\|"), *cells[2:]]) + " |"


def fingerprint(criterion):
    """The first 16 hex digits of the sha-256 of a criterion's kind, name and details, so any rewording changes it."""
    return hashlib.sha256("\0".join(criterion).encode()).hexdigest()[:16]


def criteria(text):
    for line in task_state.ITEM.findall(text):
        _, kind, name, detail = task_state.CRITERION.match(line).groups()
        if kind != "task":  # a part is met by its own task's close, never by a command
            yield kind or "", name or detail, detail if name else ""


def task_criteria(task):
    return list(criteria(task_state.sections(task.get("body")).get("done", "")))


def table_rows(comment):
    """The cells of each row of a table report, five per row."""
    rows = [[part.strip() for part in re.split(r"(?<!\\)\|", line)[1:-1]] for line in comment["text"].splitlines()]
    return [cells for cells in rows if len(cells) == 5]


def first_marks(task):
    """{sha-256: label} of the first table on the task, the criteria as first judged, which only a manager's or owner's `DECIDED:` changes;
    keyed by text, so a criterion inserted or removed above another leaves that one unchanged."""
    for comment in task.get("comments", []):
        if comment["kind"] == "report" and comment["line"].startswith(REPORT):
            return {cells[4]: cells[0] for cells in table_rows(comment) if cells[0] != "#" and not set(cells[0]) <= set("- ")}
    return None


def earlier_fails(task):
    """{sha-256: {output, ...}} of the `fail` rows in earlier tables on the task, dropped by a later table whose every row of that criterion passes;
    the `sha-256` tells apart criteria that share a name."""
    found = {}
    for comment in task.get("comments", []):
        if comment["kind"] == "report" and comment["line"].startswith(REPORT):
            rows = table_rows(comment)
            for mark in {cells[4] for cells in rows} - {cells[4] for cells in rows if cells[2] != "pass"}:
                found.pop(mark, None)
            for cells in rows:
                if cells[2] == "fail":
                    found.setdefault(cells[4], set()).add(cells[3])
    return found


def split_hunks(diff):
    """[(file, line, patch)] of each hunk of a `git diff -U0` text read as latin-1, so each byte stays one character: the file's header lines and the one hunk."""
    found = []
    for section in re.split(r"(?m)^(?=diff --git )", diff):
        head, *hunks = re.split(r"(?m)^(?=@@ )", section)
        file = re.search(r"^\+\+\+ b/(.+?)\t?$|^--- a/(.+?)\t?$", head, re.M)
        for hunk in hunks:
            old, new = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", hunk).groups()
            found.append((next(name for name in file.groups() if name).encode("latin-1").decode("utf-8", "replace"), int(new) or int(old), head + hunk.rstrip("\n") + "\n"))
    return found


def take_back(text, patches):
    """TEXT of a file read as latin-1 with the removed lines of each one-hunk PATCHES entry put back where the hunk added or changed them, last hunk first so each keeps its line number; lines end at `\\n` only, since a file may hold other line breaks."""
    lines = re.findall(r"[^\n]*\n|[^\n]+", text)
    spans = []
    for patch in patches:
        header, _, body = patch[re.search(r"(?m)^@@ ", patch).start():].partition("\n")
        start, count = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))?", header).groups()
        count = 1 if count is None else int(count)
        first = int(start) if count == 0 else int(start) - 1
        removed, before = [], ""
        for row in re.findall(r"[^\n]*\n|[^\n]+", body):
            if row[0] == "-":
                removed.append(row[1:])
            elif row[0] == "\\" and before == "-":
                removed[-1] = removed[-1].removesuffix("\n")
            before = row[0]
        spans.append((first, count, removed))
    for first, count, removed in sorted(spans, key=lambda span: -span[0]):
        lines[first:first + count] = removed
    return "".join(lines)


def added_mutants(line, patch, text):
    """(line, start, end, replacement, kind) of each mutant of the lines a Python hunk adds in TEXT, its first added line being LINE, as byte spans:
    each `if`, `elif` or `while` test made `False`, each other comparison negated, each number made 0, or 1 when it is 0, each codec name given to
    `decode`, `encode` or `encoding=` made `latin-1`, or `utf-8` when it is that, each error handler given to `decode`, `encode`, `str` or `errors=` made `ignore`, or `replace` when it is `ignore`, and each list or tuple written without one element and each
    `and` or `or` without one operand, each path call swapped for its sibling in SIBLINGS, each `<side> == <text>` widened to
    `<text> in <side>` and each `sorted(<items>, ...)` made `list(<items>)`; a mutant that is not valid Python is left out."""
    added = range(line, line + sum(1 for each in patch.split("\n@@", 1)[-1].splitlines()[1:] if each.startswith("+")))
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    starts = [0]
    data = text.encode()
    for each in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(each))

    def span(node):
        return starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset

    tests = {id(node.test) for node in ast.walk(tree) if isinstance(node, (ast.If, ast.While))}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While)) and node.lineno in added:
            found.append((node.lineno, *span(node.test), b"False", "condition"))
        elif isinstance(node, ast.Compare) and node.lineno in added and id(node) not in tests:
            start, end = span(node)
            found.append((node.lineno, start, end, b"(not (" + data[start:end] + b"))", "comparison"))
        if isinstance(node, ast.Compare) and node.lineno in added and isinstance(node.ops[0], ast.Eq):
            text_side = node.comparators[0]
            if isinstance(text_side, ast.Constant) and isinstance(text_side.value, str):
                found.append((node.lineno, *span(node), ast.unparse(ast.Compare(text_side, [ast.In()], [node.left])).encode(), "equality"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sorted" and node.args and node.lineno in added:
            found.append((node.lineno, *span(node), ast.unparse(ast.Call(ast.Name("list"), node.args[:1], [])).encode(), "sort"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in SIBLINGS and node.func.end_lineno in added:
            end = span(node.func)[1]
            found.append((node.func.end_lineno, end - len(node.func.attr), end, SIBLINGS[node.func.attr].encode(), "path call"))
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float) and node.lineno in added:
            found.append((node.lineno, *span(node), b"1" if node.value == 0 else b"0", "number"))
        elif isinstance(node, ast.Call):
            named = node.args[:1] if isinstance(node.func, ast.Attribute) and node.func.attr in ("decode", "encode") else []
            for codec in named + [keyword.value for keyword in node.keywords if keyword.arg == "encoding"]:
                if isinstance(codec, ast.Constant) and isinstance(codec.value, str) and codec.lineno in added:
                    try:
                        latin = codecs.lookup(codec.value).name == "iso8859-1"
                    except (LookupError, ValueError):  # a text holding a NUL or a lone surrogate is refused as a value
                        continue
                    found.append((codec.lineno, *span(codec), b'"utf-8"' if latin else b'"latin-1"', "codec"))
            # `bytes.decode(codec, handler)`, `str.encode(codec, handler)` and `str(data, codec, handler)` take it by place; a codec there is no handler
            placed = node.args[1:] if named or getattr(node.func, "id", None) == "str" else []
            for handler in [*placed, {keyword.arg: keyword.value for keyword in node.keywords}.get("errors")]:
                if isinstance(handler, ast.Constant) and isinstance(handler.value, str) and handler.lineno in added:
                    try:
                        codecs.lookup_error(handler.value)
                    except (LookupError, ValueError):
                        continue
                    found.append((handler.lineno, *span(handler), {"ignore": b'"replace"'}.get(handler.value, b'"ignore"'), "error handler"))
        parts = []
        if isinstance(node, (ast.List, ast.Tuple)) and isinstance(node.ctx, ast.Load):
            parts, kind = node.elts, type(node).__name__.lower()
        elif isinstance(node, ast.BoolOp):
            parts, kind = node.values, "operands"
        for index, part in enumerate(parts):
            if part.lineno in added:
                rest = parts[:index] + parts[index + 1:]
                # the rest is written out whole, since cutting the part's own bytes would leave its comma, operator or bracket behind
                found.append((part.lineno, *span(node), ast.unparse(ast.BoolOp(node.op, rest) if kind == "operands" else type(node)(rest)).encode(), kind))
    valid = []
    for line, start, end, replacement, kind in sorted(found):
        try:
            ast.parse(data[:start] + replacement + data[end:])
        except SyntaxError:
            continue
        valid.append((line, start, end, replacement, kind))
    return valid


# the order of mutant kinds that keeps, one mutant per line, the most lines a recorded survivor led to a code fix on (task 1725)
YIELD_ORDER = ("codec", "sort", "equality", "operands", "number", "condition", "path call", "error handler", "tuple", "list", "comparison", "line")


def one_per_line(mutants):
    """Of MUTANTS, the first of each line by YIELD_ORDER, in line order, since a second mutant of a line rarely finds a gap the first misses."""
    best = {}
    for mutant in mutants:
        if mutant[0] not in best or YIELD_ORDER.index(mutant[4]) < YIELD_ORDER.index(best[mutant[0]][4]):
            best[mutant[0]] = mutant
    return sorted(best.values())


def removed_lines(file, line, patch, text):
    """(line, start, end, replacement, kind) of each mutant that removes alone one line the hunk PATCH adds to the code file FILE of TEXT, its first
    added line being LINE, as byte spans: each line that is not blank, a comment alone, a Python text standing alone, such as a docstring, or after the first line of a Python text;
    a Python removal that is no Python is left out."""
    count = sum(each.startswith("+") for each in patch.split("\n@@", 1)[-1].splitlines())
    data = text.encode()
    rows = re.findall(rb"[^\n]*\n|[^\n]+", data)
    python = file.endswith(".py")
    documented = set()
    if python:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                documented.update(range(node.lineno, node.end_lineno + 1))
            elif isinstance(node, ast.Constant):
                # a text's lines, such as a usage text's, are prose, which the judge reads as needed; removing its first or last is never Python
                documented.update(range(node.lineno, node.end_lineno))
    found = []
    for number in range(line, min(line + count, len(rows) + 1)):
        words = rows[number - 1].decode(errors="replace").strip()
        if not words or words.startswith(COMMENTS[pathlib.PurePosixPath(file).suffix]) or number in documented:
            continue
        start = sum(len(row) for row in rows[:number - 1])
        end = start + len(rows[number - 1])
        if python:
            try:
                ast.parse(data[:start] + data[end:])
            except SyntaxError:
                continue
        found.append((number, start, end, b"", "line"))
    return found


def raised_at_start(text):
    """[(line, start, end, replacement, kind)] of the one mutant that makes the Python TEXT raise at its first line, so every run of it
    fails alike; none for a text that is empty, as that of a file the sweep does not mutate is, or no Python."""
    try:
        ast.parse(text)
    except SyntaxError:
        return []
    first = 0  # the mutant goes before the first byte, since a later place may sit inside a comment
    return [(1, first, first, b"raise RuntimeError\n", "start of the file")] if text else []


# a `sitecustomize` every Python process of a check traced for its lines loads first: it appends to LOG, under the case its process runs for, its own start,
# each line it first runs of a file holding one of TARGETS' bytes, a read of such a file other than an import or a copy, `unseen` for a child that may run
# Python without this file, and `reader` for a child that may read any file as text
TRACER = """import hashlib, json, os, re, sys, _thread

LOG, TARGETS, FOLDER, NAMES = %r, %r, %r, %r
UNTRACED, TEXT_READERS = re.compile(%r), re.compile(%r)
SHELLS = {"sh", "bash", "zsh", "dash"}
CASE = os.environ.get("TEAMWORK_CASE")
_open, _write, _close = os.open, os.write, os.close


def _note(*entry):
    handle = _open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        _write(handle, (json.dumps([CASE, *entry]) + "\\n").encode())
    finally:
        _close(handle)


_hashed, _held, _busy = set(), {}, set()  # _busy: the threads hashing a file, whose own opens are not the check's


# the targets `path` has held, all of them, since lines of code loaded from it may run after it is rewritten or gone
def _digests(path):
    try:
        seen = os.stat(path)
        # hashed again after each write, since a check may write a target where it opened another file before
        key = path, seen.st_ctime_ns
        if key not in _hashed:
            _busy.add(_thread.get_ident())
            try:
                if seen.st_size in TARGETS.values() and os.path.isfile(path):
                    with open(path, "rb") as handle:
                        found = hashlib.sha256(handle.read()).hexdigest()
                    if found in TARGETS:
                        _held.setdefault(path, set()).add(found)
                _hashed.add(key)
            finally:
                _busy.discard(_thread.get_ident())
    except (OSError, ValueError):
        pass
    return _held.get(path, ())


def _line(code, number):
    for found in _digests(code.co_filename):
        _note("line", found, number)
    return sys.monitoring.DISABLE


def _traced(environment):
    # an environment passed as bytes has bytes keys, which `os.environ` refuses to be asked for
    path = next((value for key, value in environment.items() if os.fsdecode(key) == "PYTHONPATH"), "")
    return os.fsdecode(path).split(os.pathsep)[0] == FOLDER


def _hook(event, args):
    if _thread.get_ident() in _busy:
        return
    if event == "open":
        path = args[0]
        if isinstance(path, int):
            return
        try:
            frame = sys._getframe(1)
        except ValueError:
            return  # no Python frame: the interpreter opens the script it is about to run
        caller = frame.f_code.co_filename
        # a loader's `get_code` opens a source for an import or `runpy` to run it, whose lines are traced; its other callers, as its other readers, take the text
        if os.path.basename(caller) == "shutil.py" or caller.startswith("<frozen") and frame.f_back.f_code.co_name == "get_code" and getattr(
                frame.f_back.f_back, "f_code", None) and frame.f_back.f_back.f_code.co_name in ("exec_module", "_get_module_details"):
            return
        for found in _digests(os.path.abspath(os.fsdecode(path))):
            _note("line", found, 0)
    elif event in ("subprocess.Popen", "os.posix_spawn", "os.exec", "os.system"):
        if event == "os.system":
            environment, words = os.environ, []
        else:
            words = [os.fsdecode(word) for word in (args[1] if isinstance(args[1], (list, tuple)) else [args[1]])]
            environment = args[3] if event == "subprocess.Popen" else args[2]
        said = " ".join(words) if words else os.fsdecode(args[0])
        # the program a child runs, not a word it is handed, such as `diff` given to `--body`
        program = os.path.basename(words[0]) if words else ""
        # a shell's script, or the words of a program that starts another, such as `env grep` or `find -exec cat`
        script = " ".join(words[1:]) if program in SHELLS | {"env", "xargs", "find", "nice", "timeout", "time"} else ""
        if TEXT_READERS.fullmatch(program) or TEXT_READERS.search(script) or event == "os.system" and TEXT_READERS.search(said):
            _note("reader")
        read = TEXT_READERS.search(said) and any(name in said for name in NAMES)
        if read or UNTRACED.search(said) or not _traced(os.environ if environment is None else environment):
            _note("unseen")
    elif event in ("os.putenv", "os.unsetenv") and os.fsdecode(args[0]) == "PYTHONPATH":
        # a child started after this takes the process's own environment, which `os.environ` no longer tells
        if event == "os.unsetenv" or os.fsdecode(args[1]).split(os.pathsep)[0] != FOLDER:
            _note("unseen")


if hasattr(sys, "monitoring"):
    _note("start")
    sys.monitoring.use_tool_id(3, "reach")
    sys.monitoring.register_callback(3, sys.monitoring.events.LINE, _line)
    sys.monitoring.set_events(3, sys.monitoring.events.LINE)
    sys.addaudithook(_hook)
else:
    _note("unseen")
"""
# a command that may start a Python without TRACER, behind a shell the trace does not see into
UNTRACED = re.compile(r"PYTHONPATH|\benv\s+(?:-i\b|--ignore-environment)|\bpython[0-9.]*\b[^;&|]*\s-[A-Za-z]*[ISE]")
# a command that reads a file as text, which no trace of Python sees
TEXT_READERS = re.compile(r"(?<![\w-])(?:grep|rg|cat|sed|awk|diff|cmp|wc|head|tail|shasum|sha256sum|md5)(?![\w-])")


def traced(command, detail, copy, options, live, targets):
    """(status, {the case a process ran for, as `TEAMWORK_CASE` names it, or None: {sha-256 of a target: the lines run of it, 0 among them when it was read
    as text}} or None when the trace cannot be trusted, output, whether a process of it started a text reader such as grep or cat) of the check COMMAND
    run in COPY; one no trace can follow is not run."""
    sizes, names = targets
    if criteria_check.live_stage(detail) or criteria_check.paid(detail) is not None or UNTRACED.search(command) or TEXT_READERS.search(command) and any(name in command for name in names):
        return None, None, "", True
    with tempfile.TemporaryDirectory(prefix=temporary_prefix("reach")) as folder:
        log = pathlib.Path(folder, "reach.log")
        log.touch()
        pathlib.Path(folder, "sitecustomize.py").write_text(TRACER % (str(log), sizes, folder, names, UNTRACED.pattern, TEXT_READERS.pattern))
        # set by the command's own shell, so checks running beside this one keep their environment
        status, out = execute(f"unset TEAMWORK_CASE TEAMWORK_CASES; export PYTHONPATH={shlex.quote(folder)}${{PYTHONPATH:+:$PYTHONPATH}}; {command}",
                              detail, copy, options.timeout, live)
        entries = [json.loads(line) for line in log.read_text().splitlines()]
    kinds = {kind for _, kind, *_ in entries}
    if "start" not in kinds or "unseen" in kinds:
        return status, None, out, True
    found = {}
    for case, kind, *reached in entries:
        lines = found.setdefault(case, {})
        if kind == "line":
            lines.setdefault(reached[0], set()).add(reached[1])
    return status, found, out, "reader" in kinds


def reach_lines(text, line, removed):
    """The lines one of which runs whenever the Python TEXT does anything with a mutant of its LINE: those of the innermost statement holding it, with
    the header lines up to LINE of each statement whose header holds LINE, since a constant folded there is run as the header's first line, or, for a
    line REMOVED, which may change how other lines read a name, the body of the innermost function holding it; None when there is none."""
    kinds = ast.FunctionDef if removed else ast.stmt
    held = [node for node in ast.walk(ast.parse(text)) if isinstance(node, kinds) and (node.body[0] if removed else node).lineno <= line <= node.end_lineno]
    if not held:
        return None
    lines = set(min((range((node.body[0] if removed else node).lineno, node.end_lineno + 1) for node in held), key=len))
    rows = text.encode().splitlines()
    for node in [] if removed else held:
        body = getattr(node, "body", None)
        # a body on the header's last line leaves the header's text before it
        if isinstance(body, list) and (line < body[0].lineno or line == body[0].lineno and rows[line - 1][:body[0].col_offset].strip()):
            lines.update(range(node.lineno, line + 1))
    return lines


def beyond_statement(text, mutated, cut):
    """Whether a mutant changing the bytes CUT of TEXT may act outside its statement: the text it leaves, MUTATED, no longer compiles, as a `nonlocal`
    that lost its binding, so every import of the file fails, it moves the lines after it, which a line number read later tells, or CUT holds a word
    that decides how the whole function runs or where a name is bound."""
    try:
        compile(mutated, "<mutant>", "exec", dont_inherit=True)
    except (SyntaxError, ValueError):
        return True
    return mutated.count(b"\n") != text.count(b"\n") or re.search(rb"\byield\b|\bawait\b|:=", cut) is not None


def level(text, start, end, replacement):
    """REPLACEMENT for the bytes START to END of the Python TEXT with the line ends it drops put back after it, so no later line moves, unless the text
    then no longer compiles where it did without them."""
    padded = replacement + b"\n" * (text[start:end].count(b"\n") - replacement.count(b"\n"))
    for kept in (padded, replacement):
        try:
            compile(text[:start] + kept + text[end:], "<mutant>", "exec", dont_inherit=True)
            return kept
        except (SyntaxError, ValueError):
            pass
    return padded


class Reach:
    """Which lines of the swept Python files each held row runs at the head, a held runner told apart by the case each of its processes runs for, as
    `run_every` names it; a row whose trace cannot be trusted reaches every line. The rows are traced when first asked, so a sweep replayed whole traces none."""

    def __init__(self, sweep, runners, copy, texts, watched):
        """TEXTS: {path: text} of each swept file; WATCHED: the same of each file the change touches that only Python runs, whose runs and reads are traced too."""
        self.sweep, self.runners, self.copy, self.texts, self.watched = sweep, runners, copy, texts, watched
        self.targets = ({hashlib.sha256(data).hexdigest(): len(data) for data in (watched | texts).values()}, {os.path.basename(file) for file in texts})
        self.rows = {}  # label to {case name or None for the whole row: what `traced` found}
        self.readers = set()  # the rows a text reader of theirs, which no trace sees into, may read any file of
        self.lock = threading.Lock()

    def row(self, label, criterion, copy=None):
        detail = criterion[2]
        command, test = criteria_check.expectation(detail)
        if TEXT_READERS.search(command) and not self.texts:
            # a revert keeps this row whatever its trace shows, and no Python mutant asks it
            self.readers.add(label)
            return {None: None}
        progress(f"tracing the lines {label} runs")
        status, found, out, reader = traced(command, detail, copy or self.copy, self.sweep.options, self.sweep.live, self.targets)
        if reader or TEXT_READERS.search(command):
            self.readers.add(label)
        if criteria_check.verdict(test, status, out) != "pass" or found is None:
            return {None: None}
        if label in self.runners:
            return found  # None holds what the runner's own process runs, which every case runs beside
        whole = {}
        for lines in found.values():
            for sha, numbers in lines.items():
                whole.setdefault(sha, set()).update(numbers)
        return {None: whole}

    def traced_rows(self):
        with self.lock:
            missing = [(label, criterion) for label, criterion in self.sweep.held if label not in self.rows]
            self.rows.update(at_once(missing, self.runners, self.row, self.copy))

    def unreached(self, kept, runs):
        """The files of the change that none of RUNS, the traces of the rows KEPT, runs or reads at the head; none when one of them cannot be traced."""
        data = {os.path.basename(path) for path in self.watched if not path.endswith(".py")}
        # a check's own text reader of a data file the change touches reads it where no trace sees
        if any(found is None for found in runs) or any(TEXT_READERS.search(command) and any(name in command for name in data)
                                                        for command in (criteria_check.expectation(criterion[2])[0] for _, criterion in kept)):
            return set()
        reached = {found_sha for found in runs for found_sha, numbers in found.items() if numbers}
        return {path for path, data in (self.watched | self.texts).items() if hashlib.sha256(data).hexdigest() not in reached}

    def whole(self):
        """(every held row, the files of the change none of them runs or reads at the head), for a revert, which every held row judges."""
        self.traced_rows()
        return self.sweep.held, self.unreached(self.sweep.held, [found for cases in self.rows.values() for found in cases.values()])

    def reverted(self, file):
        """(the held rows, and a runner's cases, that run or read FILE at the head, so that only they may judge a revert that rewrites it in place, every
        row whose trace cannot be trusted or that starts a text reader among them; the files of the change none of them runs or reads at the head)."""
        self.traced_rows()
        sha = hashlib.sha256((self.watched | self.texts)[file]).hexdigest()
        kept, runs = [], []
        for label, criterion in self.sweep.held:
            cases = self.rows[label]
            met = [name for name, found in cases.items() if found is None or found.get(sha)]
            if label in self.readers or len(met) == len(cases) or None in met:
                kept.append((label, criterion))
            elif met:
                command = criteria_check.expectation(criterion[2])[0]
                chosen = f"export TEAMWORK_CASES={shlex.quote(' '.join(met))}; {command}"
                kept.append((label, (*criterion[:2], criterion[2].replace(f"`{command}`", f"`{chosen}`", 1))))
            else:
                continue
            runs += cases.values()
        return kept, self.unreached(kept, runs)

    def narrowed(self, file, line, kind, mutated, cut):
        """(the held rows, and a runner's cases, that may meet the mutant of KIND at LINE of the swept FILE, which makes it MUTATED by changing its bytes CUT,
        the Python files of the change none of them runs or reads at the head), the second empty when one of them cannot be traced."""
        self.traced_rows()
        lines = None if kind == "start of the file" or beyond_statement(self.texts[file], mutated, cut) else reach_lines(self.texts[file].decode(), line, kind == "line")
        sha = hashlib.sha256(self.texts[file]).hexdigest()
        kept, runs = [], []
        for label, criterion in self.sweep.held:
            cases = self.rows[label]
            met = [name for name, found in cases.items() if found is None or found.get(sha, set()) & (found.get(sha, set()) if lines is None else lines | {0})]
            if len(met) == len(cases) or None in met:
                kept.append((label, criterion))
            elif met:
                command = criteria_check.expectation(criterion[2])[0]
                chosen = f"export TEAMWORK_CASES={shlex.quote(' '.join(met))}; {command}"
                kept.append((label, (*criterion[:2], criterion[2].replace(f"`{command}`", f"`{chosen}`", 1))))
            runs += cases.values() if met else []  # every case's reads, since the runner's own process may pass what it read to the cases it runs
        return kept, self.unreached(kept, runs)


def left_to_scores(found, files):
    """The FILES, sorted, that a `[score]` of FOUND covers by `covers:` and no `[check]` does, since a revert of theirs is judged by the score; none
    when a `[check]` names no `covers:`, since it covers every part."""
    def covers(detail, file):
        return any(file == path or file.startswith(path + "/") for path in (part.partition("#")[0].rstrip("/") for part in covered_parts(detail)))

    checks = [detail for kind, _, detail in found if kind == "check"]
    if any(not covered_parts(detail) for detail in checks):
        return []
    return sorted(file for file in files if not any(covers(detail, file) for detail in checks)
                  and any(covers(detail, file) for kind, _, detail in found if kind == "score"))


def unseen_hunk(file, patch):
    """Whether a hunk is one no check reads: a Markdown document's, or a JSON file's that changes only `version` lines, such as the bump every release asks."""
    if file.endswith(".md"):
        return True
    changed = [line[1:] for line in patch.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    return file.endswith(".json") and bool(changed) and all(re.match(r'\s*"version"\s*:', line) for line in changed)


def at_once(rows, runners, work, copy):
    """Label to WORK(label, criterion, folder) of each of ROWS: those of RUNNERS all at once, each in a clone of COPY made for it beside COPY before any
    row runs, since a runner that passes alone may fail beside another writing the same files, as a revert job owns its clone; then the rest one at a
    time in COPY, since a task's own check may share files with another; each run still waits for a job slot."""
    together = [(label, criterion) for label, criterion in rows if label in runners]
    own = [tempfile.mkdtemp(prefix="runner-", dir=os.path.dirname(copy)) for _ in together]
    for folder in own:
        shutil.copytree(copy, os.path.join(folder, "tree"), symlinks=True)
    with concurrent.futures.ThreadPoolExecutor(max(len(together), 1)) as pool:
        done = dict(zip((label for label, _ in together), pool.map(lambda item, folder: work(*item, os.path.join(folder, "tree")), together, own)))
    for folder in own:
        shutil.rmtree(folder, ignore_errors=True)
    done.update((label, work(label, criterion, copy)) for label, criterion in rows if label not in runners)
    return {label: done[label] for label, _ in rows}


def run_per_hunk(options, task, root, live):
    """Names each hunk of the change whose revert alone turns no passing row into another result; exit 1 on one."""
    ref = base_ref(options.ref)
    diff = call(["git", "-c", "core.quotepath=false", "diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/", "-U0", f"{ref}...HEAD"], cwd=root).stdout
    hunks = split_hunks(diff.decode("latin-1"))
    found = [(str(n), criterion) for n, criterion in enumerate(task_criteria(task), 1)]
    runners = sorted({file for file, _, _ in hunks if RUNNER.search(file)})
    left = left_to_scores(task_criteria(task), {file for file, _, _ in hunks})
    hunks = [hunk for hunk in hunks if hunk[0] not in left]
    if options.since:
        # a hunk no line of which moved since the last sweep keeps that sweep's result, so only the moved ones are swept
        moved = changed_lines(root, options.since)
        # a file changed with no hunk since, such as a binary, moved as a whole
        # the line before a hunk counts as its own, since a fix that removes the hunk's first lines touches that line
        kept = [hunk for hunk in hunks if hunk[0] not in moved or moved[hunk[0]] and not moved[hunk[0]] & {hunk_lines(hunk)[0] - 1, *hunk_lines(hunk)}]
        hunks = [hunk for hunk in hunks if hunk not in kept]
    found += [(file, ("check", file, f"`{'bun' if file.endswith('.ts') else 'python3'} {file}` exits 0")) for file in runners]

    # a check that passed on the head's files is replayed, so a second sweep of the same head runs none; a pass of `run-criteria.py <task>` in a
    # checkout with no uncommitted change, kept under the tree of its files, ran on the files the clone holds, so it stands for the clone's
    tree = git_output("rev-parse", "HEAD^{tree}", cwd=root)
    clean = not git_output("status", "--porcelain", cwd=root)  # an index that differs from the files, as after `git rm --cached`, is in no tree
    memory = Memory(root, tree, "hunks in a clone", options.fresh, [f"{root}\0{git_state(root)}"] * clean)
    # `-z` names each path as it is, never quoted
    listed = call(["git", "ls-tree", "-r", "-z", "HEAD"], cwd=root, text=True).stdout.split("\0")
    blobs = dict(reversed(entry.split(" ", 2)[2].split("\t", 1)) for entry in listed if entry)
    changed = {name: blobs.get(name) for name in call(["git", "diff", "--name-only", "-z", f"{ref}...HEAD"], cwd=root, text=True).stdout.split("\0") if name}

    def results(copy):
        """Label to result of each row in COPY, a runner's in a clone of COPY of its own."""
        return at_once(found, runners, lambda label, criterion, there: row(label, *criterion, there, options.timeout, live, memory)[2], copy)

    with tempfile.TemporaryDirectory(prefix=temporary_prefix("hunks")) as folder:
        made_copies.add(pathlib.Path(folder).resolve())
        # mise refuses an untrusted mise.toml, so a pinned toolchain would fail every check in a clone; trust this run's copies alone
        os.environ["MISE_TRUSTED_CONFIG_PATHS"] = os.pathsep.join(filter(None, [os.environ.get("MISE_TRUSTED_CONFIG_PATHS"), str(pathlib.Path(folder).resolve())]))
        # the head's clone is never changed once its checks ran, so each job's copy is made from it while other jobs change theirs
        first = clone(root, folder) or sys.exit("run-criteria: could not clone HEAD")
        at_head = results(first)
        failing = [label for label, result in at_head.items() if result == "fail" and label not in runners]
        # a check that fails only in the clone, such as one that reads a file git does not track, cannot judge a hunk there, so it is not held
        criterion_of = dict(found)
        exported_only = [label for label in failing if row(label, *criterion_of[label], root, options.timeout, live)[2] == "pass"]
        for label in exported_only:
            print(f"{label}: not swept: it fails in a clone of the head and passes in the checkout, as a check of an untracked file does")
        failing = [label for label in failing if label not in exported_only]
        if failing:
            print(*[f"{label}: fails at the head: make it pass first, since a hunk cannot be judged by a criterion that does not" for label in failing], sep="\n")
            print(live.report(), end="")
            return 1
        sweep = Sweep(root, [(label, criterion) for label, criterion in found if at_head[label] == "pass"], options, live, changed)
        jobs = options.jobs or os.cpu_count()
        copies = queue.Queue()
        for n in range(jobs):
            # each job owns a clone, since a check may write into the tree it runs in
            shutil.copytree(first, os.path.join(folder, str(n)), symlinks=True)
            copies.put(os.path.join(folder, str(n)))

        def in_a_copy(work, *argv):
            """WORK run on an idle clone."""
            copy = copies.get()
            try:
                return work(copy, *argv)
            finally:
                copies.put(copy)

        def survives(copy, group):
            """True when no passing row changes with every hunk of GROUP, all of one file or link, reverted together."""
            progress(f"reverting {len(group)} hunks of {group[0][0]}, file {list(by_file).index(group[0][0]) + 1} of {len(by_file)}")
            path = pathlib.Path(copy, group[0][0])
            link = os.readlink(path) if path.is_symlink() else None
            kept = path.read_bytes() if link is None and path.is_file() else None
            mode = path.stat().st_mode if kept is not None else None
            before = os.fsencode(link) + b"\n" if link is not None else kept
            text = take_back(before.decode("latin-1") if before is not None else "", [patch for _, _, patch in group])
            absent = not text and "\nnew file mode " in group[0][2]
            symlink = "120000" in group[0][2].split("\n@@", 1)[0]
            made = [folder for folder in reversed(path.parents) if not folder.exists()]

            def revert():
                path.unlink(missing_ok=True)
                if not absent:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if symlink:
                        os.symlink(text.rstrip("\n").encode("latin-1"), path)
                    else:
                        path.write_bytes(text.encode("latin-1"))
                        if mode is not None:
                            path.chmod(stat.S_IMODE(mode))

            def restore():
                path.unlink(missing_ok=True)
                for folder in made[:1]:
                    shutil.rmtree(folder)
                if link is not None:
                    os.symlink(link, path)
                elif kept is not None:
                    path.write_bytes(kept)
                    path.chmod(stat.S_IMODE(mode))

            state = b"absent" if absent else (b"link\0" if symlink else b"file\0") + text.encode("latin-1")
            # a file the revert rewrites in place is met only by the rows that run or read it; one it makes, removes or links may change any listing
            in_place = reach and group[0][0] in reach.watched and not absent and not symlink
            narrow = functools.partial(reach.reverted, group[0][0]) if in_place else reach.whole if swept else None
            return sweep.alive(copy, group[0][0], state, revert, restore, narrow)

        def judged_file(copy, group):
            """(hunks needed by no row, hunks not judged one by one) of a file of many hunks, judged whole and by halves."""
            if survives(copy, group):
                return group, []
            halves = [group[:len(group) // 2], group[len(group) // 2:]]
            passing = [half for half in halves if survives(copy, half)]
            return [hunk for half in passing for hunk in half], [hunk for half in halves if half not in passing for hunk in half]

        finished, counting = collections.Counter(), threading.Lock()

        def mutant_survives(copy, file, text, start, end, replacement, where, narrow):
            path = pathlib.Path(copy, file)
            data = text.encode()
            if narrow:
                replacement = level(data, start, end, replacement)  # a moved line would reach checks no statement of the mutant runs
            mutated = data[:start] + replacement + data[end:]
            alive = sweep.alive(copy, file, b"file\0" + mutated, lambda: path.write_bytes(mutated), lambda: path.write_text(text),
                                narrow and functools.partial(narrow, mutated, data[start:end]))
            # jobs end in any order, so the count is of the file's mutants finished, which reaches the total last
            with counting:
                finished[file] += 1
                progress(f"mutant {finished[file]}{where}")
            return alive

        by_file = {}
        for hunk in hunks:
            by_file.setdefault(hunk[0], []).append(hunk)
        unneeded, unseen, conditions, mutants, unjudged, crowded = [], [], 0, 0, [], []
        gate = LoadGate()
        swept = {file: pathlib.Path(first, file).read_bytes() for file in by_file
                 if file.endswith(".py") and pathlib.Path(first, file).is_file() and "fixtures" not in pathlib.PurePosixPath(file).parts}
        # a file of another code, or one run by its own mode, runs where no Python trace sees, so it stays in every key
        # a link is no file a trace reads, so a revert that rewrites one is met by every check
        watched = {name: pathlib.Path(first, name).read_bytes() for name in changed if pathlib.Path(first, name).is_file() and not pathlib.Path(first, name).is_symlink()
                   and (name.endswith(".py") or pathlib.PurePosixPath(name).suffix not in COMMENTS and not os.access(pathlib.Path(first, name), os.X_OK))}
        reach = None
        if swept or watched:
            # in a clone of its own, since a traced check may leave files behind
            shutil.copytree(first, os.path.join(folder, "reach"), symlinks=True)
            reach = Reach(sweep, runners, os.path.join(folder, "reach"), swept, watched)
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            reverts = {}
            for file, group in by_file.items():
                if len(group) > FEW_HUNKS and not options.each:
                    # a file of many hunks, such as a built page, is judged whole and by halves, so the rest of it is judged only when --each asks
                    reverts[file] = pool.submit(gate.run, in_a_copy, judged_file, group)
                else:
                    reverts[file] = [pool.submit(gate.run, in_a_copy, survives, [hunk]) for hunk in group]
            alone, tried = {}, {}
            for place, (file, group) in enumerate(by_file.items(), 1):
                if isinstance(reverts[file], list):
                    alone[file] = [hunk for hunk, revert in zip(group, reverts[file]) if revert.result()]
                else:
                    alone[file], failing = reverts[file].result()
                    if failing:
                        unjudged.append((file, len(failing)))
                path = pathlib.Path(first, file)
                python = file.endswith(".py")
                try:
                    code = pathlib.PurePosixPath(file).suffix in COMMENTS and path.is_file() and "fixtures" not in pathlib.PurePosixPath(file).parts
                    text = path.read_text() if code else ""
                except UnicodeDecodeError:
                    text = ""
                kept_hunks = [hunk for hunk in group if hunk not in alone[file]]
                needed = [added_mutants(line, patch, text if python else "") for _, line, patch in kept_hunks]
                for _, line, patch in kept_hunks:
                    removals = removed_lines(file, line, patch, text) if text else []
                    if len(removals) > FEW_LINES and not options.each:
                        crowded.append((file, line, len(removals)))
                    elif len(removals) >= 2:
                        needed.append(removals)
                # a file whose every hunk is unneeded is named already, so only one a criterion needs is made to raise
                made = (list if options.each else one_per_line)([mutant for each in needed for mutant in each]) + raised_at_start(text if python else "") * bool(kept_hunks)
                tried[file] = [(number, start, end, replacement, kind, text,
                                pool.submit(gate.run, in_a_copy, mutant_survives, file, text, start, end, replacement, f" of {len(made)} in {file}, file {place} of {len(by_file)}",
                                            functools.partial(reach.narrowed, file, number, kind) if file in swept else None))
                               for number, start, end, replacement, kind in made]
            for file in by_file:
                unneeded += [f"{file}:{line}: unneeded hunk: a hunk whose revert fails no criterion is unneeded, or its criterion is vacuous" for _, line, patch in alone[file] if not unseen_hunk(file, patch)]
                unseen += [f"{file}:{line}: unseen hunk: no check reads a document or a version line, so the judge reads it" for _, line, patch in alone[file] if unseen_hunk(file, patch)]
                for number, start, end, replacement, kind, text, alive in tried[file]:
                    data = text.encode()
                    if kind == "condition":
                        conditions += 1
                    elif kind != "line":
                        mutants += 1
                    if alive.result() and kind == "line":
                        unneeded.append(f"{file}:{number}: unneeded line: no criterion fails when the line `{' '.join(data[start:end].decode().split())[:80]}` is removed, so drop it or make a criterion need it")
                    elif alive.result() and kind == "condition":
                        unneeded.append(f"{file}:{number}: unneeded condition: no criterion reaches this branch, so drop it or make a criterion refuse through it")
                    elif alive.result():
                        unneeded.append(f"{file}:{number}: surviving mutant: no criterion fails when the {kind} `{' '.join(data[start:end].decode().split())[:80]}` becomes `{replacement.decode().strip()}`, so make a criterion fail on it or drop it")
    print(f"hunks: {len(hunks)} reverted against {ref}, {conditions} conditions made False, {mutants} mutants made, {len(unneeded)} unneeded" + (f", {len(unseen)} unseen" if unseen else "")
          + (f", {len(kept)} unchanged since {options.since}, not swept" if options.since else ""))
    if left:
        print(f"left to the judge's [score]: {', '.join(left)}: only a [score] covers them by `covers:`, so their hunks are not reverted")
    print(*unneeded, *unseen, sep="\n")
    print(*[f"{file}: {count} hunks not judged one by one, since reverting them together fails a criterion; --each judges each" for file, count in unjudged]
          + [f"{file}:{line}: {count} lines not judged one by one; --each judges each" for file, line, count in crowded]
          + [f"{file}: not swept by {label}: " + {"capped": f"it reached the live-run cap of {live.cap}, so its reverts count as needed; ask your manager to raise the cap",
                                                   "paid": f"it ran the {criteria_check.paid(dict(found)[label][2])} runs its `paid:` allows, so its reverts count as needed"}[why]
             for file, label, why in sweep.unswept],
          sep="\n")
    print(live.report() + memory.report() + sweep.report(), end="")
    return 1 if unneeded else 0


def run_with_samples(options, task, root):
    """The table of the criteria run at the head with a sample for the first stage of each; exit 1 on any `wrong pass`."""
    given = {}
    for sample in options.samples:
        position, _, sample_file = sample.partition("=")
        if not position.isdigit() or not sample_file:
            sys.exit(f"run-criteria: --pass wants <n>=<sample-file>, got {sample}")
        given[int(position)] = os.path.abspath(sample_file)
    found = task_criteria(task)
    if set(given) - set(range(1, len(found) + 1)):
        sys.exit(f"run-criteria: --pass names a criterion the task lacks; it has {len(found)}")
    rows = [pass_row(str(n), *criterion, given.get(n), root, options.timeout) for n, criterion in enumerate(found, 1)]
    print("REPORTED: pass outputs at " + git_output("rev-parse", "HEAD", cwd=root) + "\n\n| # | criterion | result | output on sample |\n| --- | --- | --- | --- |")
    for table_row in rows:
        print(table_line(table_row))
    if any(table_row[2] == "wrong pass" for table_row in rows):
        print(WRONG_PASS_FIX)
        return 1
    return 0


def run_against_base(options, task, root, live):
    """The table of the criteria run in an export of the base; exit 1 on any `wrong base`."""
    live.strict = False
    ref = base_ref(options.ref)
    sha = git_output("rev-parse", "--short", ref, cwd=root)
    memory = Memory(root, git_output("rev-parse", f"{ref}^{{tree}}", cwd=root), "base", options.fresh)
    rows = run_on_base(root, ref, task_criteria(task), options.timeout, live, memory)
    print(f"REPORTED: base outputs at {ref} {sha}\n\n| # | criterion | result | output on base |\n| --- | --- | --- | --- |")
    for table_row in rows:
        print(table_line(table_row))
    if any(table_row[2] == "wrong base" for table_row in rows):
        print(WRONG_BASE_FIX)
    if any(table_row[2] == "text scan" for table_row in rows):
        print(TEXT_SCAN_FIX)
    print(live.report() + memory.report(), end="")
    return 1 if any(table_row[2] in ("wrong base", "text scan") for table_row in rows) else 0


def run_at_head(options, task, root, live):
    """The table of the criteria run at the head; exit 1 on any `fail`."""
    found = [(str(n), criterion) for n, criterion in enumerate(task_criteria(task), 1)]
    def files():
        return Memory(root, tree_of_files(root), f"{root}\0{git_state(root)}", options.fresh)

    memory = files()
    memory.current = files
    rows = [(*row(label, *criterion, root, options.timeout, live, memory), fingerprint(criterion)) for label, criterion in found]
    print(f"{HEADER}{git_output('rev-parse', 'HEAD', cwd=root)}" + (" with uncommitted changes" if git_output("status", "--porcelain", cwd=root) else ""))
    print("\n| # | criterion | result | output | sha-256 |\n| --- | --- | --- | --- | --- |")
    for table_row in rows:
        print(table_line(table_row))
    before, first = earlier_fails(task), first_marks(task)
    for label, name, result, out, mark in rows:
        if result == "fail" and out in before.get(mark, ()):
            print(f"\nBLOCKED due: {name} failed with the same output as in an earlier table; ask your manager by `BLOCKED:`.")
    if first is not None:
        marks = {mark for *_, mark in rows}
        for label, *_, mark in rows:
            if mark not in first:
                print(f"\nadded or reworded since the first table: {label}")
        for mark, label in first.items():
            if mark not in marks:
                print(f"\ndropped since the first table: {label}")
    print(live.report() + memory.report(), end="")
    return 1 if any(table_row[2] == "fail" for table_row in rows) else 0


COVERS = re.compile(r"\bcovers:\s*(?P<parts>(?:`[^`]+`\s*,?\s*)+)")
HEADING = re.compile(r"^(?P<level>#{1,6})\s+(?P<title>.*?)\s*#*\s*$")


def covered_parts(detail):
    """The parts a criterion's `covers:` clause names, each a path, a folder or `<path>#<section>`; none means all."""
    match = COVERS.search(detail)
    return re.findall(r"`([^`]+)`", match["parts"]) if match else []


def slug(heading):
    """A Markdown heading's anchor as GitHub writes it: lower case, punctuation dropped, each space a `-`."""
    return re.sub(r" ", "-", re.sub(r"[^\w\- ]", "", heading.lower()))


PARSED = ("handle_starttag", "handle_endtag")  # html.parser calls these by name


class ElementSpans(html.parser.HTMLParser):
    """Line spans of each element with an `id`, from its start tag's line to its end tag's; an element never closed has none, and of two with one `id` the first to end keeps it."""

    def __init__(self):
        super().__init__()
        self.spans, self.open = {}, []

    def handle_starttag(self, tag, attributes):
        line, _ = self.getpos()
        self.open.append((tag, dict(attributes).get("id"), line))

    def handle_endtag(self, tag):
        inner = [index for index, (name, _, _) in enumerate(self.open) if name == tag]
        if inner:
            index = max(inner)  # the innermost open element of that tag; any opened inside it close with it
            last, _ = self.getpos()
            for _, found, line in self.open[index:]:
                self.spans.setdefault(found, (line, last))
            del self.open[index:]


def section_span(text, path, section):
    """(first, last) line of SECTION in TEXT: a Markdown heading's slug up to the next heading as high, or an HTML element's `id`; None when absent."""
    if path.endswith((".html", ".htm")):
        parser = ElementSpans()
        parser.feed(text)
        return parser.spans.get(section)
    lines, fenced = text.splitlines(), False
    headings = []
    for line in lines:
        fenced ^= line.lstrip().startswith(("```", "~~~"))
        headings.append(None if fenced else HEADING.match(line))  # a `#` line inside a code fence is no heading
    for number, match in enumerate(headings, 1):
        if match and slug(match["title"]) == section:
            # enumerate from NUMBER gives each later line the number of the line before it, the section's last
            return number, next((before for before, other in enumerate(headings[number:], number)
                                 if other and len(other["level"]) <= len(match["level"])), len(lines))
    return None


def hunk_lines(hunk):
    """The head lines a one-hunk patch spans; one that only removes spans the line before it."""
    start, count = re.search(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))?", hunk[2]).groups()
    return range(int(start), int(start) + int(count or "1")) or [int(start)]


def changed_lines(root, since):
    """{file: set of head lines} each hunk between SINCE and the head touches; a hunk that only removes touches the line before it, and a file changed with no hunk, or whose name git quotes, maps to an empty set."""
    diff = call(["git", "-c", "core.quotepath=false", "diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/", "-U0", since, "HEAD"], cwd=root)
    if diff.returncode:
        sys.exit(f"run-criteria: --since {since} names no commit here")
    names = call(["git", "diff", "--no-renames", "--name-only", "-z", since, "HEAD"], cwd=root, text=True)
    found = {file: set() for file in names.stdout.split("\0") if file}  # a file with no hunk keeps an empty set: it changed as a whole
    # a name git quotes in a header, one with a `"`, a tab or a backslash, gets no hunk read, so it changed as a whole
    named = "".join(part for part in re.split(r"(?m)^(?=diff --git )", diff.stdout.decode("latin-1")) if not part.startswith('diff --git "'))
    for hunk in split_hunks(named):
        found[hunk[0]].update(hunk_lines(hunk))
    return found


def run_since(options, task, root):
    """Names each criterion whose covered parts changed between `--since` and the head, to be judged again, and each changed line no criterion covers."""
    changed = changed_lines(root, options.since)
    found = task_criteria(task)
    wholes, sections, missing, touched = set(), {}, [], {}
    for n, (_, _, detail) in enumerate(found, 1):
        for part in covered_parts(detail):
            path, _, section = part.partition("#")
            path = path.rstrip("/")
            if not section:
                wholes.add(path)
                touched.setdefault(n, []).extend(part for file in changed if file == path or file.startswith(path + "/"))
                continue
            # the head commit's file, since the hunks are the head commit's and an uncommitted edit would shift its lines
            head = call(["git", "show", f"HEAD:{path}"], cwd=root)
            span = section_span(head.stdout.decode(errors="replace"), path, section)  # a file the head lacks prints nothing, so it holds no section
            if span is None:
                missing.append(f"{n}: covers `{part}`, which the head lacks: name a section by its Markdown heading's anchor or an HTML element's `id`")
                touched.setdefault(n, []).append(part)
                continue
            first, last = span
            sections.setdefault(path, set()).update(range(first, last + 1))
            # a file with no hunk, such as a binary or a mode change, changed as a whole, so every section of it did
            if path in changed and (not changed[path] or any(first <= line <= last for line in changed[path])):
                touched.setdefault(n, []).append(part)
    short = git_output("rev-parse", "--short", options.since, cwd=root)
    print(f"since {short}: {len(changed)} files changed")
    whole = [n for n, (_, _, detail) in enumerate(found, 1) if not covered_parts(detail)]
    for n, (_, name, _) in enumerate(found, 1):
        if n in whole:
            print(f"{n}: judge again: it names no `covers:`, so it covers every part")
        elif touched.get(n):
            print(f"{n}: judge again: {', '.join(f'`{part}`' for part in dict.fromkeys(touched[n]))} changed")
        else:
            print(f"{n}: unchanged since {short}: keep its verdict")
    for line in missing:
        print(line)
    if not whole:
        for file, lines in changed.items():
            if any(file == path or file.startswith(path + "/") for path in wholes):
                continue
            outside = lines - sections.get(file, set()) if lines else (set() if file in sections else {1})
            if outside:
                print(f"{file}:{min(outside)}: covered by no criterion: judge this change, and name its part in a `covers:`")
    return 0


def progress_file(root):
    """The sweep's progress file for the checkout ROOT, emptied, in the main checkout's data folder; None outside a repository, or when that folder cannot be written,
    which leaves stderr alone to show progress."""
    folder = data_folder.folder("criteria-progress")
    if not folder:
        return None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        log = folder / f"{pathlib.Path(root).name}.log"
        log.write_text("")
        return log
    except OSError:
        return None


KEPT_FOLDERS = ("teamwork-passes", "teamwork-live", "teamwork-clone-sweeps")
KEPT_DAYS = 14  # a kept pass, transcript or sweep result older than this is of a tree long since changed


def prune_kept(root):
    """Remove each file of the folders the runs keep in the git common dir that was written more than KEPT_DAYS ago, since every run adds to them and none
    else removes; a file another run removes first, or one the run may not remove, is left."""
    common = git_output("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)
    oldest = time.time() - KEPT_DAYS * 86400
    for name in KEPT_FOLDERS if common else ():
        for path in pathlib.Path(common, name).rglob("*"):
            try:
                if path.is_file() and path.stat().st_mtime < oldest:
                    path.unlink()
            except OSError:
                pass


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = usage_parser.parser(__doc__)
    parser.add_argument("--timeout", type=int, default=900)  # kept --timeout as a seam: the timeout replays stop a check in seconds
    parser.add_argument("--run-timeout", type=int, default=7200)  # kept --run-timeout as a seam: the timeout replays stop a run in seconds
    parser.add_argument("--base", action="store_true")
    parser.add_argument("--hunks", action="store_true")
    parser.add_argument("--each", action="store_true")
    parser.add_argument("--jobs", type=int)  # kept --jobs as a seam: the hunk replays fix the job count
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--ref")
    parser.add_argument("--since")
    parser.add_argument("--pass", dest="samples", action="append", default=[], metavar="N=FILE")
    parser.add_argument("task")
    options = parser.parse_args(data_folder.enter(args, __doc__))
    global call_limit, run_limit
    call_limit, run_limit = options.timeout, options.run_timeout
    file = pathlib.Path(options.task)
    task = {"body": read_file(file), "comments": []} if file.is_file() else read_task(options.task)
    root = git_output("rev-parse", "--show-toplevel") or "."
    # an option the chosen mode never reads would run another mode than the one typed, so each is refused outside its mode
    refused = (["base", "hunks", "each", "jobs", "ref", "since", "fresh"] if options.samples else
               ["hunks", "since", "each", "jobs"] if options.base else
               [] if options.hunks else
               ["each", "jobs", "ref", "fresh"] if options.since else ["each", "jobs", "ref"])
    wrong = [name for name in refused if getattr(options, name) != parser.get_default(name)]
    if wrong:
        mode = "--pass" if options.samples else "--base" if options.base else "--since" if options.since else "a run at the head"
        usage_parser.refuse(__doc__, f"run-criteria.py: --{wrong[0].replace('_', '-')}: {mode} never reads it")
    prune_kept(root)
    sweep_stale()
    for number in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(number) != signal.SIG_IGN:  # a run under `nohup` keeps ignoring the hangup
            signal.signal(number, end_on_signal)
    if options.samples:
        return run_with_samples(options, task, root)
    if options.jobs is not None and options.jobs < 1:
        usage_parser.refuse(__doc__, f"run-criteria.py: --jobs {options.jobs}: pass 1 or more")
    if options.since and not options.hunks:
        return run_since(options, task, root)
    if options.hunks:
        global progress_log  # the file a sweep's progress lines also go to, since a pipe after the run holds stderr until it ends
        progress_log = progress_file(root)
        return run_per_hunk(options, task, root, Live(root, task))
    if options.base:
        return run_against_base(options, task, root, Live(root, task))
    return run_at_head(options, task, root, Live(root, task))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
