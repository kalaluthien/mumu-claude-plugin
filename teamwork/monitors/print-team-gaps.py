#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print one line per action the team session's board and sessions call for, each once, polling until its session is gone or `--polls` polls pass.

usage: print-team-gaps.py [--polls <n>]

It takes the session's role from herdr and watches while a worker lives, or one that held a task is gone, for a manager, always for a worker, never for another session; it reads the board when
a team session signals a change or 15 minutes pass, and polls every TEAMWORK_MONITOR_POLL seconds. A manager at the repository root gets every folder's lines.
A worker whose merge waits behind one it conflicts with gets a `rebase` line at the next poll.
Limits, each `TEAMWORK_<NAME>_SECONDS`: a team run with no CPU for STUCK ({stuck}) prints `stuck`, a `run-criteria.py` run past SLOW ({slow}) `slow`, a worker's turn at a shared
resource past TURN ({turn}) `overlong`, a worker
whose every task waits on the owner for CLOSE_WAIT ({close_wait}) `close`, one with no look at its work for MIDWAY ({midway})
`midway`, though not while its background work runs, and a report or event waits up to BATCH ({batch}) so changes inside it share one `changed` line.
One `rebalance` line at most names a worker that worked most of its last hours and holds tasks it has not begun, and one with time, both by their transcripts, read every 15 minutes;
one per set names the changes with no verdict and the tasks not begun that one worker has on the same code file, again only when one more joins.
One `upkeep` line at most names, at a look each LOOK ({look}), the larger of redo and the line when it took `policy.LOOK`'s share of the team's last hours, again only when it grew; and one names
the open tasks that cover a same file once `policy.JOIN` were filed within an hour.
A manager gets one `machine short` line, with a second that names who uses most, when the load, the memory, the disk, the processes or the battery runs short, again only when it is shorter;
`use-session.py machine` prints the whole reading.
Near the end of the week's usage a worker gets one `near` line; at the owner's bound it gets `full`, as its manager does, who then gets no line that asks for work until it may go on; each gets `go on`
once the week no longer stands there, or that came near was reset, a manager with no team left too. A manager's heartbeat has Claude Code read the week anew, and prints `unread` when that fails; an unread week stops nothing.
When its own code changes it goes on by the new code from its next poll, as the same process; code that does not load leaves it on the old.
A failed host or board read prints nothing and keeps what was shown; an unexpected error prints one `error heartbeat:` line per message and polling goes on.
The lines say what each gap is and the act that closes it; confirm a line before a costly act, since a read may lag a write."""
import dataclasses
import os
import pathlib
import pickle
import subprocess
import sys
import tempfile
import time

SCRIPT = pathlib.Path(__file__).resolve()
LIB = SCRIPT.parents[1] / "lib"


def code_stamp():
    """The change time of this script and of each module of the plugin's lib; None while a pull removes one."""
    try:
        return {path: path.stat().st_mtime_ns for path in (SCRIPT, *LIB.glob("*.py"))}
    except OSError:
        return None


STARTED = code_stamp()  # taken before the imports, so a change during them still differs
sys.path.insert(0, str(LIB))
import agent  # noqa: E402
import board  # noqa: E402
import forecast  # noqa: E402
import landing  # noqa: E402
import machine  # noqa: E402
import model  # noqa: E402
import policy  # noqa: E402
import rules  # noqa: E402
import seats  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402
import turns  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(**policy.LIMITS)
POLL = float(os.environ.get("TEAMWORK_MONITOR_POLL", 60))  # the sessions are read each poll, which costs no board read
REFRESH = 900  # a change made outside the team sends no signal
# kept TEAMWORK_MONITOR_HOURS as a seam: a replay reads the shares at every poll
HOURS_REFRESH = float(os.environ.get("TEAMWORK_MONITOR_HOURS", 900))  # a read of every worker's transcript takes seconds
SKEW = 5  # seconds the board's clock may differ from ours

MANAGER_GONE = ("manager gone: no manager lives in your workspace, so no one reads your reports or answers your asks; finish the step at hand, "
                "then tell the owner in your tab, whom `use-session.py restore` tells how to bring it back, and wait for the next manager")

# names the open file that hands what this process kept to its new code
KEPT = "TEAMWORK_MONITOR_KEPT"


def run_new_code(polls, kept):
    """Replace this process by its changed code, handing it KEPT, values by name: a session never starts its monitor again, and a second one beside this would print each line twice.
    Code that fails to load, or changes while it loads, such as a pull half done, is left for a later poll."""
    if (stamp := code_stamp()) == STARTED:
        return
    # runs every import but not main; `-P` keeps the project's own files, such as a `random.py`, off the path, as they are off this process's
    loads = [sys.executable, "-P", "-c", "import runpy, sys; runpy.run_path(sys.argv[1], run_name='load')", str(SCRIPT)]
    if subprocess.run(loads, capture_output=True).returncode or code_stamp() != stamp:
        return
    with tempfile.TemporaryFile() as file:
        pickle.dump(kept, file)
        file.seek(0)
        os.set_inheritable(file.fileno(), True)
        os.execve(sys.executable, [sys.executable, str(SCRIPT), *(["--polls", str(polls)] if polls else [])], {**os.environ, KEPT: str(file.fileno())})


def handed():
    """What the process before this one kept, by name, its memory cut to the fields this code knows; empty for a first start."""
    if not (number := os.environ.get(KEPT)):
        return {}
    with open(int(number), "rb") as file:
        kept = pickle.load(file)
    if "memory" in kept:
        known = {field.name for field in dataclasses.fields(rules.Memory)}
        kept["memory"] = rules.Memory(**{name: value for name, value in kept["memory"].items() if name in known})
    return kept


def main(options):
    polls, limits, errors = options.polls, shell.limits(), set()
    shown, fresh = set(), True  # what the last poll printed, and whether the kept state starts over
    alone, alone_at, alone_signal = None, 0.0, 0  # the tasks a manager with no live worker reads, to tell a finished team from a lost one
    gone = False  # whether the manager-gone line is out, so it prints again only after a manager came back

    def report(e):  # a monitor that exits is never started again, so an unforeseen fault is one line and the next poll runs
        message = f"error heartbeat: {type(e).__name__}: {e}"
        if message not in errors:
            errors.add(message)
            print(message, flush=True)
    before, renewal, told, short = {}, forecast.Renewal(), forecast.Told(), machine.Told()
    try:
        before = handed()
        errors, shown, gone = (before.get(name, value) for name, value in (("errors", errors), ("shown", shown), ("gone", gone)))
        told = forecast.Told(**before.get("told", {}))
        short = machine.Told(**before.get("short", {}))
    except Exception as e:
        report(e)
    try:
        claude = agent.nearest()[0]  # a killed session ends no monitor of its own
    except Exception as e:
        report(e)
        claude = None
    while (polls is None or polls > 0) and (claude is None or shell.alive(claude)):
        try:
            if not before:  # what was handed is taken up first, so a second change right after the first loses none of it
                run_new_code(polls, {"errors": errors, "shown": shown, "gone": gone, "told": vars(told), "short": vars(short), **({} if fresh else {"memory": vars(memory), "read_at": read_at, "looked": looked, "awake": awake})})
        except Exception as e:
            report(e)
        polls = polls and polls - 1
        if fresh:  # a team with no worker is waited out here; the next worker's first read shows every open gap
            memory, hours, hours_at, data, read_at, signal, awake, fresh = rules.Memory(), {}, 0.0, None, 0.0, 0, False, False
            looked = time.time() // limits["look"]  # a look comes at set hours of the clock, so a heartbeat started again moves none
            memory, read_at, looked, awake = (before.get(name, value) for name, value in (("memory", memory), ("read_at", read_at), ("looked", looked), ("awake", awake)))
            before = {}
        try:
            listed, me = session.own()
            hosted = session.live_names() is not None  # herdr gave no list: a team that looks empty may not be
        except Exception as e:
            report(e)
            hosted = False
        if hosted:
            if rules.manager_gone(me, listed) != gone and (gone := not gone):
                print(MANAGER_GONE, flush=True)
            manager = model.role_of(me.get("name")) == model.Role.MANAGER
            watching = rules.watching(me, listed)
            if manager and not watching:
                try:
                    if alone is None or shell.signal_stamp() != alone_signal or time.time() - alone_at >= REFRESH:
                        alone_signal, alone_at = shell.signal_stamp(), time.time()
                        alone = board.open_tasks(board.scope_of(me)) or []
                    watching = bool(seats.lost(alone, listed, shell.main_checkout()))
                except Exception as e:
                    report(e)
            if not watching and not (awake and manager):  # the poll the team empties in still reads once, for a report posted just before
                shown, fresh = set(), True
                week, now = forecast.kept_week(), time.time()
                if manager and told.resets:  # away from a week's end nobody waits on the reading of a manager with no team
                    renewal.poll(week, now)
                for line in forecast.alone(week, now, told) if manager else []:
                    print(line, flush=True)
            else:
                awake = watching
                lines = None
                try:
                    if data is None or shell.signal_stamp() != signal or time.time() - read_at >= REFRESH:
                        now, seen = time.time(), shell.signal_stamp()  # taken before the read, so a write during it still differs
                        since = shell.stamp(read_at - SKEW) if read_at else None  # a first read feeds nothing old
                        if data is None or board.changed_since(since) or landing.changed_since(since):
                            data = board.heartbeat_read(me, manager, since if manager else shell.stamp(now - limits["midway"])) or data
                            read_at, signal = (now, seen) if data is not None else (read_at, signal)
                    if data is not None and manager:
                        readings = machine.renew(time.time(), me["name"], session.teams(listed), rules.tasks_at_hand(data))
                        machine.measure_when_due(time.time(), sorted({row["repository"] for row in turns.logged(time.time() - 86400) if row.get("repository")}))
                        if time.time() - hours_at >= HOURS_REFRESH:
                            hours, hours_at = session.hours_spent(listed, rules.members(me, listed), policy.UNEVEN["hours"]), time.time()
                        live = {**session.team_live(me, listed, data["scoped"], data["feed"]), "hours": hours, "committed": landing.committed, "lost": seats.lost(data["everything"], listed, shell.main_checkout())}
                        if time.time() // limits["look"] != looked:
                            looked, names = time.time() // limits["look"], rules.members(me, listed)
                            spent = session.hours_spent(listed, names, policy.LOOK["hours"], rules.redone(landing.records(skip=True) or [], names, time.time()))
                            live |= {"losses": rules.losses(spent, turns.logged(time.time() - policy.LOOK["hours"] * 3600), turns.repository()), "machine": machine.state(readings[-1], readings[:-1])}
                        lines = rules.manager_gaps(me, listed, data, live, time.monotonic(), time.time(), limits, memory)
                        lines += filter(None, [machine.alert(readings, short, machine.sizes())])
                    elif data is not None:
                        lines = rules.worker_gaps(me, data, time.monotonic(), time.time(), limits, memory)
                        # read at each poll, since a merge that joins the queue changes no record
                        lines += landing.clash_lines(me["name"])
                        look = rules.midway_line(me, data, time.time(), memory.told, limits)
                        if look and not agent.background((me.get("agent_session") or {}).get("value")):
                            memory.told = time.time()
                            lines.append(look)
                    if lines is not None:
                        week, now = forecast.kept_week(), time.time()
                        if manager:  # one asks for the team, and each worker reads what it brought
                            renewal.poll(week, now)
                        lines = forecast.bounded(lines, manager, week, now, told, renewal.failed)
                except Exception as e:
                    report(e)
                for line in lines or []:  # a failed read (None) keeps what was shown, so the next poll repeats nothing
                    if line not in shown:
                        print(line, flush=True)
                shown = shown if lines is None else set(lines)
        time.sleep(POLL if polls != 0 else 0)
    return 0


def count(text):
    if not (text.isascii() and text.isdigit() and int(text) > 0):
        raise ValueError("wants a number of 1 or more")
    return int(text)


if __name__ == "__main__":
    shell.command(__doc__, {None: (main, "--polls=")}, types={"polls": count})
