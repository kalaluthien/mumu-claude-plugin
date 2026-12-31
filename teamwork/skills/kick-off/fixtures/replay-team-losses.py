#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay where a team's hours went and what a manager's heartbeat says of it, on a scratch repository with a git board, the fake herdr, transcripts, change records and
a turns log written as the real ones are, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS team losses` or `FAIL team losses`; exit 1 on any failure:
- `hours`: the last line of `use-session.py hours <n>` gives the team's seconds once each, as work, redo, in line, running and idle, which sum to the team's hours: a turn and a
  wait between a `fix` on the worker's change and its next verdict or its closing are redo, to the closing alone where no verdict follows, once where two changes overlap, an idle minute there stays idle and an approval alone makes none, a
  wait on its own run is in line only as long as this repository's turns waited, a turn of
  another repository or of earlier hours counts nothing, and the run named is the one of this repository that ran longest;
- `look`: at a look a manager's heartbeat prints no `upkeep` line for a team of under 4 hours nor while idle leads (`look-none`), one once redo took 30% of 6 hours, carrying
  the machine's load and free disk (`look-redo`), none more at 35% (`look-same`) and one more at 40% (`look-grown`); a fresh heartbeat prints none before a moment of its clock
  (`look-waits`), and names the line, by the turns of the look's hours alone, when the
  repository's turns waited 30%, without a word on other repositories while its own runs make it (`look-line`), and with their share when theirs do (`look-others`);
- `quiet`: the eight looks of a day shaped as one with 5 changes, kept as each look's hours and shares, print no line, and those of a day shaped as 2026-12-24 of the
  replay of task 1905, with 49 changes, print three: redo, the line, then redo grown;
- `batch`: eight tasks filed within the hour that cover no same file print no `upkeep` line (`batch-apart`); eight that do print one, naming each group and the files it
  shares, a Rust file's too, no file one task alone covers, and no task with an open part or parked (`batch-shared`); a ninth prints nothing more (`batch-ninth`), and eight
  with one filed over an hour ago print none (`batch-old`);
- `place`: a real run that waits for one of the machine's places leaves one line in the turns log, marked a place, with the wait and the run the case held it to, each apart (`place-logged`); one that cannot write the log still runs (`place-barred`); a run that takes a
  place inside a turn leaves the turn's line and one marked `inside` (`place-inside`); a light command beside the machine's turn leaves its turn's line alone, and a run of the whole check none
  (`place-silent`); and with those lines as written, their seconds made minutes, the real
  `use-session.py hours` counts both waits as in line and the run inside the turn once, as the share of other repositories does (`place-hours`);
- `limit`: of real runs in a turn, one that fails and passes again with nothing changed is lost to a limit, one that passes only once its folder changed is its own fault, and a run of
  another command, or of the same with other arguments or in another folder, makes no failure false (`limit-read`); a check whose caller keeps its output leaves its exit, the end of both its streams up to
  the log's cap and the tree its caller names, and one that gives way is marked and no failure (`limit-why`); with those lines as written, minutes for their seconds, and beside them a
  second failure and a second repeat, a run stopped by its turn, one that left with 124, a failure of the day before, a give-way, a line of another repository and two with no tree,
  the real `use-session.py hours` prints a line a day with each cause's hours and runs, the first repeat's wait in a limit's alone (`limit-hours`); a run a signal from outside ends
  keeps its exit and is a limit's once it passes again (`limit-signal`); read from a folder below, the tree changes with a file at the top that git does not track, with its size or
  its time, and with an edit of a tracked one, and comes back when they do (`limit-tree`);
- `situations`: the `upkeep` lines each situation of `team-losses/situations.md` shows its reader are the ones the rules print for its records, so the page is scored on lines a manager meets.

usage: replay-team-losses.py [--case <name>]"""
import contextlib
import datetime
import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import agent  # noqa: E402
import policy  # noqa: E402
import replay_probe  # noqa: E402
import rules  # noqa: E402

USE_SESSION = ROOT / "skills" / "kick-off" / "scripts" / "use-session.py"
USE_LANDING = ROOT / "skills" / "kick-off" / "scripts" / "use-landing.py"
HOLDS = "import sys, turns\nwith turns.place(sys.argv[1]):\n    print('in', flush=True)\n    sys.stdin.readline()\n"  # holds a place until its input ends
FAILS = "import sys; print(*range(9), sep=chr(10)); print('x' * 596, file=sys.stderr); raise SystemExit(3)"  # more than the log keeps, on both of its streams
KEPT = f"""import subprocess, sys, shell, turns
class Gave(shell.NoAnswer):
    gave_way = True
def gives(argv, environment):
    raise Gave("another waits")
with turns.hold("probe", "a-worker", ["check.py"], 60) as turn:
    turn.about = dict(tree="named")
    turn.run(["check.py"], lambda argv, environment: subprocess.run([sys.executable, "-c", {FAILS!r}], capture_output=True, text=True))
    try:
        turn.run(["check.py"], gives)
    except Gave:
        pass
"""  # as a merge runs its check, and as a check behind gives way
INSIDE = "import time, turns\nwith turns.place('inner.py'):\n    time.sleep(0.3)\n"  # long enough for the log's tenth of a second to hold it
SITUATIONS = pathlib.Path(__file__).with_name("team-losses") / "situations.md"
POLLS = 4000  # far more than the cases take, so the monitor still polls when a case ends
WAIT = 120  # seconds a line may take on a loaded machine, so a line that never comes fails its case
LOOK = 0.5  # seconds between two looks here, so a case sees several
# each look's (team hours, percent of work, redo, in line, running, idle), as `rules.losses` gave them on the kept records of two days
QUIET_DAY = [(2.5, 24, 7, 0, 6, 64), (4.6, 18, 7, 19, 56, 0), (1.2, 7, 0, 31, 62, 0), *[(0.0, 0, 0, 0, 0, 0)] * 5]
BUSY_DAY = [(11.5, 45, 28, 2, 22, 3), (19.3, 20, 42, 38, 0, 0), (13.1, 33, 17, 31, 20, 0), (16.3, 20, 55, 23, 1, 1), (18.0, 42, 29, 13, 16, 0), (18.0, 33, 43, 13, 11, 0),
            (18.2, 18, 52, 8, 21, 0), (11.7, 25, 36, 7, 32, 0)]


def stamp(minutes):
    """The time MINUTES ago as a transcript writes it."""
    return (datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def turn(start, end):
    """The records of a turn from START to END, minutes ago."""
    return [{"type": "user", "timestamp": stamp(start), "message": {"content": "go on"}},
            {"type": "assistant", "timestamp": stamp(start), "message": {"content": [{"type": "text", "text": "done"}]}},
            {"timestamp": stamp(end), "type": "system", "subtype": "turn_duration"}]


def begun(start):
    """The records of a command begun in the background START minutes ago."""
    return [{"type": "assistant", "timestamp": stamp(start), "message": {"content": [{"type": "tool_use", "id": "call-run", "name": "Bash", "input": {"command": "sleep 9"}}]}},
            {"type": "user", "timestamp": stamp(start), "toolUseResult": {"backgroundTaskId": "run"}, "message": {"content": [{"type": "tool_result", "tool_use_id": "call-run", "content": "started"}]}}]


def ended(end):
    """The notice that the command `begun` ended END minutes ago."""
    return [{"type": "queue-operation", "operation": "enqueue", "timestamp": stamp(end),
             "content": "<task-notification>\n<task-id>run</task-id>\n<status>completed</status>\n<summary>done</summary>\n</task-notification>"}]


def worked(percent, since=240):
    """Turns that fill PERCENT of every 20 minutes from SINCE minutes ago to an hour ahead, so a span of hours holds that share however late it is read."""
    return [record for start in range(since, -60, -20) for record in turn(start, start - 20 * percent / 100)]


class Team:
    """A manager and WORKERS on one board, each worker with the transcript, change record and turns a case writes for it."""

    def __init__(self, work, workers):
        self.work = work
        self.panes = {name: f"w1:p{at}" for at, name in enumerate(("w-manager", *workers), 1)}
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent(name, at, "working", agent_session={"value": f"{work.name}-{name}"}) for at, name in enumerate(self.panes, 1)])
        (self.sandbox.repository / "w").mkdir()

    def write(self, name, records):
        folder = self.sandbox.config / "projects" / "sandbox"
        folder.mkdir(parents=True, exist_ok=True)
        (made := folder / "new").write_text("".join(json.dumps(record) + "\n" for record in records))
        made.replace(folder / f"{self.work.name}-{name}.jsonl")  # at once, since a look may read it now

    def judged(self, name, *verdicts, number=1, closed=None):
        """Change NUMBER as NAME's, with each of VERDICTS, a (verdict, minutes ago) pair, and closed CLOSED minutes ago when given."""
        head = self.sandbox.git("rev-parse", "HEAD").strip()
        self.sandbox.put_change(number, {"number": number, "title": "Probe a change", "body": "", "headRefName": name, "base": "main", "state": "OPEN" if closed is None else "CLOSED",
                                         "verdicts": [{"verdict": verdict, "at": stamp(at), "sha": head} for verdict, at in verdicts], "createdAt": stamp(600), "updatedAt": stamp(600),
                                         **({} if closed is None else {"closedAt": stamp(closed)})})

    def turns(self, *rows):
        """The turns log holding ROWS, each (minutes ago it ended, whether this repository's, command, seconds waited, seconds run)."""
        folder = self.sandbox.config / "teamwork" / "turns"
        folder.mkdir(parents=True, exist_ok=True)
        (made := folder / "new").write_text("".join(json.dumps({"at": stamp(at), "resource": "machine", "repository": str(self.sandbox.repository if own else self.work / "other"),
                                                                 "command": command, "waited": waited, "ran": ran}) + "\n" for at, own, command, waited, ran in rows))
        made.replace(folder / ".log.jsonl")

    def file(self, title, covers=(), parent=None, holder=None):
        body = replay_probe.BODY.replace("covers: `probe.py`", "covers: " + ", ".join(f"`{path}`" for path in covers)) if covers else "Do it.\n"
        return self.sandbox.task(title, *(("--parent", parent) if parent else ("--scope", "w")), holders=holder, body=body, pane=self.panes["w-manager"])

    @contextlib.contextmanager
    def heartbeat(self, label, look=LOOK):
        with self.sandbox.monitor(self.panes["w-manager"], POLLS, self.work / f"{label}.log", CLAUDE_CODE_SESSION_ID=f"{self.work.name}-w-manager", TEAMWORK_LOOK_SECONDS=look) as live:
            live.until(lambda: live.lists() >= 4)
            yield live


def upkeep(live, count=0, polls=15):
    """The `upkeep` lines of the heartbeat LIVE once COUNT of them are there or WAIT seconds passed, and POLLS polls more, which hold three looks."""
    found = lambda: [line for line in live.text().splitlines() if line.startswith("upkeep ")]
    live.until(lambda: len(found()) >= count, WAIT)
    live.polls(polls)
    return found()


def hours_case(work, cases):
    team = Team(work, ("redo-worker", "line-worker"))
    team.file("Carry a change", holder="redo-worker")
    # of its two hours redo-worker works 60 minutes and waits 30 on its run, and line-worker works 30 and waits 60; the first `fix` takes 30 minutes of the one's work, its whole wait and 10
    # idle minutes, which stay idle; a second change closed after its `fix` overlaps the first and adds nothing, and an approval alone makes no redo; the other's change, closed 12
    # minutes after its `fix`, takes those 12 minutes of its work and no more
    team.write("redo-worker", [*begun(120), *turn(120, 60), *ended(30)])
    team.write("line-worker", [*begun(120), *turn(120, 90), *ended(30)])
    team.judged("redo-worker", ("fix", 90), ("approve", 20))
    team.judged("redo-worker-second", ("fix", 80), number=2, closed=50)
    team.judged("line-worker", ("approve", 100), number=3)
    team.judged("line-worker-closed", ("fix", 120), number=4, closed=108)
    team.turns((40, True, "check-merge.py", 900, 1100), (50, True, "cargo", 600, 2000), (60, True, "check-merge.py", 0, 1100), (45, False, "other.py", 9000, 3600),
               (300, True, "cargo", 9000, 9000))
    # its seat's transcripts hold a reply of 4 dollars within the hours and one before them
    seat = team.sandbox.config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(team.sandbox.repository / ".claude" / "worktrees" / "redo-worker"))
    seat.mkdir()
    (seat / "s.jsonl").write_text("".join(json.dumps({"type": "assistant", "timestamp": stamp(at), "message": {"id": f"m{at}", "model": "claude-opus-5-6", "usage": {"input_tokens": 10**6}}}) + "\n" for at in (60, 180)))
    asked = team.sandbox.python(USE_SESSION, "hours", "2", pane="w1:p1")
    rows = asked.stdout.splitlines()
    cases.step("hours", rows[-1:] == ["team: work 20%, redo 30%, in line 10%, running 15%, idle 25% of 4.0 hours; its run that took most: `check-merge.py`, 0.6 hours"]
               and rows[:2] == ["redo-worker: worked 50%, waited 25%, idle 25% of 2.0 hours, 4.00 dollars by the public prices", "line-worker: worked 25%, waited 50%, idle 25% of 2.0 hours, no dollars read"]
               and "The week's usage cannot be read, so no share of it is shown." in rows, asked)


def look_case(work, cases):
    team = Team(work, ("redo-worker", "line-worker"))
    team.file("Carry a change", holder="redo-worker")
    team.write("redo-worker", worked(100))
    team.judged("redo-worker", ("fix", 150), ("approve", 41))  # 109 minutes: 60% of one worker's three hours, 30% of two workers'
    with team.heartbeat("redo") as live:
        small = upkeep(live)
        team.write("line-worker", worked(0))
        cases.step("look-none", not small and not upkeep(live), live.text())
        team.write("line-worker", worked(100))
        first = upkeep(live, 1)
        cases.step("look-redo", len(first) == 1 and re.match(r"upkeep redo took 30% of the team's last 3 hours: work 70%, redo 30%, in line 0%, running 0%, idle 0% of 6\.0 hours; "
                                                             r"load 10% of 10 cores · memory pressure normal · 33% of the disk free, 150 GB; mend that loss as upkeep\.md says", first[0]), live.text())
        team.judged("redo-worker", ("fix", 150), ("approve", 24))
        cases.step("look-same", upkeep(live) == first, live.text())
        team.judged("redo-worker", ("fix", 150))  # no verdict since, so it is done again until now
        grown = upkeep(live, 2)
        cases.step("look-grown", len(grown) == 2 and grown[1].startswith("upkeep redo took 4") and "% of the team's last 3 hours: " in grown[1], live.text())
    team.judged("redo-worker")
    team.write("line-worker", [*begun(240), *turn(240, 239)])
    team.turns((40, True, "check-merge.py", 7200, 6000), (45, False, "other.py", 9000, 600), (300, True, "cargo", 9000, 9000))  # the last ended before the look's hours
    with team.heartbeat("waits", look=10 ** 9) as live:  # no moment of the clock falls in the case, so a heartbeat that looked at its start would print the line
        cases.step("look-waits", not upkeep(live), live.text())
    with team.heartbeat("line") as live:
        own = upkeep(live, 1)
        cases.step("look-line", len(own) == 1 and own[0].startswith("upkeep in line took 33% of the team's last 3 hours: work 50%, redo 0%, in line 33%, running 17%, idle 0% of 6.0 hours; "
                                                                    "its run that took most: `check-merge.py`, 1.7 hours; load ") and "other repositories" not in own[0], live.text())
    team.turns((40, True, "check-merge.py", 7200, 600), (45, False, "other.py", 9000, 6000))
    with team.heartbeat("others") as live:
        theirs = upkeep(live, 1)
        cases.step("look-others", len(theirs) == 1 and theirs[0].startswith("upkeep in line took 33% ")
                   and "; other repositories ran 91% of the machine's hours, so order only your own runs; mend that loss" in theirs[0], live.text())


def look_lines(named, hours, shares, top=("check", 0.0), others=0, machine="the machine"):
    """The `upkeep` lines of a look at a team of HOURS whose percents of work, redo, in line, running and idle are SHARES, one worker and two runs standing for it, through the functions a
    heartbeat calls: TOP is this repository's run that took most with its hours, OTHERS the percent of the machine's run hours other repositories took, NAMED the shares named before."""
    work, redo, in_line, running, idle = (hours * 36 * percent for percent in shares)
    spent = {"one-worker": agent.spent([(0.0, "worked"), (work + redo, "waited"), (work + redo + in_line + running, "idle")], 0.0, hours * 3600, [(work, work + redo)])}
    logged = [{"repository": "here", "command": top[0], "waited": in_line, "ran": top[1] * 3600}, {"repository": "there", "command": "other", "waited": 0.0, "ran": top[1] * 3600 * others / (100 - others)}]
    return rules.upkeep_lines(rules.losses(spent, logged, "here"), machine, named)


def day_lines(day):
    named = {}
    return [" ".join(line.split()[:5]) for hours, *shares in day for line in look_lines(named, hours, shares)]


def filed_lines(tasks, old=()):
    """The `upkeep` lines for TASKS, {number: the files it covers}, filed ten minutes ago, each of OLD 61 minutes ago."""
    found = [{"number": int(number), "title": "A task", "body": replay_probe.BODY.replace("covers: `probe.py`", "covers: " + ", ".join(f"`{path}`" for path in covers)), "createdAt": stamp(61 if number in old else 10),
              "comments": [], "depends": [], "state": "open", "labels": [], "scope": "w", "parent": None} for number, covers in tasks.items()]
    return rules.join_lines(found, {task["number"]: task for task in found}, time.time(), set())


def situations_case(work, cases):
    wrong, parts = [], re.split(r"^## ", SITUATIONS.read_text(), flags=re.MULTILINE)[1:]
    for part in parts:
        records = json.loads(re.search(r"^records: `(.*)`$", part, re.MULTILINE)[1])
        look = records.get("look", {})
        printed = (look_lines(dict(look.pop("named", {})), **look) if look else []) + (filed_lines(records["filed"]) if "filed" in records else [])
        if printed != [line.strip() for line in part.splitlines() if line.startswith("    upkeep ")]:
            wrong.append((part.splitlines()[0], printed))
    cases.step("situations", len(parts) == 13 and not wrong, (len(parts), wrong))


def quiet_case(work, cases):
    quiet, busy = day_lines(QUIET_DAY), day_lines(BUSY_DAY)
    cases.step("quiet", quiet == [] and busy == ["upkeep redo took 42% of", "upkeep in line took 31%", "upkeep redo took 55% of"], (quiet, busy))


def batch_case(work, cases):
    team = Team(work, ("a-worker",))
    apart = [team.file(f"Build part {at} alone", [f"w/alone{at}.py"], holder="a-worker") for at in range(8)]
    with team.heartbeat("apart") as live:
        cases.step("batch-apart", not upkeep(live), live.text())
    for number in apart:
        team.sandbox.board("resolve", number, "--summary", "not planned: the probe is over", "--not-planned", pane="w1:p1")
    one, two = team.file("Mend the reader", ["w/reader.py", "w/fixtures/replay-reader.py", "w/alone.py"]), team.file("Mend the reader again", ["w/reader.py", "docs/reader.md"])
    three = team.file("Mend the page", ["docs/reader.md"])
    four, five = team.file("Mend the parser", ["src/parser.rs"]), team.file("Mend the parser again", ["src/parser.rs", "w/fixtures/replay-reader.py"])
    whole = team.file("Mend the writer", ["w/reader.py"])
    team.file("Mend a part of the writer", ["w/writer.py"], parent=whole)
    team.file("Mend the parked reader", ["w/reader.py"], holder="owner")
    with team.heartbeat("shared") as live:
        shared = upkeep(live, 1)
        cases.step("batch-shared", shared == [f"upkeep 8 tasks were filed within the hour, and these cover the same files: #{one} #{two} #{three} on docs/reader.md, w/reader.py; "
                                              f"#{four} #{five} on src/parser.rs; join each group into one stream as upkeep.md says, unless a bar the owner set keeps them apart"], live.text())
        team.file("Mend the reader once more", ["w/reader.py"])
        cases.step("batch-ninth", upkeep(live) == shared, live.text())
    eight = {str(number): ["w/reader.py"] for number in range(1, 9)}
    cases.step("batch-old", len(filed_lines(eight)) == 1 and not filed_lines(eight, old=("1",)), (filed_lines(eight), filed_lines(eight, old=("1",))))


def place_case(work, cases):
    team = Team(work, ("line-worker",))
    environment = {key: value for key, value in team.sandbox.environment.items() if key not in ("TEAMWORK_PLACE", "TEAMWORK_TURN", "CHECK_RUNNER")}
    environment |= {"TEAMWORK_PLACES": str(work / "places"), "PYTHONPATH": str(ROOT / "lib")}

    def holder(name):
        return subprocess.Popen([sys.executable, "-c", HOLDS, name], cwd=team.sandbox.repository, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=(work / f"{name}.err").open("w"), text=True)

    full = [holder(f"holder{at}.py") for at in range(policy.RUNNER_PLACES)]
    for one in full:
        one.stdout.readline()
    asked, waiter = time.monotonic(), holder("waiter.py")
    waited = replay_probe.until(lambda: "waits for one of" in (work / "waiter.py.err").read_text())
    time.sleep(2.5)  # the wait this case holds the place back for, and below the two seconds it holds the run in it, so that neither passes for the other;
    # each has a bound no load breaks from below, and one from above by this process's own clock, a second wide where a pipe's lag may shorten it
    replay_probe.own_time.finish(full[0], WAIT, "\n")
    entered, inside_at = waiter.stdout.readline(), time.monotonic()
    time.sleep(2)
    replay_probe.own_time.finish(waiter, WAIT, "\n")
    left = time.monotonic()
    for one in full[1:]:
        replay_probe.own_time.finish(one, WAIT, "\n")
    log = team.sandbox.config / "teamwork" / "turns" / ".log.jsonl"
    rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    own = [row for row in rows if row["command"] == "waiter.py"]
    cases.step("place-logged", waited and entered == "in\n" and len(own) == 1 and own[0].get("place") and "inside" not in own[0]
               and 2.4 <= own[0]["waited"] <= inside_at - asked + 0.1 and 1.9 <= own[0]["ran"] <= left - inside_at + 1
               and len(rows) == policy.RUNNER_PLACES + 1, (waited, entered, inside_at - asked, left - inside_at, rows))
    inner = replay_probe.write_text(work, "inner.py", INSIDE)
    turned = replay_probe.sh(sys.executable, USE_LANDING, "turn", "probe", "--", sys.executable, inner, cwd=team.sandbox.repository,
                             environment={**environment, "HERDR_PANE_ID": team.panes["line-worker"]}, check=False)
    light = replay_probe.sh(sys.executable, USE_LANDING, "turn", "machine", "--light", "--", sys.executable, replay_probe.write_text(work, "light.py", ""), cwd=team.sandbox.repository,
                            environment={**environment, "HERDR_PANE_ID": team.panes["line-worker"]}, check=False)
    checked = replay_probe.sh(sys.executable, "-c", HOLDS, "checked.py", cwd=team.sandbox.repository, environment={**environment, "CHECK_RUNNER": "1"}, input="\n", timeout=WAIT, check=False)
    barred = replay_probe.sh(sys.executable, "-c", HOLDS, "barred.py", cwd=team.sandbox.repository, input="\n", timeout=WAIT,
                            environment={**environment, "CLAUDE_CONFIG_DIR": replay_probe.write_text(work, "no-folder", "")}, check=False)  # a file where the log's folder would be made
    cases.step("place-barred", barred.returncode == 0 and barred.stdout == "in\n", (barred.returncode, barred.stderr[-300:]))
    rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    cases.step("place-silent", light.returncode == 0 and checked.returncode == 0 and [row.get("light") for row in rows if row["command"] == "light.py"] == [True]
               and not [row for row in rows if row["command"] == "checked.py"], (light.returncode, light.stderr[-300:], checked.stderr[-300:], rows))
    own, turn_rows, inside = ([row for row in rows if test(row)] for test in (lambda row: row["command"] == "waiter.py", lambda row: row["command"] == "inner.py" and not row.get("place"),
                                                                              lambda row: row.get("inside")))
    cases.step("place-inside", turned.returncode == 0 and len(turn_rows) == 1 and len(inside) == 1 and inside[0]["command"] == "inner.py" and 0 < inside[0]["ran"] <= turn_rows[0]["ran"],
               (turned.returncode, turned.stderr[-300:], rows))
    if not (own and turn_rows and inside):
        return
    # the same lines with minutes for their seconds: of its two hours line-worker works 30 minutes and waits 60 on its run, 30 of them for a place and 10 for one inside a turn
    own[0].update(waited=1800, ran=600)
    turn_rows[0].update(waited=0, ran=3600)
    inside[0].update(waited=600, ran=3000)
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))
    team.write("line-worker", [*begun(120), *turn(120, 90), *ended(30)])
    asked = team.sandbox.python(USE_SESSION, "hours", "2", pane="w1:p1")
    others = rules.losses({}, [*rows, {**turn_rows[0], "repository": "another"}], turn_rows[0]["repository"])["others"]  # an hour of another repository beside 70 minutes here
    cases.step("place-hours", asked.stdout.splitlines()[-1:] == ["team: work 25%, redo 0%, in line 33%, running 17%, idle 25% of 2.0 hours; its run that took most: `inner.py`, 1.0 hours"]
               and others == 46, (others, asked))


def limit_case(work, cases):
    team = Team(work, ("line-worker",))
    repository = team.sandbox.repository
    environment = {key: value for key, value in team.sandbox.environment.items() if key not in ("TEAMWORK_PLACE", "TEAMWORK_TURN", "CHECK_RUNNER")}
    environment |= {"TEAMWORK_PLACES": str(work / "places"), "PYTHONPATH": str(ROOT / "lib"), "HERDR_PANE_ID": team.panes["line-worker"]}
    busy = pathlib.Path(replay_probe.write_text(work, "busy", ""))  # outside the repository, so the code stays the same when it goes
    slow = replay_probe.write_text(work, "slow.py", "import pathlib, sys\nsys.exit(1 if pathlib.Path(sys.argv[1]).exists() else 0)\n")
    own = replay_probe.write_text(work, "own.py", "import pathlib, sys\nsys.exit(0 if sys.argv[1:] or pathlib.Path('mended').exists() or pathlib.Path.cwd().name == 'below' else 1)\n")

    def run(*command, folder=repository):
        return replay_probe.sh(sys.executable, USE_LANDING, "turn", "probe", "--", sys.executable, *command, cwd=folder, environment=environment, check=False).returncode

    def read():
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    log = team.sandbox.config / "teamwork" / "turns" / ".log.jsonl"
    (repository / "below").mkdir()  # an empty folder, which git does not see
    codes = [run(own), run(own, "oth\udcff"), run(own, folder=repository / "below"), run(slow, busy)]  # the same program passes with other arguments, here one that is no text, or in another folder, which mends nothing
    busy.unlink()
    codes.append(run(slow, busy))
    (repository / "mended").write_text("")  # the mend: the folder's code is another now
    codes.append(run(own))
    rows = read()
    found = [(cause, command) for _day, cause, _seconds, command in rules.lost(rows, str(repository))]
    cases.step("limit-read", codes == [1, 0, 0, 1, 0, 0] and [(row["command"], row.get("exit")) for row in rows] == [("own.py", 1), ("own.py", 0), ("own.py", 0), ("slow.py", 1), ("slow.py", 0), ("own.py", 0)]
               and rows[3].get("tree") and len({row["tree"] for row in rows[:5]}) == 1 and rows[0]["tree"] != rows[5].get("tree") and rows[0].get("args") == rows[5].get("args") and len({row.get("args") for row in rows[:3]}) == 3
               and found == [("fault", "own.py"), ("limit", "slow.py")], (codes, found, rows))
    if len(rows) != 6:
        return
    del rows[2]
    kept = replay_probe.sh(sys.executable, "-c", KEPT, cwd=repository, environment=environment, check=False)
    failed, gave = read()[-2:]
    cases.step("limit-why", kept.returncode == 0 and (failed["command"], failed.get("exit"), failed.get("why"), failed.get("tree")) == ("check.py", 3, "7\n8\n" + "x" * 596, "named")
               and (gave.get("stopped"), gave.get("gave")) == (True, True) and [cause for _day, cause, _seconds, _command in rules.lost([failed, gave], str(repository))] == ["fault"], (kept.stderr[-300:], failed, gave))
    flag = work / "begun"
    waits = replay_probe.write_text(work, "waits.py", "import pathlib, sys, time\nflag = pathlib.Path(sys.argv[1])\nif not flag.exists():\n    flag.write_text('')\n    time.sleep(60)\n")
    cut = subprocess.Popen([sys.executable, USE_LANDING, "turn", "probe", "--", sys.executable, waits, flag], cwd=repository, env=environment)
    replay_probe.until(flag.exists)
    cut.terminate()  # as a caller's own limit ends it
    ends = [replay_probe.ended(cut, 30), run(waits, flag)]
    cases.step("limit-signal", ends == [143, 0] and [row.get("exit") for row in read()[-2:]] == ends and [cause for _day, cause, _seconds, _command in rules.lost(read()[-2:], str(repository))] == ["limit"], (ends, read()[-2:]))
    # the same lines with minutes for their seconds, and more made of them: a second failure of the fault, which waited; a second repeat of the limit's; a run its turn stopped; one that
    # left as `timeout` does; a fault of the day before; one that gave way; one of another repository; and a failure and a pass from before the log kept a tree
    own_failed, _other, slow_failed, slow_passed, _mended = rows
    own_failed.update(ran=1800)
    slow_failed.update(ran=1200)
    slow_passed.update(waited=600)
    more = {"again": dict(own_failed, waited=900, ran=600), "later": dict(slow_passed, waited=6000), "stopped": dict(slow_failed, stopped=True, exit=None, tree="another", ran=600),
            "timed": dict(slow_failed, exit=124, tree="a third", ran=1200), "before": dict(own_failed, at=stamp(25 * 60), tree="a fourth", ran=1080),
            "gave": dict(slow_failed, stopped=True, exit=None, gave=True, tree="a fifth", ran=3000), "theirs": dict(slow_failed, repository="another", tree="a sixth", ran=3000),
            "bare": dict(slow_failed, tree=None, ran=480), "bare again": dict(slow_passed, tree=None)}
    log.write_text("".join(json.dumps(row) + "\n" for row in (more["before"], rows[0], more["again"], *rows[1:4], more["later"], rows[4], *(more[name] for name in ("stopped", "timed", "gave", "theirs", "bare", "bare again")))))
    team.write("line-worker", [*begun(120), *turn(120, 90), *ended(30)])
    asked = team.sandbox.python(USE_SESSION, "hours", "30", pane="w1:p1")
    today, yesterday = own_failed["at"][:10], more["before"]["at"][:10]
    cases.step("limit-hours", [line for line in asked.stdout.splitlines() if line.startswith("lost ")] == [
        f"lost {yesterday}: fault 0.3 hours in 1 run", f"lost {today}: limit 1.0 hours in 3 runs, fault 0.8 hours in 3 runs"] and asked.stdout.splitlines()[-1].startswith("team: "), asked)
    replay_probe.write_text(repository, "tracked", "1\n")
    team.sandbox.git("add", "tracked", cwd=repository)
    team.sandbox.git("commit", "-q", "-m", "a tracked file", cwd=repository)
    (repository / "mended").unlink()

    def mark():
        return replay_probe.sh(sys.executable, "-c", "import turns\nprint(turns.tree())", cwd=repository / "below", environment=environment).stdout.strip()
    marks = [mark()]
    for path, text in (("loose", "1"), ("loose", "22"), ("loose", "33"), ("tracked", "2\n"), ("tracked", "1\n")):
        (repository / path).write_text(text)
        marks.append(mark())
    (repository / "loose").unlink()
    marks.append(mark())
    clean, new, grown, rewritten, edited, back, gone = marks
    cases.step("limit-tree", clean == gone == team.sandbox.git("rev-parse", "HEAD", cwd=repository).strip() and len({clean, new, grown, rewritten, edited}) == 5 and back == rewritten, marks)


CASES = {"place": place_case, "limit": limit_case, "hours": hours_case, "look": look_case, "quiet": quiet_case, "batch": batch_case, "situations": situations_case}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in CASES):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    cases = replay_probe.Cases("team losses")
    with replay_probe.scratch("team-losses-") as work:
        CASES[args[1]](work, cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
