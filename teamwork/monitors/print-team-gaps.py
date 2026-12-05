#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print one line per action the team session's board and sessions call for, each once, polling until killed, or until `--polls` polls when given.

usage: print-team-gaps.py [--polls <n>]
It takes the session's role from herdr and watches only while a worker lives for a manager, always for a worker, never for another session; it reads the board when a team session signals a change or 15 minutes pass, and polls every TEAMWORK_MONITOR_POLL seconds.
A manager at the repository root gets the lines of every folder's tasks.
A manager's team run that used no CPU for TEAMWORK_STUCK_SECONDS (900) prints a `stuck` line, a stdio MCP server or a hook of its `claude` being no run, and a `run-criteria.py` run past TEAMWORK_SLOW_SECONDS (3600) a `slow` line.
A worker every task of which holds a question to the owner open for TEAMWORK_CLOSE_WAIT_SECONDS (3600) gets a `close` line.
A manager gets a `rebalance` line for a worker that holds 3 or more of its project's tasks each waiting on a task, and for a task of its project that waits on another only for a file both change.
A failed host or board read changes nothing and prints nothing; an unexpected error prints one `error heartbeat:` line per message and the next poll goes on.
A manager's last feed read and the reports it fed are kept in the repository's `.teamwork/heartbeat/`, so a report posted while no heartbeat ran is fed once at the next start.
A worker or sentinel gets one `manager gone` line once no manager lives in its workspace.
A worker's `changed` line names the records another session added to a task it holds, with the `use-board.py read <task> --since <k>` that reads only them; a decision, question or note
prints at once, while a report or event waits up to TEAMWORK_BATCH_SECONDS (300) so the changes inside that time share one line, as `lib/change_wakes.py`'s BATCHED says.
When a file of its own code changes, such as by a merge pulled into the checkout, it runs the new code in its own process with the same arguments, once that code loads, so its output stays the session's monitor."""
import json
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import board  # noqa: E402
import data_folder  # noqa: E402
import iso_time  # noqa: E402
import landing  # noqa: E402
import record_types  # noqa: E402
import session  # noqa: E402
import team_gaps  # noqa: E402
import team_names  # noqa: E402
import team_signal  # noqa: E402
import usage_parser  # noqa: E402

POLL = float(os.environ.get("TEAMWORK_MONITOR_POLL", 60))  # the sessions are read each poll, which costs no board read
REFRESH = 900  # a change made outside the team, such as the owner's comment on the web, sends no signal
SKEW = 5  # seconds the board's clock may differ from ours
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")  # the form iso_time.stamp writes
SCRIPT = pathlib.Path(__file__).resolve()


def code_stamp():
    """The change time of this script and of each module of the plugin's lib, which a module imported late may come from; None while a pull removes one."""
    try:
        return {path: path.stat().st_mtime_ns for path in [SCRIPT, *sorted((SCRIPT.parents[1] / "lib").glob("*.py"))]}
    except OSError:
        return None


def run_new_code(stamp):
    """Replace this process by its changed code, keeping the pid and the output the session reads, since a plugin monitor that ends, even to load new code, is never started again; code that fails to load, such as one caught mid-pull or a script moved away, is left until a later poll."""
    loads = [sys.executable, "-c", "import runpy, sys; runpy.run_path(sys.argv[1], run_name='load')", str(SCRIPT)]  # runs every import but not main, exiting 0 only when all load, and 1 for a script moved away
    if code_stamp() != stamp and subprocess.run(loads, capture_output=True).returncode == 0:
        os.execv(sys.executable, [sys.executable, str(SCRIPT), *sys.argv[1:]])


def fed_file(me):
    """The file holding what a manager's heartbeat last fed, in the repository's state; a TypeError outside a repository, which has none."""
    return data_folder.folder("heartbeat") / f"{me['name']}.json"


def fed(me):
    """(the ISO time an earlier process last read the feed from, the urls it fed), kept so a new process feeds each report once; (None, set()) when none was kept
    or the file holds no time in the stamp's form or no list of urls."""
    try:
        kept = json.loads(fed_file(me).read_text())
        since, urls = kept.get("since"), kept.get("fed", [])
        # the board compares stamps as strings, so a time in another form, even one that parses, would sort wrong
        if not STAMP.fullmatch(since) or not isinstance(urls, list) or not all(isinstance(url, str) for url in urls):
            raise ValueError("no time in the stamp's form, or no list of urls")
        return since, set(urls)
    except Exception:  # none kept yet, outside a repository, or a file damaged in any way, which only costs a repeat
        return None, set()


def keep_fed(me, since, urls):
    path = fed_file(me)
    try:  # reached only after a board read, so in a repository
        path.parent.mkdir(parents=True, exist_ok=True)
        spare = path.with_name(f"{path.name}.{os.getpid()}")
        spare.write_text(json.dumps({"since": since, "fed": list(urls)}))
        os.replace(spare, path)
    except OSError:  # a heartbeat that cannot keep what it fed still feeds this process's reads
        pass


def read(manager, me, since):
    return team_gaps.manager_read(me, since=since) if manager else team_gaps.worker_read(me)


def report(errors, e):
    """Prints E as one `error heartbeat:` line, once per message in ERRORS, since a monitor that exits is never started again, so a fault the code did not foresee
    is one line and the next poll runs; None, the lines of the failed poll, which keeps what was shown."""
    message = f"error heartbeat: {type(e).__name__}: {e}"
    if message not in errors:
        errors.add(message)
        print(message, flush=True)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args and not (args[0] == "--polls" and len(args) == 2 and args[1].isascii() and args[1].isdigit() and int(args[1]) > 0):
        flags = [argument for argument in args[1:] if argument.startswith("--")]
        value = "".join(f" {argument or repr(argument)}" for argument in args[1:])
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, known=("--polls",)) if args[0] != "--polls" else usage_parser.misfit(flags) if flags
                                 else usage_parser.misfit(args[2:]) if len(args) > 2 else f"--polls{value}: wants a number of 1 or more")
    polls = int(args[1]) if args else None  # a replay waits for the exit, where a sleep would only guess when the lines are out
    shown = set()
    waiting = set()  # a worker's tasks waiting on a task, so a restart reports no wait that ended long ago
    read_of = {}  # what a worker last read of each task it holds, so only a change prints
    fed_urls = set()  # the urls of the reports a manager was already fed
    readings = {}  # each team run's last CPU reading and since when it held, so a run that stops using CPU is seen
    data, read_at, signal = None, 0.0, team_signal.stamp()  # what the board last gave, when, and the signal file's change then
    awake = False  # whether the last poll watched, so the poll the team empties in still reads once
    gone = False  # whether the manager-gone line is out, so it prints again only after a manager came back
    errors = set()  # the messages of the errors already printed, so a lasting fault prints once
    stamp = code_stamp()
    while polls is None or polls > 0:
        polls = polls and polls - 1
        run_new_code(stamp)
        try:
            listed, me = session.own()
            hosted = session.live_names() is not None  # herdr gave no list: a team that looks empty may not be, so nothing changes until it answers
            went, watching = team_gaps.manager_gone(me, listed), team_names.watching(me, listed)
        except Exception as e:  # nor while the sessions cannot be read
            report(errors, e)
            hosted = False
        if not hosted:
            time.sleep(POLL)
            continue
        if went != gone:
            gone = not gone
            if gone:
                print(team_gaps.MANAGER_GONE, flush=True)
        manager = team_names.role(me.get("name")) == "manager"
        if not watching and not (awake and manager):
            # a plugin monitor that exits is never started again, so a team with no worker is waited out here; the next worker's first read shows every open gap
            shown, waiting, read_of, fed_urls, data, read_at, awake = set(), set(), {}, set(), None, 0.0, False
            time.sleep(POLL if polls != 0 else 0)
            continue
        # the last worker may have posted a report just before it left, which only this one more read feeds
        awake = watching
        try:
            # the board is read when a team session signals a change or REFRESH has passed, and in full only when it first asks cheaply and something changed
            if data is None or team_signal.stamp() != signal or time.time() - read_at >= REFRESH:
                now, seen = time.time(), team_signal.stamp()  # both taken before the read, so a touch during it still differs
                since = iso_time.stamp(read_at - SKEW)
                if not read_at:  # a new process feeds from an earlier one's last read, so a report posted while none ran is fed once
                    since, kept = fed(me)
                    fed_urls |= kept
                checks = {board.changed_since, landing.changed_since}
                if data is None or any(check(since) for check in checks):
                    data = read(manager, me, since)
                if data is not None:  # a failed read keeps the last good time, so the next read still feeds what came after it
                    read_at, signal = now, seen
            if data is None:
                lines = None
            elif manager:
                lines = team_gaps.manager_actions(me, listed, data, fed_urls, readings, shown)
                keep_fed(me, iso_time.stamp(read_at - SKEW), fed_urls)
            else:
                lines = team_gaps.worker_actions(me, waiting, read_of, data, shown)
        except record_types.OldRecord as old:
            # a monitor that exits is never started again, so a board not yet converted is one line until it is
            data, lines = None, [old.message]
        except Exception as e:
            lines = report(errors, e)
        for line in lines or []:  # a failed read (None) keeps what was shown, so the next poll repeats nothing
            if line not in shown:
                print(line, flush=True)
        shown = shown if lines is None else set(lines)
        time.sleep(POLL if polls != 0 else 0)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
