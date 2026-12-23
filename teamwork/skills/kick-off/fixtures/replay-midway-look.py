#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the look a worker takes midway through its work, on a scratch repository with a git board and landing and the fake herdr, the real heartbeat run as that worker
with a limit of a few seconds, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS midway look` or `FAIL midway look`; exit 1 on any failure:
- `early`: with the default limit of 3 hours no `midway` line comes; `due`: past the limit one line names the held task that waits on nothing, and not the one that waits on a task;
- `once`: the line comes no second time inside the next limit, and again once that has passed with no look recorded;
- `recorded`: `comment --reported "midway: pivot; <why>"` puts the next line off by a whole limit from the record, also for a heartbeat started after it;
- `form`: a `midway` report that names none of go on, pivot, split and stop, or gives no reason, posts nothing, whether by `--reported` or `--text`;
- `oldest`, `kept`: the limit runs from the hold of the oldest task, which a later holders record that still names the worker does not move; `other`: another session's look puts
  nothing off, nor does a comment of another kind; `closed`: the worker's own look on a task closed since still does;
- `waits`, `waits-parts`: no line for a task whose question is open, nor for one with no criterion of its own whose only open part another worker
  holds or asks about, or has a part below that waits on a task (`deep`), and one again for a part nobody holds, or for a criterion of its own (`own`);
- `running`: no line while the worker's transcript shows a background command running, and one once it ended; `landing`: none while a change of the worker's own, not another's, is approved, and one again once its text changed or after a later `fix`;
- `news`: the manager's heartbeat prints a `feed` line for a pivot recorded on a part, and none for a `go on`, on a root either; `closing`: a split still comes when the part closes before the manager's next poll;
- `stop`: a recorded stop reaches the manager and leaves the task open and held, and the worker's `BLOCKED:` gives the manager the `answer` line it then waits on.

usage: replay-midway-look.py [--case <group>]   (a group: due, quiet, news)"""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
POLLS = 2000  # far more than the cases take, so the monitor still polls when a case ends
LIMIT = 6  # seconds without a look, longer than a write and the poll that sees it
WAIT = 30  # seconds a line may take on a loaded machine, so one that never comes fails its case


class Team:
    def __init__(self, work):
        self.work, self.session = work, f"{work.name}-worker"
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent("w-manager", 1, "working"), replay_probe.agent("w-worker", 2, "working", agent_session={"value": self.session})])
        (self.sandbox.repository / "x").mkdir()
        self.root = self.file("Carry the whole work")
        self.task = self.file("Build the first part", "--parent", self.root)
        self.use("w1:p1", "hold", self.task, "--holders", "w-worker")

    def run(self, pane, *argv, script="use-board.py"):
        return self.sandbox.python(SCRIPTS / script, *argv, pane=pane)

    def use(self, pane, *argv, **options):
        done = self.run(pane, *argv, **options)
        if done.returncode:
            sys.exit(f"replay-midway-look: {argv[0]}: {done.stderr.strip()}")
        return done.stdout.strip()

    def file(self, title, *place, body="Look at the work midway.\n"):
        body = replay_probe.write_text(self.work, "body.md", body)
        return self.use("w1:p1", "file", "--title", title, "--body", body, *(place or ("--scope", "x"))).splitlines()[0].rsplit("/", 1)[-1].removesuffix(".json")

    def heartbeat(self, label, limit=LIMIT, pane="w1:p2", **variables):
        return self.sandbox.monitor(pane, POLLS, self.work / f"{label}.log", **({"TEAMWORK_MIDWAY_SECONDS": limit} if limit else {}), **variables)


def lines(live, word="midway "):
    return [line for line in live.text().splitlines() if line.startswith((word, "error"))]


def within(live, count, seconds, word="midway "):
    """The lines opening with WORD once COUNT of them came or SECONDS passed."""
    end = time.monotonic() + seconds
    live.until(lambda: len(lines(live, word)) >= count or time.monotonic() > end)
    return lines(live, word)


# the line the rule gives W-WORKER at each number of seconds after the epoch argv[1], read from the board as it is
ASKED = """import json, sys, board, model, rules
me, start, limit = {"name": "w-worker"}, float(sys.argv[1]), float(sys.argv[2])
data = board.heartbeat_read(me, False, "1970-01-01T00:00:00Z")
print(json.dumps([rules.midway_line(me, data, start + float(after), 0.0, {"midway": limit}) for after in sys.argv[3:]]))"""
HELD_AT = """import json, sys, board, model, rules
print(json.dumps(rules.held_since(model.read_tree(int(sys.argv[1]), board.fresh)[int(sys.argv[1])], "w-worker")))"""
OWN = "Look at the work midway.\n\n## Goal\n\nThe whole holds.\n\nPath: caller: a worker; before: work; after: the end; meets: the owner\n\n## Definition of done\n\n1. [check] **The whole work holds at its end**: `./replay-whole.py --case end` prints `PASS`; on base `FAIL`; covers: `x`\n"
AN_HOUR = 3600  # a limit no write of a case comes near, so the clock of a loaded machine decides nothing


def named(line):
    """The tasks a `midway` LINE names; none for no line."""
    return sorted(line.split(":")[0].split()[1:]) if line else []


def rule_cases(team, cases):
    use, task = team.use, team.task
    def asked(start, *after):
        return [named(line) for line in team.sandbox.evaluate(ASKED, start, AN_HOUR, *after)]
    start = team.sandbox.evaluate(HELD_AT, task)
    time.sleep(2)  # stamps count whole seconds
    second = team.file("Build the second part", "--parent", team.root)
    use("w1:p1", "hold", second, "--holders", "w-worker")
    found = asked(start, AN_HOUR - 1, AN_HOUR)
    cases.step("oldest", found == [[], [f"#{task}", f"#{second}"]], found)
    use("w1:p1", "hold", task, "--holders", "w-worker w-other-worker")
    found = asked(start, AN_HOUR)
    cases.step("kept", found == [[f"#{task}", f"#{second}"]], found)
    use("w1:p1", "comment", task, "--reported", "midway: go on; the manager's own look")
    asks = use("w1:p2", "comment", task, "--blocked", "midway: is the narrow way right")
    use("w1:p1", "decide", task, "--decision", "The narrow way is right", "--answers", asks)
    found = asked(start, AN_HOUR)
    cases.step("other", found == [[f"#{task}", f"#{second}"]], found)
    question = use("w1:p2", "comment", second, "--blocked", "which parser comes first")
    found = asked(start, AN_HOUR)
    cases.step("waits", found == [[f"#{task}"]], found)
    use("w1:p1", "decide", second, "--decision", "The small parser comes first", "--answers", question)
    use("w1:p2", "comment", second, "--reported", "midway: go on; the parser is half done")
    use("w1:p2", "resolve", second, "--summary", "the parser is built")
    found = asked(start, AN_HOUR, 2 * AN_HOUR)
    cases.step("closed", found == [[], [f"#{task}"]], found)
    use("w1:p1", "hold", task, "--holders", "w-other-worker")
    use("w1:p1", "hold", team.root, "--holders", "w-worker")
    others = asked(start, 2 * AN_HOUR)
    use("w1:p1", "hold", task, "--holders", "w-worker")
    use("w1:p2", "comment", task, "--blocked", "may the first part wait")
    question = asked(start, 2 * AN_HOUR)
    third = team.file("Build the third part", "--parent", team.root)
    unheld = asked(start, 2 * AN_HOUR)
    cases.step("waits-parts", others == [[]] and question == [[]] and unheld == [[f"#{team.root}"]], f"{others}; {question}; #{third} {unheld}")
    use("w1:p1", "hold", third, "--holders", "w-other-worker")
    leaf = team.file("Build the leaf of the parts", "--parent", team.file("Build the middle part", "--parent", team.root), "--depends", third)
    found = asked(start, 2 * AN_HOUR)
    cases.step("deep", found == [[]], f"#{leaf} {found}")
    whole = team.file("Carry another whole work", "--scope", "x", body=OWN)
    use("w1:p1", "hold", team.file("Build its only part", "--parent", whole), "--holders", "w-other-worker")
    use("w1:p1", "hold", whole, "--holders", "w-worker")
    found = asked(start, 2 * AN_HOUR)
    cases.step("own", found == [[f"#{whole}"]], found)


def due_cases(team, cases):
    live_cases(team, cases)
    rule_cases(Team(team.work / "rule"), cases)


def live_cases(team, cases):
    behind = team.file("Build the part that waits", "--parent", team.root, "--depends", team.task)
    team.use("w1:p1", "hold", behind, "--holders", "w-worker")
    with team.heartbeat("default", None) as default, team.heartbeat("due") as live:
        first = within(live, 1, WAIT)
        at = time.monotonic()
        soon = within(live, 2, LIMIT / 2)
        again = within(live, 2, WAIT)
        gap = time.monotonic() - at
        cases.step("early", default.polls(3) and not lines(default), default.text())
    cases.step("due", len(first) == 1 and f"midway #{team.task}:" in first[0] and f"#{behind}" not in first[0]
               and "a stop, or a pivot that changes the Goal or gives up a criterion, asks your manager by `--blocked` first" in first[0], first)
    cases.step("once", len(soon) == 1 and len(again) == 2 and gap >= LIMIT - 1, f"{soon}; after {gap:.1f}s {again}")
    wrong = [team.run("w1:p2", "comment", team.task, "--reported", line) for line in ("midway: change; the form is wrong", "midway: pivot", "midway:go on; it holds")]
    wrong += [team.run("w1:p2", "comment", team.task, "--reported", "", "--text", replay_probe.write_text(team.work, "look.md", line + "\n")) for line in ("midway: pivot", "midway:pivot; no space")]
    cases.step("form", all(done.returncode == 2 and "`pivot`" in done.stderr for done in wrong), wrong)
    team.use("w1:p2", "comment", team.task, "--reported", "midway: pivot; the narrow way costs less")
    at = time.monotonic()
    time.sleep(2)  # stamps count whole seconds, so a read that looks no further back misses the record
    with team.heartbeat("recorded", LIMIT + 4) as live:
        quiet = within(live, 1, LIMIT / 2)
        later = within(live, 1, WAIT)
        gap = time.monotonic() - at
    cases.step("recorded", not quiet and len(later) == 1 and gap >= LIMIT + 2, f"{quiet}; after {gap:.1f}s {later}")


def quiet_cases(team, cases):
    sandbox = team.sandbox
    transcript = sandbox.config / "projects" / "p" / f"{team.session}.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text("".join(json.dumps(record) + "\n" for record in (
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {}}]}},
        {"type": "user", "toolUseResult": {"backgroundTaskId": "abc"}, "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "Command running in background with ID: abc"}]}})))
    with team.heartbeat("running", 1) as live:
        live.polls(8)
        busy = within(live, 1, 2)
        with transcript.open("a") as out:
            out.write(json.dumps({"type": "queue-operation", "content": "<task-id>abc</task-id><status>completed</status>"}) + "\n")
        ended = within(live, 1, WAIT)
    cases.step("running", not busy and len(ended) >= 1, f"{busy}; {ended}")
    sandbox.git("switch", "-q", "-c", "w-worker")
    sandbox.git("commit", "-q", "--allow-empty", "-m", "the change")
    sandbox.git("switch", "-q", "main")

    def approve(branch, change, *gaps):
        team.use(None, "verdict", *gaps, "--change", change, "--head", sandbox.git("rev-parse", branch).strip(), "--base", sandbox.git("rev-parse", "main").strip(), script="use-landing.py")
    sandbox.git("branch", "v-worker", "w-worker")
    approve("v-worker", team.use(None, "change", "v-worker", "Another's change", replay_probe.write_text(team.work, "change.md", "Other.\n"), script="use-landing.py").rsplit("/", 1)[-1])
    change = team.use("w1:p2", "change", "w-worker", "Look midway", replay_probe.write_text(team.work, "change.md", "Look.\n"), script="use-landing.py").rsplit("/", 1)[-1]
    with team.heartbeat("open", 1) as live:
        unread = within(live, 1, WAIT)
    approve("w-worker", change)
    with team.heartbeat("approved", 1) as live:
        live.polls(8)
        approved = within(live, 1, 2)
    team.use("w1:p2", "change", "w-worker", "Look midway", replay_probe.write_text(team.work, "change.md", "Look again.\n"), script="use-landing.py")
    with team.heartbeat("reworded", 1) as live:
        reworded = within(live, 1, WAIT)
    sandbox.git("switch", "-q", "w-worker")
    sandbox.git("commit", "-q", "--allow-empty", "-m", "one more commit")
    sandbox.git("switch", "-q", "main")
    approve("w-worker", change, "code-fault", "--text", "2")
    with team.heartbeat("sent-back", 1) as live:
        fixing = within(live, 1, WAIT)
    cases.step("landing", unread and not approved and reworded and fixing, f"open: {unread}; approved: {approved}; reworded: {reworded}; sent back: {fixing}")


def news_cases(team, cases):
    with team.heartbeat("manager", pane="w1:p1") as live:
        live.until(lambda: live.lists() >= 4)
        team.use("w1:p2", "comment", team.task, "--reported", "midway: go on; the first half holds")
        team.use("w1:p2", "comment", team.root, "--reported", "midway: go on; the whole holds")
        live.polls(5)
        quiet = lines(live, "feed ")
        team.use("w1:p2", "comment", team.task, "--reported", "midway: split; the parser lands alone")
        told = within(live, 1, WAIT, "feed ")
        team.use("w1:p2", "comment", team.task, "--reported", "midway: stop; the parser is no longer needed")
        stopping = within(live, 2, WAIT, "feed ")
        kept = team.use("w1:p1", "read", team.task)
        asked = team.use("w1:p2", "comment", team.task, "--blocked", "may the parser stop here")
        answer = within(live, 1, WAIT, "answer ")
    cases.step("news", not quiet and len(told) == 1 and f"feed #{team.task} " in told[0] and "midway: split" in told[0], f"{quiet}; {told}")
    cases.step("stop", len(stopping) == 2 and "midway: stop" in stopping[1] and "state: open, held" in kept and "holders: w-worker\n" in kept and len(answer) == 1 and asked in answer[0],
               f"{stopping}; {kept[:200]}; {answer}")
    part = team.file("Build the last part", "--parent", team.root)
    with team.heartbeat("closing", pane="w1:p1", TEAMWORK_MONITOR_POLL=8) as live:  # a poll long enough for both writes to fall between two
        live.until(lambda: live.lists() >= 2)
        time.sleep(1)
        team.use("w1:p2", "comment", part, "--reported", "midway: split; the easy half lands alone")
        team.use("w1:p2", "resolve", part, "--summary", "the easy half is built")
        both = within(live, 1, WAIT, f"feed #{part} ")
    cases.step("closing", len(both) == 1 and "midway: split" in both[0], both)


GROUPS = {"due": due_cases, "quiet": quiet_cases, "news": news_cases}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, f"no group {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", list(GROUPS))
    cases = replay_probe.Cases("midway look")
    with replay_probe.scratch("midway-look-") as work:
        GROUPS[args[1]](Team(work), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
