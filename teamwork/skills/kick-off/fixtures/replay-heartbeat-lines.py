#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the lines a manager's heartbeat once printed to no purpose, on a scratch repository with a git board and landing and the fake herdr, with the real heartbeat
monitor run as the manager for a set number of polls, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS` or `FAIL`; exit 1 on any fail.
Each case is a class of line found in past managers' transcripts (#1202):
- idle-again, blocked-again: a worker that goes back to idle, or to the same prompt, after working is named again, since each return is news to the manager; a countdown or a footer hint that comes and goes in the prompt does not make it a new line
- probe-quiet: a session with no `-worker` or `-sentinel` name, such as a worker's `probe-end-manager-49609`, gets no `idle` or `blocked` line
- blocked-prompt, blocked-empty: a blocked pane names its prompt's choices; one showing an empty input under a banner gets no line
- merged-later: a merged change is not named while its worker holds an open task, and the worker's `idle` line is named once
- merged-nothing-open: a merged change is named once its worker holds nothing open, and then without an `idle` line beside it, on a blocked pane with no prompt too
- unapproved: a merged change record with no approve verdict, as a hand-written one is, gets an `unapproved` line, the change use-landing merged none
- accepted: `use-landing.py accept` by the manager, quoting words the owner typed in its session, ends that change's `unapproved` line and no other's; a worker,
  a sentinel, a session in no team,
  invented or no words, or a change a judge approved or that never merged are refused, each naming why; the record keeps the words, who and when
- idle-waits: no `idle` line for a worker whose tasks wait on an open task or on an answer, whose `answer` line is its line
- idle-background: no `idle` line while the worker's transcript shows a background command still running
- idle-moved: nor while it shows a command moved to the background after printing output, however it was moved, while output that only quotes the move's words starts nothing
- idle-failed-call: a failed command, whose record holds its error as text, leaves its worker idle
- idle-agent: no `idle` line while the transcript shows an agent started, or resumed by a message, and not ended, while one that ran in the foreground, whose result says completed, leaves its worker idle
- idle-agent-waits: nor after the notice that the agent stopped to wait on its own background work, though it says completed, until its last notice, a message of its own or an hour, while a queue's removal of an old notice ends no resumed agent
- idle-monitor: nor while it shows a monitor or a workflow started and not ended, an event of the monitor ending nothing, whatever its output quotes, while its expiry, time-out, stop, or its socket's close, refusal or oversized frame, or either's ending status, in a note listing several tasks or after another note too, leaves the worker idle
- feed-steps: no `feed` line for a worker's `REPORTED: criteria at` or `REPORTED: task filed`
- feed-own: no `feed` line for a report this manager posted through use-board.py
- parked-task-silent: a task the owner parked, by `decide --by owner --holders owner`, gets no `route` line, no `idle` line naming it, and no `rebalance` line,
  in a worker's queue, for the queue that waits on it, or for a file another task shares with it; each returns once the owner's word unparks it

Each group of cases runs at once in a scratch repository of its own, a process each, and each heartbeat of `idle-monitor` in one of its own, so the longest
alone sets the wall time; then it prints `PASS` or `FAIL`, each failing group's last lines and `FAIL <group>` before it.

usage: replay-heartbeat-lines.py [--verbose] [--case <group>]   (a group: prompts, landing, transcript, notices, feed, parked-task-silent)
With a group, only its cases run, each printed. `--verbose` prints each use-board.py call and its output on stderr, running the groups one by one."""
import concurrent.futures
import json
import pathlib
import shlex
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
USE_LANDING = SCRIPTS / "use-landing.py"
PROMPT = "Do you want to proceed?\n❯ 1. Yes\n  2. No\nEsc to cancel"
# a prompt whose countdown and footer change at each read, as Claude Code's own does
COUNTDOWN = ("│ Dangerous rm operation in `rm $M/$f.md`\n⚠ Claude Code will automatically deny this request in {left}, to avoid blocking\nDo you want to proceed?\n"
             "❯ 1. Yes\n  2. No\n{hint}")
HINTS = (("1:35", "Esc to cancel"), ("0:35", "Esc to cancel · Tab to amend · ctrl+x ctrl+k twice to stop background agents"))
POLLS = 12  # a flipping agent returns about every four polls, so twelve show each return twice
VERBOSE = False
manager = replay_probe.agent("x-manager", 1, "working")


class Team:
    def __init__(self, work):
        self.work, self.sandbox = work, replay_probe.Sandbox(work, [manager])

    def use(self, *argv, pane="w1:p1"):
        done = self.sandbox.python(SCRIPTS / "use-board.py", *argv, pane=pane)
        if VERBOSE:
            print(f"$ use-board.py {' '.join(map(str, argv))}\n{done.stdout}{done.stderr}", file=sys.stderr)
        return done.stdout.strip()

    def owner_holds(self, task, holders, said):
        """The owner's word SAID, typed in the manager's session, setting TASK's holders to HOLDERS."""
        owner, words = self.sandbox.decider("owner", said, manager="x-manager")
        done = self.sandbox.python(SCRIPTS / "use-board.py", "decide", task, "--decision", "set who holds this task", "--holders", holders, *words, pane="w1:p1", **owner)
        if done.returncode:
            sys.exit(f"replay-heartbeat-lines: decide: {done.stderr.strip()}")

    def file(self, title, holder=None, depends=(), text="Probe the heartbeat.\n"):
        body = replay_probe.write_text(self.work, "body.md", text)
        number = self.use("file", "--title", title, "--body", body, "--depends", " ".join(depends)).rsplit("/", 1)[-1].removesuffix(".json")
        if holder:
            self.use("hold", number, "--holders", holder)
        return number

    def herdr(self, read=""):
        """A herdr that runs READ, a shell line, before it passes each call to the fake herdr, which checks and answers it."""
        replay_probe.write_text(self.sandbox.bin, "herdr", f'#!/bin/sh\n{read}\nexec "{replay_probe.FAKE_HERDR / "herdr"}" "$@"\n').chmod(0o755)

    def heartbeat(self, *agents, polls=3):
        """The lines the manager's monitor printed in POLLS polls with AGENTS live beside it, and its exit when not 0."""
        self.sandbox.herdr([manager, *agents])
        done = self.sandbox.python(replay_probe.MONITOR, "--polls", polls, pane="w1:p1", timeout=120, TEAMWORK_MONITOR_POLL="0.1")
        return done.stdout.splitlines() + ([] if done.returncode == 0 else [f"exit {done.returncode}: {done.stderr}"])


def about(output, name):
    return [line for line in output if name in line]


def monitor_cases(team, cases):
    count = team.work / "reads"
    # each read of the counting pane shows the next countdown and footer, through the fake herdr, which still checks the call
    team.herdr(f'if [ "$1 $2 $3" = "agent read w1:p8" ]; then\n  "{replay_probe.FAKE_HERDR / "herdr"}" "$@" > /dev/null || exit 1\n  echo x >> "{count}"\n'
               + "".join(f'  [ $(( $(wc -l < "{count}") % 2 )) = {at % 2} ] && printf %s {shlex.quote(COUNTDOWN.format(left=left, hint=hint))} && exit 0\n'
                         for at, (left, hint) in enumerate(HINTS, 1)) + "fi")
    team.file("Probe a held task", holder="flap-worker")
    out = team.heartbeat(replay_probe.agent("flap-worker", 2, "idle", flip=True, period=4), replay_probe.agent("again-worker", 7, "blocked", screen=PROMPT, flip="blocked", period=4),
                         replay_probe.agent("probe-end-manager-1", 3, "idle"), replay_probe.agent("probe-prompt", 4, "blocked", screen=PROMPT),
                         replay_probe.agent("empty-worker", 5, "blocked", screen="❯ \n\n  Update installed · restart to apply"),
                         replay_probe.agent("prompt-worker", 6, "blocked", screen=PROMPT), replay_probe.agent("count-worker", 8, "blocked", screen=PROMPT), polls=POLLS)
    (team.sandbox.bin / "herdr").unlink()
    cases.step("idle-again", len(about(out, "idle flap-worker")) >= 2, "\n".join(out))
    counted = about(out, "blocked count-worker")
    cases.step("blocked-again", len(about(out, "blocked again-worker")) >= 2 and len(counted) == 1 and "1. Yes" in counted[0] and "in …" in counted[0]
               and count.read_text().count("x") >= 2, "\n".join(out))
    cases.step("probe-quiet", not about(out, "probe-"), "\n".join(about(out, "probe-")))
    cases.step("blocked-empty", not about(out, "empty-worker"), "\n".join(about(out, "empty-worker")))
    cases.step("blocked-prompt", any("blocked prompt-worker" in line and "1. Yes" in line and "Esc to cancel" in line for line in out), "\n".join(out))


def line_cases(team, cases):
    sandbox = team.sandbox
    busy = team.file("Probe a free task", holder="m-worker")
    sandbox.git("switch", "-q", "-c", "m-worker")
    sandbox.git("commit", "-q", "--allow-empty", "-m", "the probe change")
    sandbox.git("switch", "-q", "main")
    change = sandbox.python(USE_LANDING, "change", "m-worker", "Probe a change", replay_probe.write_text(team.work, "change.md", "Probe it.\n")).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
    sandbox.python(SCRIPTS / "use-landing.py", "verdict", "--change", change, "--head", sandbox.git("rev-parse", "m-worker").strip(), "--base", sandbox.git("rev-parse", "main").strip())
    merged = sandbox.python(USE_LANDING, "merge", change, sandbox.git("rev-parse", "m-worker").strip())
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    cases.step("merged-later", not about(out, "merged") and len(about(out, "idle m-worker")) == 1, "\n".join([merged.stdout + merged.stderr] + out))
    team.use("hold", busy, "--holders", "")  # the worker's task is done
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    stuck = team.heartbeat(replay_probe.agent("m-worker", 2, "blocked", screen="❯ \n\n  Update installed"))  # no prompt on a blocked pane hides nothing
    cases.step("merged-nothing-open", len(about(out, f"merged #{change} by m-worker: it holds nothing open")) == 1 and not about(out, "idle m-worker")
               and len(about(stuck, f"merged #{change}")) == 1, "\n".join(out + ["--"] + stuck))
    folder, hand = sandbox.repository / ".teamwork" / "changes", int(change) + 1
    record = json.loads((folder / f"{change}.json").read_text())
    (folder / f"{hand}.json").write_text(json.dumps({**record, "number": hand, "verdicts": [{**record["verdicts"][0], "verdict": "fix"}]}))
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    other = hand + 1
    (folder / f"{other}.json").write_text(json.dumps({**record, "number": other, "verdicts": []}))
    cases.step("unapproved", len(about(out, f"unapproved #{hand}:")) == 1 and f"use-landing.py accept {hand} --owner-said" in about(out, f"unapproved #{hand}:")[0] and not about(out, f"unapproved #{change}:"), "\n".join(out))
    owner, words = sandbox.decider("owner", "let that merge stand", manager="x-manager")
    forged = ["--owner-said", replay_probe.write_text(team.work, "forged.txt", "the owner never said this\n")]
    accept = lambda number, said, **who: sandbox.python(USE_LANDING, "accept", number, *said, pane="w1:p1", **who)
    said = words[words.index("--owner-said"):][:2]
    refused = [accept(hand, forged, **owner), accept(change, said, **owner), sandbox.python(USE_LANDING, "accept", hand, *said, pane="w1:p2", claude=["--name", "m-worker"]),
               accept(hand, ["--owner-said", replay_probe.write_text(team.work, "empty.txt", "\n")], **owner)]
    shut = other + 1  # abandoned, so never merged
    (folder / f"{shut}.json").write_text(json.dumps({**record, "number": shut, "verdicts": [], "mergedAt": None}))
    refused += [accept(shut, said, **owner), sandbox.python(USE_LANDING, "accept", hand, *said, pane="w1:p2", claude=["--name", "m-sentinel"]),
                sandbox.python(USE_LANDING, "accept", hand, *said, pane="w1:p2", claude=["--name", "probe"]), accept(hand, [], **owner)]
    why = ["no words the owner typed", "nothing to accept", f"may not write an accept on change {hand}", "an acceptance quotes the owner's words",
           "nothing to accept", "(sentinel) may not write an accept", "(in no team) may not write an accept", "--owner-said"]
    done = accept(hand, said, **owner)
    kept = json.loads((folder / f"{hand}.json").read_text()).get("accepted", {})
    (folder / f"{shut}.json").unlink()
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    cases.step("accepted", all(run.returncode in (1, 2) and words in run.stderr for run, words in zip(refused, why, strict=True)) and not done.returncode
               and kept.get("said") == "let that merge stand" and kept.get("by") == "x-manager" and kept.get("at") and not about(out, f"unapproved #{hand}:")
               and len(about(out, f"unapproved #{other}:")) == 1, "\n".join([run.stderr for run in refused] + [done.stdout + done.stderr] + out))

    first = team.file("Probe a task others wait on", holder="o-worker")
    waits = team.file("Probe a waiting task", holder="w-worker", depends=[first])
    asks = team.file("Probe an asking task", holder="a-worker")
    team.use("comment", asks, "--blocked", "which way?", pane="w1:p3")
    waiting = [replay_probe.agent("w-worker", 2, "idle"), replay_probe.agent("a-worker", 3, "idle"), replay_probe.agent("o-worker", 4, "working")]
    out = team.heartbeat(*waiting)
    cases.step("idle-waits", not about(out, "idle w-worker") and not about(out, "idle a-worker") and about(out, f"answer #{asks}") and waits, "\n".join(out))



BACKGROUND = replay_probe.agent("b-worker", 2, "idle", agent_session={"value": "sess1"})


def tool_records(*pairs):
    """A transcript's records: a block that answers no tool call, then per pair of PAIRS a call of its tool NAME and its result, CONTENT and RESULT."""
    written = [{"type": "user", "message": {"content": [{"type": "text", "text": "go on"}]}}]
    for number, (name, content, result) in enumerate(pairs):
        written += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{number}", "name": name, "input": {}}]}},
                    {"type": "user", "toolUseResult": result, "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{number}", "content": content}]}}]
    return written


def harness(team):
    """The transcript of BACKGROUND, a worker TEAM's board names as a task's holder."""
    transcript = team.sandbox.config / "projects" / "p" / "sess1.jsonl"
    transcript.parent.mkdir(parents=True)
    team.file("Probe a task a harness runs", holder="b-worker")
    return transcript


def transcript_cases(team, cases):
    transcript = harness(team)

    started = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {}}]}},
               {"type": "user", "toolUseResult": {"backgroundTaskId": "abc"}, "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "Command running in background with ID: abc"}]}}]
    transcript.write_text("".join(json.dumps(record) + "\n" for record in started))
    background = BACKGROUND
    running = team.heartbeat(background)
    replayed = {"type": "api-request-blob", "message": {"content": started[0]["message"]["content"] + started[1]["message"]["content"]}}  # a request blob repeats old tool results
    with transcript.open("a") as out:
        out.write(json.dumps({"type": "queue-operation", "content": "<task-id>abc</task-id><status>completed</status>"}) + "\n" + json.dumps(replayed) + "\n")
    ended = team.heartbeat(background)
    cases.step("idle-background", not about(running, "idle b-worker") and len(about(ended, "idle b-worker")) == 1, "\n".join(running + ["--"] + ended))

    def said(content, **result):
        record = {"type": "user", "toolUseResult": result, "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": content}]}}
        transcript.write_text("".join(json.dumps(record) + "\n" for record in (started[0], record)))
        return about(team.heartbeat(background), "idle b-worker")

    moved = [line for flag in ({"timedOutAfterMs": 600000}, {"backgroundedToDeliverMessage": True}, {"backgroundedByUser": True})
             for line in said("built 3 of 9\nCommand was moved to the background (ID: abc)", stdout="built 3 of 9", backgroundTaskId="abc", **flag)]
    printed = said("Command was moved to the background (ID: abc)", stdout="Command was moved to the background (ID: abc)")  # a command's own output that says so starts nothing
    cases.step("idle-moved", not moved and len(printed) == 1, "\n".join(moved + ["--"] + printed))

    def records(*pairs):
        transcript.write_text("".join(json.dumps(record) + "\n" for record in tool_records(*pairs)))
        return about(team.heartbeat(background), "idle b-worker")

    failed = records(("Bash", "Exit code 1", "Error: Exit code 1"))
    cases.step("idle-failed-call", len(failed) == 1, "\n".join(failed))
    started_agent = records(("Agent", "agentId: a1 (internal)", {"status": "async_launched", "agentId": "a1"}))
    resumed = records(("SendMessage", '{"success": true, "resumedAgentId": "a1"}', {}))
    foreground = records(("Agent", "The report.\nagentId: a1 (internal)", {"status": "completed", "agentId": "a1"}))
    cases.step("idle-agent", not started_agent and not resumed and len(foreground) == 1, "\n".join(started_agent + ["--"] + resumed + ["--"] + foreground))

    def after(*texts, pairs=(), then=()):
        written = tool_records(("Agent", "agentId: a1 (internal)", {}), *pairs) + [{"type": "user", "message": {"content": text}} for text in texts] + list(then)
        transcript.write_text("".join(json.dumps(record) + "\n" for record in written))
        return about(team.heartbeat(background), "idle b-worker")

    def notice(summary, name="probe", result=""):
        return f'<task-notification>\n<task-id>a1</task-id>\n<status>completed</status>\n<summary>Agent "{name}" {summary}</summary>\n<result>{result}</result>\n</task-notification>'

    waiting = notice("is waiting on its own background work")
    still = after(waiting)
    handed = 'Another Claude session sent a message:\n<agent-message from="a1">\n[Subagent hand-back] The report.\n</agent-message>'
    phrase = "is waiting on its own background work"
    over = [after(waiting, last) for last in (notice("finished"), handed, '<agent-message from="a1">\nThe report.\n</agent-message>',
                                              notice("finished", result=f"{phrase}</summary>"), notice("finished", name=phrase))]
    quoted = after(waiting, handed.replace('"a1"', '"a2"'))
    running = after(handed)  # only a waiting agent ends by its message: a running one ends by its notice
    again = ("SendMessage", '{"success": true, "resumedAgentId": "a1"}', {})
    removed = after(pairs=[again], then=[{"type": "queue-operation", "operation": "remove", "content": notice("finished")}])
    midturn = after(waiting, then=[{"type": "queue-operation", "operation": "remove", "content": handed.split("\n", 1)[1]}])  # a message read mid-turn leaves only this
    old = after(then=[{"type": "user", "timestamp": "2020-01-01T00:00:00.000Z", "message": {"content": waiting}}])
    cases.step("idle-agent-waits", not any((still, quoted, running, removed)) and all(len(lines) == 1 for lines in (*over, midturn, old)),
               f"waiting: {still}; another's message: {quoted}; running one's message: {running}; removed notice: {removed}; ended: {over}; read mid-turn: {midturn}; expired: {old}")


def notified(tool, *notes):
    """The `idle b-worker` lines of a heartbeat over a transcript in which the worker started TOOL, then NOTES came, in a scratch repository of its own."""
    with replay_probe.scratch("heartbeat-notice-") as work:
        team = Team(work)
        written = tool_records((tool, "started", {"taskId": "abc"}))
        written += [{"type": "queue-operation", "content": f"<task-notification>\n<task-id>abc</task-id>\n{note}\n</task-notification>"} for note in notes]
        harness(team).write_text("".join(json.dumps(record) + "\n" for record in written))
        return about(team.heartbeat(BACKGROUND), "idle b-worker")


def notice_cases(cases):
    def told(event, summary="wait"):
        return f'<summary>Monitor event: "{summary}"</summary>\n<event>{event}</event>'

    event = told("<status>completed</status> [Monitor expired after 1m] </summary>\n<event>[Monitor expired after 1m]", "<status>completed</status>")
    # an ordinary event may open with a bracket, or quote a notice after its own text
    ordinary = [told(line) for line in ("[binary frame, 9 bytes]", "[info] tick", "tick [Monitor expired after 1m]")]
    still = [("Monitor",), ("Monitor", event, *ordinary), ("Workflow",)]
    ended = [("Monitor", event, told(f"[{end}]")) for end in (
        "Monitor expired after 30m", "Monitor timed out", "Monitor stopped", "Monitor stopped \u2014 too much output (2 events suppressed over 30s)",
        "WebSocket closed: 1000", "WebSocket upgrade rejected: HTTP 403", "Dropped 2097152-byte frame (exceeds 1048576); closing")]
    ended += [("Workflow", f"<status>{status}</status>\n<summary>ended</summary>") for status in ("completed", "failed", "killed", "stopped")]
    ended += [("Monitor", "<task-id>def</task-id>\n<task-id>__orphan_summary__:shell</task-id>\n<status>stopped</status>"),
              ("Monitor", told("tick") + "\n</task-notification>\n<task-notification>\n<task-id>abc</task-id>\n<status>completed</status>")]
    heard = list(concurrent.futures.ThreadPoolExecutor(len(still + ended)).map(lambda call: notified(*call), still + ended))
    busy, idle = [line for lines in heard[:len(still)] for line in lines], heard[len(still):]
    cases.step("idle-monitor", not busy and all(len(lines) == 1 for lines in idle), "\n".join(busy + ["--"] + [str(lines) for lines in idle]))


def feed_cases(team, cases):
    sandbox = team.sandbox
    root = team.file("Probe a root the worker reports on", holder="r-worker")
    sandbox.herdr([manager, replay_probe.agent("r-worker", 9, "working")])
    with sandbox.monitor("w1:p1", 200, team.work / "feed.log") as live:
        # a first read feeds nothing old, and a manager's poll lists the sessions once, and once more before a line, so a third list opens its second poll at the latest
        live.until(lambda: live.lists() >= 3)
        for line in ("criteria at 0123abc", "task filed", "landed in the probe change"):
            team.use("comment", root, "--reported", line, pane="w1:p9")
        mine = team.use("comment", root, "--reported", "the manager's own note")
        settled = live.polls(2)  # two whole polls read every comment above; the monitor is ended on leaving
    fed = [line for line in live.text().splitlines() if line.startswith("feed ")]
    said = " ".join(fed) + ("" if settled else " ended before two polls")
    cases.step("feed-steps", "landed in the probe change" in said and "criteria at" not in said and "task filed" not in said and settled, live.text())
    cases.step("feed-own", fed and all(line.startswith(f"feed #{root} ") for line in fed) and "own note" not in said and mine, live.text())


def parked_cases(team, cases):
    covered = "Probe the heartbeat. covers: `probe/shared.py`\n"
    free = team.file("Probe a task nobody holds", text=covered)
    sharing = team.file("Probe a task sharing a file", holder="s-worker", depends=[free], text=covered)
    kept = team.file("Probe a task its worker keeps", holder="k-worker")
    first = team.file("Probe a first task", holder="o-worker")
    queue = [team.file(f"Probe a queued task {place}", holder="q-worker", depends=[first]) for place in "abc"]
    waiting = team.file("Probe an unheld waiting task", depends=[first])
    asking = team.file("Probe an unheld asking task")
    team.use("comment", asking, "--blocked", "which way?", "--asks", "owner", "--option", "ok: this", "--option", "no: that")
    for place in "abc":
        team.file(f"Probe a started task {place}", holder="o-worker")
    agents = [replay_probe.agent(name, tab, status) for tab, (name, status) in enumerate((("k-worker", "idle"), ("o-worker", "working"), ("q-worker", "working"), ("s-worker", "working")), 2)]

    def seen():
        out = team.heartbeat(*agents)
        return [bool(about(out, f"route #{free} ")), bool(about(out, f"holds #{kept};")), bool(about(out, "rebalance q-worker")),
                bool(about(out, f"rebalance #{sharing} waits"))], out

    def quiet(out):
        """No route line for a held task, an unheld one that waits on a task or on the owner's answer, and no queue line for tasks that wait on nothing."""
        return not any(about(out, f"route #{task} ") for task in (sharing, first, waiting, asking)) and not about(out, "rebalance o-worker")

    before, first_out = seen()
    for task, holders in ((free, "owner"), (kept, "owner"), (queue[0], "owner")):
        team.owner_holds(task, holders, "hold this, do not start")
    parked, parked_out = seen()
    team.owner_holds(queue[0], "q-worker", "start the queued one")
    team.owner_holds(first, "owner", "hold the one they wait on")
    behind = about(team.heartbeat(*agents), "rebalance q-worker")
    for task, holders in ((free, ""), (kept, "k-worker"), (first, "o-worker")):
        team.owner_holds(task, holders, "start it now")
    after, after_out = seen()
    cases.step("parked-task-silent", all(before) and not any(parked) and not behind and all(after) and all(map(quiet, (first_out, parked_out, after_out))),
               f"route, idle, queue, shared seen before {before} {first_out} parked {parked} {parked_out} behind {behind} after {after} {after_out}")


GROUPS = {"prompts": monitor_cases, "landing": line_cases, "transcript": transcript_cases, "notices": notice_cases, "feed": feed_cases, "parked-task-silent": parked_cases}


def main(args):
    global VERBOSE
    words = [argument for argument in args if argument != "--verbose"]
    if words and (words[0] != "--case" or len(words) != 2 or words[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, f"no group {words[1]}" if words[:1] == ["--case"] and len(words) == 2 else replay_probe.misfit(words))
    VERBOSE = "--verbose" in args
    # each call printed goes to this process's stderr, so `--verbose` runs the groups one by one here
    if not words and not VERBOSE:
        return replay_probe.run_every(__file__, "--case", list(GROUPS))
    cases = replay_probe.Cases()
    for name in words[1:] or GROUPS:
        if name == "notices":
            notice_cases(cases)
        else:
            with replay_probe.scratch("heartbeat-lines-") as work:
                GROUPS[name](Team(work), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
