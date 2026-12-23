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
  nothing (`refused`); a task named twice gets one record (`twice`), and a closed one names nobody (`closed`). `above` runs both `parent` and `again`, `several` both `heard` and `unheard`.

usage: replay-team-signals.py [--case <name>]"""
import contextlib
import os
import pathlib
import signal
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
POLLS = 2000  # far more than the cases take, so each monitor still polls when a case ends
WAIT = 30  # seconds a line may take on a loaded machine, so a signal that never comes fails its case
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
        self.file("Build the second part", self.root, "a-worker")
        middle = self.file("Build the third part", self.root, "b-worker")
        self.file("Build a part of the third part", middle, "deep-worker")
        self.far = self.file("Build a part of the other root", self.other, "far-worker")

    def run(self, name, *argv):
        return self.sandbox.python(USE_BOARD, *argv, pane=self.panes[name])

    def use(self, name, *argv):
        done = self.run(name, *argv)
        if done.returncode:
            sys.exit(f"replay-team-signals: use-board.py {argv[0]}: {done.stderr.strip()}")
        return done.stdout.strip().splitlines()[0]

    def file(self, title, parent=None, holder=None, scope="w"):
        body = replay_probe.write_text(self.work, "body.md", "Carry the change.\n")
        number = self.use("w-manager", "file", "--title", title, "--body", body, *(("--parent", parent) if parent else ("--scope", scope))).rsplit("/", 1)[-1].removesuffix(".json")
        if holder:
            self.use("w-manager", "hold", number, "--holders", holder)
        return number

    @contextlib.contextmanager
    def heartbeats(self, label, **variables):
        with contextlib.ExitStack() as stack:
            live = {name: stack.enter_context(self.sandbox.monitor(self.panes[name], POLLS, self.work / f"{label}-{name}.log", CLAUDE_CODE_SESSION_ID=f"{self.work.name}-{name}", **variables)) for name in WORKERS}
            for monitor in live.values():
                monitor.until(lambda: monitor.lists() >= 4)
            yield live


def comment_number(url):
    return url.rsplit("-", 1)[-1]


def lines_of(live):
    return {name: [line for line in monitor.text().splitlines() if line.startswith("changed ")] for name, monitor in live.items()}


def settled(live, done=None):
    """The `changed` lines of each heartbeat once DONE, when given, holds for them or WAIT seconds passed, and five polls more, in which a stray line would show."""
    end = time.monotonic() + WAIT
    next(iter(live.values())).until(lambda: done is None or done(lines_of(live)) or time.monotonic() > end)
    for monitor in live.values():
        monitor.polls(5)
    return lines_of(live)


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


GROUPS = {"parent": parent_case, "again": again_case, "heard": heard_case, "unheard": unheard_case}
JOINED = {"above": ["parent", "again"], "several": ["heard", "unheard"]}  # a criterion runs both, side by side


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in {**GROUPS, **JOINED}):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args or args[1] in JOINED:
        return replay_probe.run_every(__file__, "--case", JOINED[args[1]] if args else GROUPS)
    cases = replay_probe.Cases("team signals")
    with replay_probe.scratch("team-signals-") as work:
        GROUPS[args[1]](Team(work), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
