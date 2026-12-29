#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the signals that carry one session's change to the others it touches, on a scratch repository with a git board and the fake herdr, a real heartbeat run
as each worker, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS team signals` or `FAIL team signals`; exit 1 on any failure:
- `parent`: a decision on a root prints at once one `changed` line to each worker holding an open part, one line though it holds two, naming the record, its author, what it
  supersedes and the `read --since`; a part's part hears it too; a worker under another root, the worker that wrote it, a decision older than the heartbeat and a record
  that only sets holders print nothing; then the parent handed to a worker below it is named to it once (`taken`), and a later decision there prints its one line as a held task's (`held-parent`), and
  a decision that takes it back is shown as a parent's again (`dropped`), as is each later decision, alone, and no other record, and a second taking back is told too (`dropped-again`);
- `again`: a closed task its worker named itself on, reopened and decided on between two reads, shows that decision, and the worker's own `hold` shows nothing;
  a task given to it and decided on between two reads shows both (`given`);
- `heard`: one `comment` on two tasks, one of them named twice, reaches the holders of those two alone (`finding`); one `decide --every-root` reaches the holder of every
  open part under the manager's folder, a parked root's too, and writes on no root of another folder (`every-root`); neither names anyone to message while each heartbeat runs (`heard`);
- `unheard`: with no heartbeat running, a write names each live holder it concerns, for a decision those below and the one it takes the task from, never the writer, though
  another process of that session runs; a call with a missing task among several, one holder or one superseded record for several, `--every-root` by a worker, or no task posts
  nothing (`refused`); a task named twice gets one record (`twice`), and a closed one names nobody (`closed`). `above` runs both `parent` and `again`, `several` both `heard` and `unheard`;
- `uneven`: with the shares measured on 2026-12-23 a manager's heartbeat prints one `rebalance` line, naming the worker that mostly worked, its tasks with no start, each with its
  recorded tier, and the freest worker;
  a task begun by its holder's report or question or by a change, one sharing a file with a begun one, a waiting one, one its manager asks about and one with an open part are not
  named (`uneven-tasks`), one on which another worker reported, or its holder only looked midway, is,
  nor a worker with a task of its own to begin or live for minutes; other shares, and another worker freer than the last, print nothing more, and a task begun
  prints it again without that one (`uneven-again`); an even team, a team with no task to move and one whose every free worker has a task to begin get no line (`uneven-none`);
- `begun`: that line leaves out a task cited by a commit on its holder's second branch, and names one cited only on another worker's branch or on the base, and the first once another worker holds it
  (`begun-branch`); it leaves out a task that shares a file with one a commit began, though that one waits (`begun-shared`), and later polls read no commit again (`begun-reads`); with each cited on a branch of its holder there is no line (`begun-all`);
- `hours`: `use-session.py hours <n>` prints each live worker's shares: a turn, one ended by an interrupt or by its Stop hooks, background work that ran after it until its notice, a pause, and a worker with no
  transcript; a `/compact`, a `!` command, a notice no reply answers, a subagent's record, a usage-limit error with no turn's end and a heartbeat the Monitor
  tool runs leave a pause a pause, a first reply that takes minutes counts from its message, a record stamped before the last counts
  nothing twice, and a last line cut inside a character is passed over; without <n> it takes 4 hours, and 0 is refused;
- `base`: once `main` moves, a worker whose branch conflicts with it prints one `rebase` line, by its branch before it filed a change and by the change after; a worker whose
  branch merges cleanly but for a plugin's `version`, which a merge settles, and one whose work landed by a squash, kept here or on GitHub alone, print none; a branch that changes a version alone, which the merge refuses, names that manifest; from their own worktrees the first
  prints the same line, and the landed one prints one once new work on it conflicts (`base-inside`);
- `order`: the manager prints one `order` line for a task others wait on whose worker is on a task they do not wait on, or that nobody holds, again only when one more
  waits, and none for a task that waits on both, for a follow-up the worker files meanwhile, while the worker asks about the task it was on last, once the worker is on it, or for a parked one;
- `settled`: the manager's decision that gave the task to its worker keeps the `order` line silent, whoever comes to wait later, as do its `hold`, the owner's word a
  worker recorded and one on the parent (`settled-hold`, `settled-owner`, `settled-parent`), and a part the worker files and holds itself changes neither task's gift (`settled-part`, `settled-split`); a worker's own decision, one that gives both tasks in one second, one older than what
  gave the task it is on, or than what gave a second holder its own, does not (`settled-worker`, `settled-both`, `settled-older`, `settled-two`), nor one on a part since released (`settled-released`); a report on an open task reads as a step, and the one that closes it goes to the owner (`step`);
- `leader`: the task most others wait on is named by one `rebalance` line once more than a queue waits, a parked waiter uncounted, and not again for one more
  waiter or another task that as many wait on; a worker's queue is named once though the team grows (`queue-once`);
- `reexec`: a manager's running heartbeat whose `lib/` changes prints its next line by the new code, as the same process, repeats no line and loses no report posted meanwhile;
  a file that does not load leaves it on the old code, still printing (`reexec-broken`); a project's own `random.py` stops no change; a worker's, whose script alone changes, says no second time
  that its manager is gone and ends after its polls (`reexec-worker`); a manager's with no team to watch changes too, also after a hand-over it could not read (`reexec-alone`), and one whose team empties meanwhile still tells the last report and takes the look then due, though a second change lands while the first starts (`reexec-last`);
- `fold`: a manager's heartbeat prints one `rebalance` line for two changes of one worker on the same code file, again only when a task that covers it and is not begun joins them, not when that task
  becomes a change, and none for a change with a verdict, a `fix` too, nor for changes that share a fixture and a manifest alone or a file of a change they stand on; `file` names the open tasks already on a code file its criteria cover, but for one whose change has a verdict (`fold-file`).

usage: replay-team-signals.py [--case <name>]"""
import contextlib
import datetime
import json
import os
import pathlib
import shutil
import signal
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_LANDING = ROOT / "skills" / "kick-off" / "scripts" / "use-landing.py"
USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
USE_LANDING, USE_SESSION = USE_BOARD.with_name("use-landing.py"), USE_BOARD.with_name("use-session.py")
POLLS = 2000  # far more than the cases take, so each monitor still polls when a case ends
WAIT = 120  # seconds a line may take on a loaded machine, so a signal that never comes fails its case
WORKERS = ("a-worker", "b-worker", "deep-worker", "far-worker")


class Team:
    """A manager and WORKERS on one board: `a-worker` holds two parts of a root, `b-worker` one, `deep-worker` a part of a part, `far-worker` a part of another root."""

    def __init__(self, work):
        self.work = work
        self.panes = {name: f"w1:p{at}" for at, name in enumerate(("w-manager", *WORKERS), 1)}
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent(name, at, "working", agent_session={"value": f"{work.name}-{name}"}) for at, name in enumerate(self.panes, 1)])
        for folder in "wy":  # `w` is the manager's own, as its name says
            (self.sandbox.repository / folder).mkdir()
        self.root, self.other = self.file("Carry a change to the team"), self.file("Carry nothing to the others")
        self.first = self.file("Build the first part", self.root, "a-worker")
        self.second = self.file("Build the second part", self.root, "a-worker")
        middle = self.file("Build the third part", self.root, "b-worker")
        self.deep = self.file("Build a part of the third part", middle, "deep-worker")
        self.far = self.file("Build a part of the other root", self.other, "far-worker")

    def run(self, name, *argv):
        return self.sandbox.python(USE_BOARD, *argv, pane=self.panes[name])

    def use(self, name, *argv):
        done = self.run(name, *argv)
        if done.returncode:
            sys.exit(f"replay-team-signals: use-board.py {argv[0]}: {done.stderr.strip()}")
        return done.stdout.strip().splitlines()[0]

    def file(self, title, parent=None, holder=None, scope="w"):
        return self.sandbox.task(title, *(("--parent", parent) if parent else ("--scope", scope)), holders=holder, body="Carry the change.\n", pane=self.panes["w-manager"])

    @contextlib.contextmanager
    def heartbeats(self, label, **variables):
        with contextlib.ExitStack() as stack:
            live = {name: stack.enter_context(self.sandbox.monitor(self.panes[name], POLLS, self.work / f"{label}-{name}.log", CLAUDE_CODE_SESSION_ID=f"{self.work.name}-{name}", **variables)) for name in WORKERS}
            for monitor in live.values():
                monitor.until(lambda: monitor.lists() >= 4)
            yield live


def comment_number(url):
    return url.rsplit("-", 1)[-1]


def lines_of(live, kind="changed "):
    return {name: [line for line in monitor.text().splitlines() if line.startswith(kind)] for name, monitor in live.items()}


def settled(live, done=None, kind="changed "):
    """The lines of KIND of each heartbeat once DONE, when given, holds for them or WAIT seconds passed, and five polls more, in which a stray line would show."""
    end = time.monotonic() + WAIT
    next(iter(live.values())).until(lambda: done is None or done(lines_of(live, kind)) or time.monotonic() > end)
    for monitor in live.values():
        monitor.polls(5)
    return lines_of(live, kind)


def parent_case(team, cases):
    before = team.use("w-manager", "decide", team.root, "--decision", "use the narrow interface")
    with team.heartbeats("parent") as live:
        team.use("w-manager", "hold", team.root, "--holders", "w-manager")
        quiet = settled(live)
        url = team.use("w-manager", "decide", team.root, "--decision", "use the wide interface", "--supersedes", before)
        named = settled(live, lambda seen: all(seen[name] for name in WORKERS[:3]))
        own = team.use("a-worker", "decide", team.root, "--decision", "resume the light runs")
        after = settled(live, lambda seen: all(len(seen[name]) > 1 for name in WORKERS[1:3]))
        held = team.use("w-manager", "hold", team.root, "--holders", "b-worker")
        taken = settled(live, lambda seen: len(seen["b-worker"]) > 2)["b-worker"][2:]
        team.use("w-manager", "decide", team.root, "--decision", "narrow the runs again")
        once = settled(live, lambda seen: len(seen["b-worker"]) > 3 and len(seen["deep-worker"]) > 2)["b-worker"][3:]
        team.use("w-manager", "decide", team.root, "--decision", "the manager takes the root back", "--holders", "w-manager")
        back = settled(live, lambda seen: len(seen["b-worker"]) > 5)["b-worker"][4:]
        team.use("w-manager", "comment", team.root, "--reported", "a note that binds nobody")
        noted = settled(live)["b-worker"][6:]
        team.use("w-manager", "decide", team.root, "--decision", "widen the runs again")
        wider = settled(live, lambda seen: len(seen["b-worker"]) > 6)["b-worker"][6:]
        team.use("w-manager", "hold", team.root, "--holders", "b-worker")
        settled(live, lambda seen: len(seen["b-worker"]) > 7)
        team.use("w-manager", "hold", team.root, "--holders", "w-manager")
        gone = settled(live, lambda seen: len(seen["b-worker"]) > 8)["b-worker"][8:]
    cases.step("dropped", len(back) == 2 and "it no longer names you" in back[0] and "a parent of your" in back[1] and "the manager takes the root back" in back[1] and "narrow the runs again" not in back[1], back)
    cases.step("dropped-again", not noted and len(wider) == 1 and "widen the runs again" in wider[0] and "takes the root back" not in wider[0]
               and len(gone) == 1 and "it no longer names you" in gone[0], f"{noted}; {wider}; {gone}")
    cases.step("taken", len(taken) == 1 and f"(`holders` by comment-{comment_number(held)}): it now names you" in taken[0], taken)
    cases.step("held-parent", len(once) == 1 and "narrow the runs again" in once[0] and "a parent of your" not in once[0], once)
    told = [named[name][0] if len(named[name]) == 1 else "" for name in WORKERS[:3]]
    cases.step("parent", not any(quiet.values())
               and all(f"(comment-{comment_number(url)})" in line and "w-manager" in line and "use the wide interface" in line
                       and f"read {team.root} --since {int(comment_number(url)) - 1}`" in line and f"supersedes comment-{comment_number(before)} of #{team.root}" in line for line in told)
               and not named["far-worker"] and len(after["a-worker"]) == 1 and not after["far-worker"]
               and all(len(after[name]) == 2 and f"(comment-{comment_number(own)})" in after[name][1] for name in WORKERS[1:3]),
               f"after a hold: {quiet}; after the decision {url}: {named}; after a-worker's own: {after}")


def heard_case(team, cases):
    """A finding on two tasks of two holders, then a pause on every root of the manager's folder, one of them parked."""
    far = team.far
    team.file("Carry the work of another folder", scope="y")
    owner, words = team.sandbox.decider("owner", "hold the other work", manager="w-manager")
    team.sandbox.python(USE_BOARD, "decide", team.other, "--decision", "hold the other work", "--holders", "owner", *words, pane="w1:p1", **owner)
    with team.heartbeats("heard", TEAMWORK_BATCH_SECONDS=0) as live:
        found = team.run("w-manager", "comment", team.first, far, team.first, "--reported", "the shared parser drops a comma")
        reported = settled(live, lambda seen: seen["a-worker"] and seen["far-worker"])
        paused = team.run("w-manager", "decide", "--every-root", "--decision", "pause every heavy run until morning")
        all_told = settled(live, lambda seen: all(len(seen[name]) > len(reported[name]) for name in WORKERS))
    last = {name: lines[-1] if lines else "" for name, lines in all_told.items()}
    cases.step("finding", len(found.stdout.splitlines()) == 2 and [name for name in WORKERS if reported[name]] == ["a-worker", "far-worker"]
               and all("the shared parser drops a comma" in line for name in ("a-worker", "far-worker") for line in reported[name]), f"{found}; {reported}")
    cases.step("every-root", len(paused.stdout.splitlines()) == 2 and all("pause every heavy run until morning" in line for line in last.values()), f"{paused}; {all_told}")
    cases.step("heard", "tell " not in found.stderr + paused.stderr, found.stderr + paused.stderr)


def unheard_case(team, cases):
    """The writes with no heartbeat running, beside a process of b-worker's session that only names the heartbeat's file."""
    sandbox, far = team.sandbox, team.far

    def named(done):
        return [line.split(":")[0].removeprefix("tell ") for line in done.stderr.splitlines()]
    other = sandbox.start([sys.executable, "-c", "import time; time.sleep(600)", "x/monitors/print-team-gaps.py"], team.work / "other.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-b-worker")
    try:
        silent = team.run("w-manager", "decide", team.root, "--decision", "go on with every run")
    finally:
        other.kill()
        other.wait()
    own = team.run("a-worker", "decide", team.root, "--decision", "keep the light runs")
    found = team.run("w-manager", "comment", team.root, team.first, "--reported", "the shared parser drops a comma")
    moved = team.run("w-manager", "decide", far, "--decision", "b-worker takes this over", "--holders", "b-worker")
    twice = team.run("w-manager", "decide", team.root, team.root, "--decision", "a decision that names its task twice")
    team.use("b-worker", "resolve", far, "--summary", "built")
    closed = team.run("w-manager", "comment", far, "--reported", "a note on a closed task")
    cases.step("twice", len(twice.stdout.splitlines()) == 1 and twice.returncode == 0, twice)
    cases.step("closed", closed.returncode == 0 and not named(closed), closed)
    cases.step("unheard", named(silent) == ["a-worker", "b-worker", "deep-worker"] and named(own) == ["b-worker", "deep-worker"] and named(found) == ["a-worker"]
               and named(moved) == ["b-worker", "far-worker"], f"{silent.stderr}; {own.stderr}; {found.stderr}; {moved.stderr}")
    count = len(sandbox.store("ls-tree", "-r", "--name-only", "refs/teamwork-blackboard").splitlines())
    refused = [team.run("w-manager", "comment", team.root, "999", "--reported", "a finding that names a missing task"),
               team.run("w-manager", "decide", team.root, team.other, "--decision", "one old record for both tasks", "--supersedes", own.stdout.strip()),
               team.run("w-manager", "decide", team.root, team.other, "--decision", "one answer for both tasks", "--answers", own.stdout.strip()),
               team.run("w-manager", "decide", team.root, team.other, "--decision", "one budget for both tasks", "--live-runs", "2"),
               team.run("w-manager", "decide", team.root, "999", "--decision", "a pause that names a missing task"),
               team.run("w-manager", "decide", team.root, team.other, "--decision", "one holder for both tasks", "--holders", "a-worker"),
               team.run("a-worker", "decide", "--every-root", "--decision", "a pause by a worker alone"),
               team.run("w-manager", "decide", "--decision", "a pause that names nothing here")]
    left = len(sandbox.store("ls-tree", "-r", "--name-only", "refs/teamwork-blackboard").splitlines())
    cases.step("refused", all(done.returncode for done in refused) and left == count, f"{count} files, then {left}; {refused}")


def again_case(team, cases):
    """far-worker names itself on its part and closes it; a paused heartbeat then meets the reopening and the decision after it in one read, as a slow poll does."""
    with team.heartbeats("again") as live:
        team.use("far-worker", "hold", team.far, "--holders", "far-worker")
        own = team.file("Build a part far-worker files itself", team.other)
        team.use("far-worker", "hold", own, "--holders", "far-worker")
        quiet = settled(live)["far-worker"]
        team.use("far-worker", "resolve", team.far, "--summary", "built")
        closed = settled(live)["far-worker"]
        os.killpg(live["far-worker"].process.pid, signal.SIGSTOP)
        try:
            team.use("w-manager", "reopen", team.far)
            team.use("w-manager", "decide", team.far, "--decision", "print a total too")
        finally:
            os.killpg(live["far-worker"].process.pid, signal.SIGCONT)
        reopened = settled(live, lambda seen: seen["far-worker"])["far-worker"]
        given = team.file("Build one more part", team.other)
        os.killpg(live["far-worker"].process.pid, signal.SIGSTOP)
        try:
            team.use("w-manager", "hold", given, "--holders", "far-worker")
            team.use("w-manager", "decide", given, "--decision", "keep this part small")
        finally:
            os.killpg(live["far-worker"].process.pid, signal.SIGCONT)
        both = settled(live, lambda seen: len(seen["far-worker"]) > 2)["far-worker"][1:]
    cases.step("again", not quiet and not closed and len(reopened) == 1 and "print a total too" in reopened[0], f"{quiet}; {closed}; {reopened}")
    cases.step("given", len(both) == 2 and "it now names you" in both[0] and "keep this part small" in both[1], both)


MEASURED = {"flow-worker": 74, "restart-worker": 67, "signal-worker": 39, "test-worker": 29, "cleanup-worker": 19}  # percent worked in the four hours to 12:46 on 2026-12-23


def stamp(minutes):
    """The time MINUTES ago as a transcript writes it."""
    return (datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def turn(start, end, last=None):
    """The records of a turn from START to END, minutes ago, LAST in place of the notice Claude Code writes as one ends."""
    return [{"type": "user", "timestamp": stamp(start), "message": {"content": "go on"}},
            {"type": "assistant", "timestamp": stamp(start), "message": {"content": [{"type": "text", "text": "done"}]}},
            {"timestamp": stamp(end), **(last or {"type": "system", "subtype": "turn_duration"})}]


def started(at, task, tool="Bash", key="backgroundTaskId", command="sleep 9"):
    """The records of a call of TOOL that starts TASK, which runs COMMAND, in the background."""
    return [{"type": "assistant", "timestamp": stamp(at), "message": {"content": [{"type": "tool_use", "id": f"call-{task}", "name": tool, "input": {"command": command}}]}},
            {"type": "user", "timestamp": stamp(at), "toolUseResult": {key: task}, "message": {"content": [{"type": "tool_result", "tool_use_id": f"call-{task}", "content": "started"}]}}]


class Uneven:
    """A manager and workers, each with a transcript that a share of the last hours worked fills."""

    def __init__(self, work, names):
        self.panes = {name: f"w1:p{at}" for at, name in enumerate(("w-manager", *names), 1)}
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent(name, at, "working", agent_session={"value": f"{work.name}-{name}"}) for at, name in enumerate(self.panes, 1)])
        self.work = work
        (self.sandbox.repository / "w").mkdir()

    run, use = Team.run, Team.use

    def write(self, name, records):
        folder = self.sandbox.config / "projects" / "sandbox"
        folder.mkdir(parents=True, exist_ok=True)
        (made := folder / "new").write_text("".join(json.dumps(record) + "\n" for record in records))
        made.replace(folder / f"{self.work.name}-{name}.jsonl")  # at once, since a heartbeat may read it now

    def worked(self, shares, since=240):
        for name, percent in shares.items():
            # in rounds of 20 minutes, an hour ahead of now too, so any span of hours holds the same share however late a heartbeat reads it
            self.write(name, [record for start in range(since, -60, -20) for record in turn(start, start - 20 * percent / 100)])

    def file(self, title, holder=None, body="Do it.\n", parent=None):
        return self.sandbox.task(title, *(("--parent", parent) if parent else ("--scope", "w")), holders=holder, body=body, pane=self.panes["w-manager"])

    @contextlib.contextmanager
    def heartbeat(self, label, **variables):
        with self.sandbox.monitor(self.panes["w-manager"], POLLS, self.work / f"{label}.log", CLAUDE_CODE_SESSION_ID=f"{self.work.name}-w-manager", TEAMWORK_MONITOR_HOURS=0, **variables) as live:
            yield live


def uneven_lines(live, count=0):
    """The lines about uneven work once COUNT of them are there or WAIT seconds passed, and three polls more."""
    found = lambda: [line for line in live.text().splitlines() if " hours and shows no start on " in line]
    end = time.monotonic() + WAIT
    live.until(lambda: live.lists() >= 4 and (len(found()) >= count or time.monotonic() > end))
    live.polls(3)
    return found()


def uneven_case(work, cases):
    names = [*MEASURED, "own-worker", "new-worker"]
    team = Uneven(work, names)
    shared = "Do it.\n\n## Definition of done\n\n1. [check] **It prints PASS when it runs**: `basename PASS` prints `PASS`; on base `FAIL`; covers: `lib/shared.py`\n"
    begun, first, second = team.file("Build the begun one", "flow-worker", shared), team.file("Build the first", "flow-worker"), team.file("Build the second", "flow-worker")
    sharing, asked = team.file("Build on the begun one", "flow-worker", shared), team.file("Build one its worker asks about", "flow-worker")
    changed, waits, asks, whole = (team.file(f"Build one {word}", "flow-worker") for word in ("in a change", "that waits", "that asks", "in parts"))
    part = team.file("Build a part", "restart-worker", parent=whole)
    team.use("restart-worker", "comment", part, "--reported", "half is built")
    own = team.file("Build what waits for its worker", "own-worker")
    team.use("flow-worker", "comment", begun, "--reported", "its judge starts now")
    team.use("flow-worker", "comment", first, "--reported", "task filed")
    team.use("test-worker", "comment", second, "--reported", "a finding for whoever builds it")
    team.use("flow-worker", "comment", second, "--reported", "midway: go on; it waits its turn")
    team.use("w-manager", "decide", asked, "--decision", "the first way", "--answers", team.use("flow-worker", "comment", asked, "--blocked", "which way?"))
    team.use("w-manager", "decide", second, "--decision", "a worker takes this", "--tier", "mid: lib/probe.py and its runner are named, nothing is left")
    team.use("w-manager", "comment", asks, "--blocked", "which way?")
    team.use("w-manager", "depend", waits, "--depends", begun)
    tree = work / "tree"
    team.sandbox.git("worktree", "add", "-q", "-b", "flow-worker", str(tree))
    team.sandbox.git("commit", "-q", "--allow-empty", "-m", "work", cwd=tree)
    filed = team.sandbox.python(USE_LANDING, "change", "flow-worker", f"Build it (task {changed})", replay_probe.write_text(work, "change.md", "It.\n"), "main", pane=team.panes["flow-worker"], cwd=tree)
    team.worked({**MEASURED, "own-worker": 5})
    team.worked({"new-worker": 0}, since=40)
    with team.heartbeat("uneven") as live:
        shown = uneven_lines(live, 1)
        team.worked({"flow-worker": 80, "restart-worker": 90, "test-worker": 5, "cleanup-worker": 25})
        same = uneven_lines(live)
        team.use("flow-worker", "comment", first, "--reported", "half is built")
        again = uneven_lines(live, 2)
    line = shown[0] if shown else ""
    cases.step("uneven", len(shown) == 1 and line.startswith("rebalance flow-worker worked 74% of the last 2 hours") and "while cleanup-worker worked 19%" in line
               and f"no start on #{first}, #{second} at mid, while" in line and "nothing it could begin now" in line and "as upkeep.md says" in line, shown or live.text())
    cases.step("uneven-tasks", filed.returncode == 0 and line and not any(f"no start on #{number}" in line or f", #{number}" in line for number in (begun, sharing, asked, changed, waits, asks, whole, own)), f"{filed}; {line}")
    cases.step("uneven-again", same == shown and len(again) == 2 and f"no start on #{second} at mid, while cleanup-worker worked 25%" in again[1], again)
    even = {}
    team.worked({name: 45 for name in names})
    with team.heartbeat("even") as live:
        uneven_lines(live)
        # a poll between two writes sees some workers as before and some as after, so no two neighbours here may hold a busy worker and a free one between them
        for label, shares in (("even", {name: 45 for name in names}), ("own-tasks", {**{name: 45 for name in names}, "flow-worker": 80, "own-worker": 5}), ("all-busy", {name: 80 for name in names}), ("even-again", {name: 45 for name in names}), ("all-free", {name: 10 for name in names})):
            team.worked(shares)
            even[label] = uneven_lines(live)
        team.worked({name: 45 for name in names})
        uneven_lines(live)
        team.use("flow-worker", "comment", second, "--reported", "half is built")
        uneven_lines(live)
        team.worked(MEASURED)
        even["nothing-left"] = uneven_lines(live)
    cases.step("uneven-none", not any(even.values()), even)


def begun_case(work, cases):
    team = Uneven(work, ("flow-worker", "test-worker", "cleanup-worker"))
    first, second, third = (team.file(f"Build the {word}", "flow-worker") for word in ("first", "second", "third"))
    git = team.sandbox.git
    commit = lambda tree, *numbers: git("commit", "-q", "--allow-empty", "-m", f"Build it ({', '.join(f'#{number}' for number in numbers)})", cwd=tree)
    covering = lambda file: f"Do it.\n\n## Definition of done\n\n1. [check] **It prints PASS when it runs**: `basename PASS` prints `PASS`; on base `FAIL`; covers: `{file}`\n"
    built, beside, blocked, behind = (team.file(f"Build the {word}", "flow-worker", covering(file)) for word, file in (("built", "lib/one.py"), ("beside", "lib/one.py"), ("blocked", "lib/two.py"), ("behind", "lib/two.py")))
    team.use("w-manager", "depend", blocked, "--depends", second)
    commit(team.sandbox.repository, third)  # before the branches, so each holds it
    for branch in ("flow-worker", "flow-worker-next", "cleanup-worker"):
        git("worktree", "add", "-q", "-b", branch, str(work / branch))
    commit(work / "flow-worker-next", first, built, 9999)
    git("commit", "-q", "--allow-empty", "-m", f"Build it (task {blocked})", cwd=work / "flow-worker-next")
    commit(work / "cleanup-worker", second)
    trace = work / "trace"
    reads = lambda: sum("built-in: git log" in line and "--format=%s" in line for line in trace.read_text().splitlines())
    team.worked({"flow-worker": 80, "test-worker": 45, "cleanup-worker": 5})
    with team.heartbeat("begun", GIT_TRACE=str(trace)) as live:
        shown = uneven_lines(live, 1)
        read = reads()
        team.use("w-manager", "hold", first, "--holders", "test-worker")
        team.worked({"flow-worker": 45, "test-worker": 80})
        handed = uneven_lines(live, 2)
    cases.step("begun-branch", len(shown) == 1 and f"no start on #{second}, #{third}, while cleanup-worker" in shown[0] and len(handed) == 2 and handed[1].startswith("rebalance test-worker")
               and f"no start on #{first}, while" in handed[1], handed or live.text())
    cases.step("begun-shared", shown and not any(f"#{number}" in shown[0] for number in (built, beside, blocked, behind)), shown)
    cases.step("begun-reads", read == 2, f"{read} reads")  # one that finds the commits, one that finds no more
    commit(work / "flow-worker", second, third, beside, behind)
    git("branch", "test-worker", "flow-worker-next")
    team.worked({"flow-worker": 80})
    with team.heartbeat("begun-all") as live:
        cases.step("begun-all", not (said := uneven_lines(live)), said)


def hours_case(work, cases):
    team = Uneven(work, ("turn-worker", "judge-worker", "stop-worker", "none-worker", "pause-worker", "hook-worker", "beat-worker", "limit-worker", "slow-worker"))
    team.write("turn-worker", [*turn(240, 210), *turn(120, 90), {"type": "user", "timestamp": stamp(60), "message": {"content": "<command-name>/model</command-name>"}}])
    team.write("judge-worker", [*started(120, "judge"), *turn(120, 60), {"type": "queue-operation", "operation": "enqueue", "timestamp": stamp(30),
                                "content": "<task-notification>\n<task-id>judge</task-id>\n<status>completed</status>\n<summary>done</summary>\n</task-notification>"}])
    team.write("stop-worker", turn(120, 90, {"type": "user", "message": {"content": [{"type": "text", "text": "[Request interrupted by user]"}]}}))
    side = {"type": "assistant", "isSidechain": True, "timestamp": stamp(50), "message": {"content": []}}
    user = lambda at, text, **more: {"type": "user", "timestamp": stamp(at), "message": {"content": text}, **more}
    team.write("pause-worker", [*turn(120, 90), user(80, "<bash-input>ls</bash-input>"), user(80, "<bash-stdout>a</bash-stdout>"), user(70, "This session is being continued", isCompactSummary=True), side,
                                user(40, "<task-notification>\n<task-id>a</task-id>\n<status>completed</status>\n</task-notification>")])
    team.write("hook-worker", turn(120, 90, {"type": "system", "subtype": "stop_hook_summary"}))
    team.write("beat-worker", [*started(120, "beat", "Monitor", "taskId", "/plugins/teamwork/monitors/print-team-gaps.py"), *turn(120, 90)])
    error = {"type": "assistant", "isApiErrorMessage": True, "message": {"content": [{"type": "text", "text": "You've hit your limit"}]}}
    team.write("limit-worker", turn(120, 90, error))
    team.write("slow-worker", [user(120, "go on"), *turn(100, 90)[1:], user(100, "<command-name>/cost</command-name>")])
    with open(team.sandbox.config / "projects" / "sandbox" / f"{work.name}-slow-worker.jsonl", "ab") as transcript:
        transcript.write('{"type": "user", "message": {"content": "가'.encode()[:-1])
    asked = {words: team.sandbox.python(USE_SESSION, "hours", *words, pane="w1:p1") for words in ((), ("2",), ("0",))}
    rows = {words: done.stdout.splitlines() for words, done in asked.items()}
    cases.step("hours", rows[("2",)][:9] == ["turn-worker: worked 25%, waited 0%, idle 75% of 2.0 hours", "judge-worker: worked 50%, waited 25%, idle 25% of 2.0 hours",
                                             "stop-worker: worked 25%, waited 0%, idle 75% of 2.0 hours", "none-worker: no transcript of these hours",
                                             *(f"{name}-worker: worked 25%, waited 0%, idle 75% of 2.0 hours" for name in ("pause", "hook", "beat", "limit", "slow"))]
               and rows[("2",)][9].startswith("approximate, ") and rows[()][0] == "turn-worker: worked 25%, waited 0%, idle 75% of 4.0 hours" and asked[("0",)].returncode == 2, asked)


def base_case(team, cases):
    """`main` moves under four branches: one that conflicts, one that does not, one landed by a squash, and one that conflicts after it was filed."""
    git, trees = team.sandbox.git, {}

    def write(name, file, text):
        (trees[name] / file).parent.mkdir(parents=True, exist_ok=True)
        (trees[name] / file).write_text(text)
        git("add", file, cwd=trees[name])
        git("commit", "-q", "-m", f"write {file}", cwd=trees[name])
    trees["main"] = team.sandbox.repository
    for file in ("shared", "landed", "pulled", "filed", ".github/plan-release.py"):
        write("main", file, "first\n")
    write("main", "plugin/.claude-plugin/plugin.json", '{"version": "0.1.0"}\n')
    for name in (*WORKERS, "b-worker-pulled", "b-worker-version"):
        trees[name] = team.work / f"tree-{name}"
        git("worktree", "add", "-q", "-b", name, str(trees[name]), "main")
    write("a-worker", "shared", "by a\n")
    write("a-worker", "plugin/.claude-plugin/plugin.json", '{"version": "0.1.7"}\n')  # settled by the merge, so no line names it
    write("b-worker", "plugin/alone", "by b\n")
    write("b-worker", "plugin/.claude-plugin/plugin.json", '{"version": "0.1.5"}\n')
    write("b-worker-pulled", "pulled", "by b\n")
    write("b-worker-version", "plugin/.claude-plugin/plugin.json", '{"version": "0.1.6"}\n')
    write("deep-worker", "landed", "by deep\n")
    write("far-worker", "filed", "by far\n")

    def filed(name, task):
        body = replay_probe.write_text(team.work, "change.md", "Carry it.\n")
        done = team.sandbox.python(USE_LANDING, "change", name, f"Carry it (task {task})", body, pane=team.panes[name])
        if done.returncode:
            sys.exit(f"replay-team-signals: use-landing.py change: {done.stderr.strip()}")
        return int(done.stdout.strip().rsplit("/", 1)[-1].removesuffix(".json"))
    landed, waiting = filed("deep-worker", team.deep), filed("far-worker", team.far)
    pull = json.dumps([{"number": 9, "headRefName": "b-worker-pulled", "headRefOid": git("rev-parse", "b-worker-pulled").strip(), "mergedAt": "2026-01-01T00:00:00Z"}])
    replay_probe.write_text(team.sandbox.bin, "gh", f"#!/bin/sh\ncase \"$*\" in *'--state merged'*) echo '{pull}';; *) echo '[]';; esac\n").chmod(0o755)
    team.sandbox.environment["GH_REPO"] = "probe/probe"
    with team.heartbeats("base") as live:
        before = settled(live, kind="rebase ")
        head = git("rev-parse", "deep-worker").strip()
        git("merge", "-q", "--squash", "deep-worker")
        git("commit", "-q", "-m", "land the deep part")
        merged = git("rev-parse", "HEAD").strip()
        for file in ("shared", "landed", "pulled", "filed"):
            write("main", file, "by main\n")
        write("main", "plugin/.claude-plugin/plugin.json", '{"version": "0.1.1"}\n')
        now = team.sandbox.evaluate("import json, shell; print(json.dumps(shell.stamp()))")
        team.sandbox.put_change(landed, {**team.sandbox.change(landed), "state": "CLOSED", "headRefOid": head, "mergeOid": merged, "mergedAt": now, "updatedAt": now})
        team.use("w-manager", "comment", team.root, "--reported", "the deep part landed")  # signals the read, as a merge does
        after = settled(live, lambda seen: seen["a-worker"] and seen["b-worker"] and seen["far-worker"], kind="rebase ")
    write("deep-worker", "landed", "by deep again\n")
    with contextlib.ExitStack() as stack:  # each from its worker's own worktree, as a session there runs it
        inside = {name: stack.enter_context(team.sandbox.monitor(team.panes[name], POLLS, team.work / f"inside-{name}.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-{name}", cwd=trees[name]))
                  for name in ("a-worker", "deep-worker")}
        again = settled(inside, lambda seen: all(seen.values()), kind="rebase ")
    cases.step("base", not any(before.values()) and len(after["a-worker"]) == 1 and after["a-worker"][0].endswith("rebase a-worker: it conflicts with main in shared")
               and after["far-worker"] == [f"rebase #{waiting}: it conflicts with its base"] and [line[line.index("rebase"):] for line in after["b-worker"]] == ["rebase b-worker-version: it conflicts with main in plugin/.claude-plugin/plugin.json"] and not after["deep-worker"], f"{before}; {after}")
    cases.step("base-inside", again == {"a-worker": after["a-worker"], "deep-worker": ["rebase deep-worker: it conflicts with main in landed"]}, again)


def order_case(team, cases):
    """a-worker is on the first of its two parts while tasks come to wait on the second, and on one nobody holds."""
    second = team.second
    time.sleep(1.1)  # a stamp counts whole seconds
    team.use("w-manager", "hold", team.first, "--holders", "a-worker")  # given last, so the order is not settled
    team.use("a-worker", "comment", team.first, "--reported", "half of the first part is done")
    team.use("w-manager", "comment", second, "--reported", "a note of the manager, which is no work on it")
    shown = {}
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "order.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)

        def lines(step, count):
            shown[step] = settled({"w-manager": monitor}, lambda seen: len(seen["w-manager"]) >= count, kind="order ")["w-manager"]
            return shown[step]
        quiet = lines("nothing waits", 0)
        last = team.file("Report over both parts")
        team.use("w-manager", "depend", last, "--depends", f"{team.first} {second}")
        both = lines("one waits on both", 0)
        asks = team.file("Ask which way")
        team.use("w-manager", "hold", asks, "--holders", "a-worker")
        time.sleep(1)  # a stamp counts whole seconds, and the task worked on last is the one a worker is on
        team.use("a-worker", "comment", asks, "--blocked", "which way?")
        one = team.file("Use the second part")
        team.use("w-manager", "depend", one, "--depends", second)
        asking = lines("the worker asks about its last task", 0)
        time.sleep(1)
        team.use("a-worker", "comment", team.first, "--reported", "on with the first part")
        first = lines("one more waits", 1)
        team.use("w-manager", "comment", one, "--reported", "a note that changes no count")
        team.use("w-manager", "depend", team.file("Report over both again"), "--depends", f"{team.first} {second}")
        time.sleep(1)
        follow = team.file("Follow up on the first part")
        team.use("a-worker", "hold", follow, "--holders", "a-worker")
        team.use("a-worker", "comment", follow, "--reported", "task filed")
        shared = lines("one more waits on both, and a follow-up is filed", 1)
        side = team.file("Tidy what nobody waits on")
        team.use("w-manager", "hold", side, "--holders", "a-worker")
        team.use("a-worker", "comment", side, "--reported", "begun meanwhile, so the tasks that wait on both parts wait behind it too")
        same = lines("the worker is on a third", 3)
        time.sleep(1)
        team.use("a-worker", "comment", team.first, "--reported", "back on the first part")
        team.use("w-manager", "depend", team.file("Use the second part too"), "--depends", second)
        more = lines("another waits", 4)
        free = team.file("Build what nobody holds")
        for use in ("Use what nobody holds", "Use it again", "Use it once more"):  # more than wait on any task a worker is on, yet none of them the same
            team.use("w-manager", "depend", team.file(use), "--depends", free)
        busy = lines("nobody holds it, each worker on a task something waits on", 4)
        team.use("deep-worker", "comment", team.deep, "--reported", "this part is begun")
        unheld = lines("nobody holds it", 5)
        team.use("w-manager", "hold", second, "--holders", "a-worker deep-worker")  # one of its two workers on it is enough
        team.use("a-worker", "comment", second, "--reported", "the second part is begun")
        team.use("w-manager", "depend", team.file("Use the second part as well"), "--depends", second)
        moved = lines("the worker is on it", 5)
    owner, words = team.sandbox.decider("owner", "hold it back", manager="w-manager")
    team.sandbox.python(USE_BOARD, "decide", free, "--decision", "hold it back", "--holders", "owner", *words, pane="w1:p1", **owner)
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "parked.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)
        parked = settled({"w-manager": monitor}, kind="order ")["w-manager"]
    cases.step("order", not quiet and not both and not asking and len(first) == 1 and first[0].startswith(f"order #{second}: 1 open task waits on it (#{one}),") and f"a-worker is on #{team.first}," in first[0]
               and shared == first and len(same) == 3 and same[1].startswith(f"order #{team.first}: 2 open tasks wait on it (") and same[2].startswith(f"order #{second}: 3 open tasks wait on it (")
               and len(more) == 4 and more[3].startswith(f"order #{second}: 2 open tasks wait on it (#{one} ")
               and len(unheld) == 5 and unheld[4].startswith(f"order #{free}: 3 open tasks wait on it (") and "nobody holds it, while deep-worker is on" in unheld[4] and busy == more
               and moved == unheld and not parked, f"{shown}; parked: {parked}")


def settled_case(team, cases):
    """a-worker is on its first part when the manager gives it the second, which others wait on."""
    first, second = team.first, team.second

    def give(task):
        time.sleep(1.1)  # a stamp counts whole seconds
        team.use("w-manager", "decide", task, "--decision", "a-worker takes this next", "--holders", "a-worker")
        time.sleep(1.1)
    waits = lambda name, title: team.use(name, "depend", team.file(title), "--depends", second)
    waits("b-worker", "Use the second part")
    give(second)
    team.use("a-worker", "comment", first, "--reported", "half of the first part is done")
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "settled.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)

        def lines(count=0, kind="order "):
            return settled({"w-manager": monitor}, lambda seen: len(seen["w-manager"]) >= count, kind=kind)["w-manager"]
        waits("w-manager", "Use the second part too")
        waits("b-worker", "Use the second part as well")
        quiet = lines()
        time.sleep(1.1)
        team.use("b-worker", "comment", team.root, "--reported", "the first half is on main")
        step = lines(1, "feed ")
        done = team.file("Build what closes at once", holder="b-worker")
        team.use("b-worker", "resolve", done, "--summary", "it is built")
        closed = lines(2, "feed ")[-1:]
    give(first)
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "older.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)
        older = lines(1)
        seen, shown = len(older), {}

        def wait(case, new, task=second):
            """The lines printed once one more task waits on TASK; NEW of them are due."""
            nonlocal seen
            seen = len(lines())  # the gifts before may have opened the order for a while
            team.use("w-manager", "depend", team.file(f"Use it for {case}"), "--depends", task)
            found = lines(seen + new)
            shown[case], seen = found[seen:], len(found)

        def given(name, verb, task, *argv, **options):
            team.use("w-manager", "hold", first, "--holders", "a-worker")
            time.sleep(1.1)
            team.sandbox.python(USE_BOARD, verb, task, *argv, pane=team.panes[name], **options)
        words = ("--decision", "a-worker takes this next", "--holders", "a-worker")
        given("w-manager", "hold", second, "--holders", "a-worker")
        wait("hold", 0)
        given("a-worker", "decide", second, *words)
        wait("worker", 1)
        owner, said = team.sandbox.decider("owner", "take this next", manager="a-worker")
        given("a-worker", "decide", second, *words, *said, **owner)
        wait("owner", 0)
        whole = team.file("Build the fourth part", team.root)
        part = team.file("Build a part of the fourth part", whole)
        given("w-manager", "decide", whole, *words)
        wait("parent", 0, part)
        time.sleep(1.1)
        for task in (second, first):  # the same second for both, or the later for the first
            team.use("w-manager", "hold", task, "--holders", "a-worker")
        wait("both", 1)
        team.use("deep-worker", "comment", team.deep, "--reported", "this part is begun")
        time.sleep(1.1)
        team.use("w-manager", "hold", second, "--holders", "a-worker deep-worker")
        time.sleep(1.1)
        team.use("w-manager", "hold", team.deep, "--holders", "deep-worker")
        wait("two", 1)
        split = lambda title, parent: team.sandbox.task(title, "--parent", parent, body="Carry the change.\n", pane=team.panes["a-worker"])  # its worker's own record holds it
        whole = team.file("Build the fifth part", team.root)
        given("w-manager", "decide", whole, *words)
        time.sleep(1.1)
        wait("part", 0, split("Build a part of the fifth part", whole))
        whole = team.file("Build the sixth part", team.root)
        given("w-manager", "decide", whole, *words)
        given("w-manager", "hold", loose := team.file("Build a part of the sixth part", whole), "--holders", "a-worker")
        team.use("w-manager", "hold", loose, "--holders", "")  # as a closed session leaves it, so its parent's older gift counts again
        wait("released", 1, loose)
        given("w-manager", "hold", second, "--holders", "a-worker")
        time.sleep(1.1)
        team.use("a-worker", "comment", split("Build a part of the first part", first), "--reported", "this part is begun")
        wait("split", 0)
    for case, new, task in (("hold", 0, second), ("worker", 1, second), ("owner", 0, second), ("parent", 0, second), ("both", 1, second), ("two", 1, second),
                            ("part", 0, second), ("released", 1, loose), ("split", 0, second)):
        cases.step(f"settled-{case}", len(shown[case]) == new and all(line.startswith(f"order #{task}: ") for line in shown[case]), shown[case])
    cases.step("settled", not quiet, quiet)
    cases.step("settled-older", len(older) == 1 and older[0].startswith(f"order #{second}: 3 open tasks"), older)
    cases.step("step", any(f"#{team.root} " in line and "a step of a task still open" in line and "PushNotification" not in line and "send no push" not in line for line in step)
               and closed and f"feed #{done} " in closed[0] and "tell the owner" in closed[0] and "a step of" not in closed[0], f"{step}; {closed}")


def leader_case(team, cases):
    """Four tasks wait on one, the first of them parked; then two more do. b-worker holds the other three."""
    other, whole = team.file("Build the other"), team.file("Build the whole")
    waiters = [team.file(f"Use the whole {word}") for word in ("first", "second", "third", "fourth", "fifth", "sixth")]
    owner, words = team.sandbox.decider("owner", "hold it back", manager="w-manager")
    for task in waiters[:4]:
        team.use("w-manager", "depend", task, "--depends", whole)
    team.sandbox.python(USE_BOARD, "decide", waiters[0], "--decision", "hold it back", "--holders", "owner", *words, pane="w1:p1", **owner)
    for task in waiters[1:4]:
        team.use("w-manager", "hold", task, "--holders", "b-worker")
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "leader.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)

        def lines(count):
            return settled({"w-manager": monitor}, lambda seen: len(seen["w-manager"]) >= count, kind="rebalance ")["w-manager"]
        before = lines(1)
        team.use("w-manager", "depend", waiters[4], "--depends", whole)
        named = lines(2)
        state = team.sandbox.herdr_state()
        team.sandbox.herdr([*state["agents"], replay_probe.agent("new-worker", 9, "working")])
        team.use("w-manager", "depend", waiters[5], "--depends", whole)
        for task in waiters[1:]:  # as many wait on the other, whose number is lower
            team.use("w-manager", "depend", task, "--depends", f"{other} {whole}")
        after = lines(2)
    cases.step("leader", len(named) == 2 and named[1].startswith(f"rebalance #{whole} holds back {' '.join(f'#{task}' for task in waiters[1:5])}, the most of any task")
               and after == named, f"{before}; {named}; {after}")
    cases.step("queue-once", len(before) == 1 and before[0].startswith("rebalance b-worker holds ") and "the cap is 6 live workers" in before[0] and after[:1] == before, f"{before}; {after}")


def reexec_case(team, cases):
    """A manager's heartbeat run from a copy of the plugin whose lib is broken, then mended with other words for a report."""
    plugin = team.work / "plugin"
    shutil.copytree(replay_probe.PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
    lib = plugin / "lib" / "rules.py"
    code, old, new = lib.read_text(), 'f"feed #', 'f"fed anew #'
    script, field = plugin / "monitors" / "print-team-gaps.py", "    told: float = 0.0\n"
    replay_probe.write_text(team.sandbox.repository, "random.py", "raise SystemExit(3)\n")  # the heartbeat runs in the project's folder
    script.write_text(script.read_text().replace("agent.nearest()[0]", "agent.nearest()['lasting']"))  # a fault that lasts is told once
    root = team.file("Carry one more change")
    time.sleep(1.1)  # a stamp counts whole seconds
    team.use("w-manager", "hold", team.first, "--holders", "a-worker")
    team.use("a-worker", "comment", team.first, "--reported", "half of the first part is done")
    team.use("w-manager", "depend", team.file("Use the second part"), "--depends", team.second)  # its `order` line comes once, by the memory alone
    with team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / "reexec.log", script=script, CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager") as monitor:
        def until(word):
            end = time.monotonic() + WAIT
            monitor.until(lambda: word in monitor.text() or time.monotonic() > end)
            monitor.polls(5)
            return [line for line in monitor.text().splitlines() if word in line]
        ordered = until(f"order #{team.second}: ")
        team.use("b-worker", "comment", team.root, "--reported", "one by the old code")
        first = until("one by the old code")
        lib.write_text(code + "\nimport pathlib\npathlib.Path(__file__).write_text('def broken(:\\n')\n")  # it loads once, and breaks as it does
        monitor.polls(3)
        team.use("b-worker", "comment", root, "--reported", "two beside a broken file")
        broken = until("two beside a broken file")
        lib.write_text(code.replace(old, new).replace(field, ""))  # a manager reads this field of the memory nowhere
        team.use("b-worker", "comment", team.other, "--reported", "three while it changes")
        during = until("three while it changes")
        team.use("b-worker", "comment", root, "--reported", "four by the new code")
        after = until("four by the new code")
        lib.write_text(code.replace(old, new.replace("anew", "again")))
        team.use("b-worker", "comment", root, "--reported", "six by the third code")
        third = until("six by the third code")
        lines, runs = monitor.text().splitlines(), monitor.polls(3)
    whole = script.read_text()
    renewed = lambda: script.write_text(whole.replace("\nPOLL = ", "\nprint('renewed', flush=True)\nPOLL = ", 1))
    agents = team.sandbox.herdr_state()["agents"]
    at = lambda name, **more: team.sandbox.monitor(team.panes[name], more.pop("polls", POLLS), team.work / f"reexec-{len(seen)}.log", script=script, CLAUDE_CODE_SESSION_ID=f"{team.work.name}-{name}", **more)
    seen = {}

    def text(monitor, word):
        monitor.until(lambda: word in monitor.text(), WAIT)
        return monitor.text().splitlines()
    team.sandbox.herdr([one for one in agents if one["name"] != "w-manager"])
    with at("b-worker", polls=60, TEAMWORK_MONITOR_POLL="0.3") as monitor:
        text(monitor, "manager gone")
        renewed()
        text(monitor, "renewed")
        code_of = monitor.end(WAIT)
        seen["worker"] = monitor.text().splitlines()
    script.write_text(whole)
    team.sandbox.herdr(agents)
    manager, worker = (replay_probe.agent(name, at, "working") for at, name in enumerate(("w-manager", "a-worker"), 1))
    lone = replay_probe.Sandbox(team.work / "lone", [manager, worker])
    (lone.repository / "w").mkdir()
    task = lone.task("Carry a change alone", "--scope", "w", pane="w1:p1")
    policy = plugin / "lib" / "policy.py"
    with lone.monitor("w1:p1", POLLS, team.work / "reexec-last.log", script=script, TEAMWORK_MONITOR_POLL="3") as monitor:
        monitor.until(lambda: monitor.lists() >= 2)
        monitor.polls(1)
        policy.write_text(policy.read_text().replace('"look": 10800', '"look": 7'))  # a kept count of looks differs from one by the new span, so a look is due
        again = "before = handed()\n        if before and not (LIB / 'again').exists():\n            (LIB / 'again').touch(), (LIB / 'rules.py').touch()"  # a second change, while the new code starts
        script.write_text(whole.replace("looked, names = ", "looked, names = print('it looks', flush=True) or ").replace("before = handed()", again))
        lone.board("comment", task, "--reported", "five as the team empties", pane="w1:p2")
        lone.herdr([manager])
        seen["last"] = text(monitor, "five as the team empties")
    script.write_text(whole)
    # it is handed a file it cannot read, tells that once and goes on
    with lone.monitor("w1:p1", POLLS, team.work / "reexec-lone.log", script=script, TEAMWORK_MONITOR_KEPT=999) as monitor:
        monitor.until(lambda: monitor.lists() >= 4)
        renewed()
        seen["alone"] = text(monitor, "renewed")
    cases.step("reexec-worker", code_of == 0 and seen["worker"].count("renewed") == 1 and sum("manager gone" in line for line in seen["worker"]) == 1, f"exit {code_of}; {seen['worker']}")
    cases.step("reexec-last", sum("five as the team empties" in line for line in seen["last"]) == seen["last"].count("it looks") == 1, seen["last"])
    cases.step("reexec-alone", "renewed" in seen["alone"] and sum(line.startswith("error heartbeat: OSError") for line in seen["alone"]) == 1, seen["alone"])
    cases.step("reexec-broken", len(first) == len(broken) == 1 and broken[0].startswith("feed #"), f"{first}; {broken}")
    cases.step("reexec", code.count(old) == len(ordered) == 1 and len(during) == 1 and len(after) == len(third) == 1 and after[0].startswith("fed anew #") and third[0].startswith("fed again #") and runs
               and len(lines) == len(set(lines)) and [line[:26] for line in lines if line.startswith("error ")] == ["error heartbeat: TypeError"], "\n".join(lines))


def fold_case(team, cases):
    """a-worker files two changes on one code file and is given a task on it, while b-worker's two share a fixture and a manifest alone."""
    git, shared = team.sandbox.git, "w/lib/shared.py"
    tips, filed = {}, {}

    def change(branch, files, task, base="main"):
        tree = team.work / f"tree-{branch}"
        if not tree.exists():
            git("worktree", "add", "-q", "-b", branch, str(tree), base)
        for file in files:
            (tree / file).parent.mkdir(parents=True, exist_ok=True)
            (tree / file).write_text(f"{branch}\n")
        git("add", ".", cwd=tree)
        git("commit", "-q", "-m", branch, cwd=tree)
        tips[branch] = git("rev-parse", branch).strip()
        body = replay_probe.write_text(team.work, "change.md", "Carry it.\n")
        done = team.sandbox.python(USE_LANDING, "change", branch, f"Carry it (task {task})", body, pane=team.panes[branch[:8]])
        if done.returncode:
            sys.exit(f"replay-team-signals: use-landing.py change: {done.stderr.strip()}")
        filed[branch] = int(done.stdout.strip().rsplit("/", 1)[-1].removesuffix(".json"))
    for branch, files in {"a-worker-one": [shared, "w/lib/one.py"], "a-worker-two": [shared], "b-worker-one": ["w/fixtures/replay.py", "w/.claude-plugin/plugin.json"],
                          "b-worker-two": ["w/fixtures/replay.py", "w/.claude-plugin/plugin.json", shared, "w/lib/moved.py"]}.items():
        change(branch, files, team.first if branch.startswith("a") else team.deep)
    change("b-worker-stacked", ["w/lib/three.py"], team.deep, "a-worker-one")  # it holds the shared file only by the change it stands on
    (team.sandbox.repository / "w/lib").mkdir(parents=True, exist_ok=True)
    (team.sandbox.repository / "w/lib/moved.py").write_text("main\n")
    git("add", "w/lib/moved.py")
    git("commit", "-q", "-m", "move main")
    git("merge", "-q", "--no-edit", "main", cwd=team.work / "tree-b-worker-stacked")  # and this one only by the base
    one, two = filed["a-worker-one"], filed["a-worker-two"]

    def covering(title, text=f"Carry the change.\n\nIt covers: `w/lib/none.py`, `{shared}#part`\n"):
        done = team.run("w-manager", "file", "--title", title, "--body", replay_probe.write_text(team.work, "covering.md", text), "--scope", "w")
        if done.returncode:
            sys.exit(f"replay-team-signals: use-board.py file: {done.stderr.strip()}")
        return done.stdout.strip().splitlines()[0].rsplit("/", 1)[-1], done.stderr

    def watched(label):
        return team.sandbox.monitor(team.panes["w-manager"], POLLS, team.work / f"{label}.log", CLAUDE_CODE_SESSION_ID=f"{team.work.name}-w-manager")

    def lines(monitor, count):
        return settled({"w-manager": monitor}, lambda seen: len(seen["w-manager"]) >= count, kind="rebalance ")["w-manager"]
    with watched("fold") as monitor:
        pair = lines(monitor, 1)
        task, answer = covering("Change the shared file")
        team.use("w-manager", "hold", task, "--holders", "a-worker")
        three = lines(monitor, 2)
        team.use("w-manager", "comment", task, "--reported", "a note that changes no file")
        change("a-worker-three", [shared], f"{task}) (task {team.root}")  # the same work as before, now a change that cites its root too
        team.use("w-manager", "comment", task, "--reported", "another note")
        same = lines(monitor, 2)
        for branch, title in (("a-worker-four", "Bring a fourth work"), ("a-worker-five", "Bring a fifth work")):  # each new work of one root is a new pair
            change(branch, [shared], f"{team.file(title, team.root)}) (task {team.root}")
            joined = lines(monitor, 3 + branch.endswith("five"))
    done = team.sandbox.python(USE_LANDING, "abandon", str(filed["a-worker-five"]), "filed again", pane=team.panes["a-worker"])
    if done.returncode:
        sys.exit(f"replay-team-signals: use-landing.py abandon: {done.stderr.strip()}")
    change("a-worker-five", ["w/lib/five.py"], team.first)
    with watched("again") as monitor:
        again = lines(monitor, 1)  # filed again with one more file, it still has its first
    for branch, number in filed.items():
        if not branch.startswith("a-worker-") or branch == "a-worker-three":  # the one left alone is no pair
            continue
        entry = team.sandbox.change(number)
        team.sandbox.put_change(number, {**entry, "verdicts": [{"sha": tips[branch], "verdict": "fix", "at": entry["updatedAt"]}]})
    with watched("judged") as monitor:
        monitor.until(lambda: monitor.lists() >= 4)
        judged = lines(monitor, 0)
    cases.step("fold", len(pair) == 1 and f"a-worker has change {one}, change {two} on {shared}, none with a verdict" in pair[0].replace(f"change {two}, change {one}", f"change {one}, change {two}")
               and len(three) == 2 and three[0] == pair[0] and f"#{task} on {shared}," in three[1] and same == three and len(joined) == 4 and joined[:2] == three
               and len(again) == 1 and f"change {filed['a-worker-five']} on {shared}," in again[0] and not judged, f"{pair}; {three}; {same}; {joined}; {again}; judged: {judged}")
    silent = covering("Change nothing shared", "Carry the change.\n\nIt covers: `w/lib/other.py`, `w/fixtures/replay.py`\n")[1]
    after = covering("Change the shared file again")[1]
    cases.step("fold-file", f"#{team.first} (a-worker)" in answer and f"#{team.deep} (deep-worker)" in answer and "already on" not in silent and f"#{task} (a-worker)" in after and f"#{team.first} " not in after, f"{answer}; {silent}; {after}")


GROUPS = {"parent": parent_case, "again": again_case, "heard": heard_case, "unheard": unheard_case, "base": base_case, "order": order_case, "settled": settled_case, "leader": leader_case, "reexec": reexec_case, "fold": fold_case}
ALONE = {"uneven": uneven_case, "begun": begun_case, "hours": hours_case}  # each on a team of its own
JOINED = {"above": ["parent", "again"], "several": ["heard", "unheard"]}  # a criterion runs both, side by side


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in {**GROUPS, **ALONE, **JOINED}):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args or args[1] in JOINED:
        return replay_probe.run_every(__file__, "--case", JOINED[args[1]] if args else {**GROUPS, **ALONE})
    cases = replay_probe.Cases("team signals")
    with replay_probe.scratch("team-signals-") as work:
        ALONE[args[1]](work, cases) if args[1] in ALONE else GROUPS[args[1]](Team(work), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
