#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the lines a manager's heartbeat once printed to no purpose, with a git board, the fake herdr and the real heartbeat for a set number of polls, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-heartbeat-lines.py [--verbose] [--case <group>]   (a group: prompts, landing, transcript, stopped, notices, feed, parked-task-silent)

`--verbose` prints each use-board.py call on stderr and runs the groups one by one.
- idle-again, blocked-again: a worker back to idle, or to the same prompt, is named again; a countdown or footer that changes is no new line
- probe-quiet: a session with no `-worker` name gets no line
- blocked-prompt, blocked-empty: a blocked pane names its prompt's choices; an empty input gets no line
- merged-later: a merged change is not named while its worker holds an open task
- merged-nothing-open: it is named once the worker holds none, with no `idle` line beside it
- unapproved: a merged change with no approve verdict gets an `unapproved` line
- accepted: `accept` by the manager with the owner's words ends that line alone; any other caller, words or change is refused
- idle-waits: no `idle` line for a worker whose tasks wait on a task or an answer
- idle-background, idle-moved: nor while a background command runs, however it was moved there; output that only quotes the move starts nothing
- idle-stopped: the `idle` line of a worker whose last turn a person ended by Esc says so, and to tell the owner
- idle-failed-call: a failed command leaves its worker idle
- idle-agent: no `idle` line while an agent started or resumed has not ended
- idle-agent-waits: nor while an agent waits on its own background work, until its last notice, a message or an hour
- idle-monitor: nor while a monitor or workflow has not ended, whatever its output quotes
- idle-monitor-newer: its end is heard in the words Claude Code 2.1.357 has for one too
- feed-steps, feed-own: no `feed` line for a worker's routine report or the manager's own
- feed-succeeded: nor for the own report of a manager that succeeded another, which signs as it was started, `<name>-next`
- titles-bad-byte: a transcript with a byte that is no UTF-8 still gives its titles
- asker-succeeded: an answer to such a manager's question, or to one of the manager before it, does not call its asker closed
- parked-task-silent: a task the owner parked gets no `route`, `idle` or `rebalance` line until the owner unparks it"""
import concurrent.futures
import json
import pathlib
import shlex
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import policy  # noqa: E402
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
        owner, words = self.sandbox.decider("owner", said, manager="x-manager")
        done = self.sandbox.python(SCRIPTS / "use-board.py", "decide", task, "--decision", "set who holds this task", "--holders", holders, *words, pane="w1:p1", **owner)
        if done.returncode:
            sys.exit(f"replay-heartbeat-lines: decide: {done.stderr.strip()}")

    def file(self, title, holder=None, depends=(), text="Probe the heartbeat.\n"):
        return self.sandbox.task(title, "--depends", " ".join(depends), holders=holder, body=text, pane="w1:p1")

    def herdr(self, read=""):
        """A herdr that runs READ, a shell line, before it passes each call to the fake herdr."""
        replay_probe.write_text(self.sandbox.bin, "herdr", f'#!/bin/sh\n{read}\nexec "{replay_probe.FAKE_HERDR / "herdr"}" "$@"\n').chmod(0o755)

    def heartbeat(self, *agents, polls=3):
        self.sandbox.herdr([manager, *agents])
        done = self.sandbox.python(replay_probe.MONITOR, "--polls", polls, pane="w1:p1", timeout=120, TEAMWORK_MONITOR_POLL="0.1")
        return done.stdout.splitlines() + ([] if done.returncode == 0 else [f"exit {done.returncode}: {done.stderr}"])


def about(output, name):
    return [line for line in output if name in line]


def monitor_cases(team, cases):
    count = team.work / "reads"
    # each read goes to the fake herdr too, which checks its form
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
    change = sandbox.python(USE_LANDING, "change", "m-worker", "Probe a change", replay_probe.write_text(team.work, "change.md", "Probe it.\n")).stdout.strip().rsplit("/", 1)[-1]
    sandbox.python(SCRIPTS / "use-landing.py", "verdict", "--change", change, "--head", sandbox.git("rev-parse", "m-worker").strip(), "--base", sandbox.git("rev-parse", "main").strip())
    merged = sandbox.python(USE_LANDING, "merge", change, sandbox.git("rev-parse", "m-worker").strip())
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    cases.step("merged-later", not about(out, "merged") and len(about(out, "idle m-worker")) == 1, "\n".join([merged.stdout + merged.stderr] + out))
    team.use("hold", busy, "--holders", "")
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    stuck = team.heartbeat(replay_probe.agent("m-worker", 2, "blocked", screen="❯ \n\n  Update installed"))
    cases.step("merged-nothing-open", len(about(out, f"merged #{change} by m-worker: it holds nothing open")) == 1 and not about(out, "idle m-worker")
               and len(about(stuck, f"merged #{change}")) == 1, "\n".join(out + ["--"] + stuck))
    record, hand = sandbox.change(change), int(change) + 1
    sandbox.put_change(hand, {**record, "number": hand, "verdicts": [{**record["verdicts"][0], "verdict": "fix"}]})
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    other = hand + 1
    sandbox.put_change(other, {**record, "number": other, "verdicts": []})
    cases.step("unapproved", len(about(out, f"unapproved #{hand}:")) == 1 and f"use-landing.py accept {hand} --owner-said" in about(out, f"unapproved #{hand}:")[0] and not about(out, f"unapproved #{change}:"), "\n".join(out))
    owner, words = sandbox.decider("owner", "let that merge stand", manager="x-manager")
    forged = ["--owner-said", replay_probe.write_text(team.work, "forged.txt", "the owner never said this\n")]
    accept = lambda number, said, **who: sandbox.python(USE_LANDING, "accept", number, *said, pane="w1:p1", **who)
    said = words[words.index("--owner-said"):][:2]
    refused = [accept(hand, forged, **owner), accept(change, said, **owner), sandbox.python(USE_LANDING, "accept", hand, *said, pane="w1:p2", claude=["--name", "m-worker"]),
               accept(hand, ["--owner-said", replay_probe.write_text(team.work, "empty.txt", "\n")], **owner)]
    shut = other + 1
    sandbox.put_change(shut, {**record, "number": shut, "verdicts": [], "mergedAt": None})
    refused += [accept(shut, said, **owner), sandbox.python(USE_LANDING, "accept", hand, *said, pane="w1:p2", claude=["--name", "probe"]), accept(hand, [], **owner)]
    why = ["no words the owner typed", "nothing to accept", f"may not write an accept on change {hand}", "an acceptance quotes the owner's words",
           "nothing to accept", "(in no team) may not write an accept", "--owner-said"]
    parts = "let that merge stand\n\nlet that merge stand"
    done = accept(hand, ["--owner-said", replay_probe.write_text(team.work, "parts.txt", parts + "\n")], **owner)
    kept = sandbox.change(hand).get("accepted", {})
    out = team.heartbeat(replay_probe.agent("m-worker", 2, "idle"))
    cases.step("accepted", all(run.returncode in (1, 2) and words in run.stderr for run, words in zip(refused, why, strict=True)) and not done.returncode
               and kept.get("said") == parts and kept.get("by") == "x-manager" and kept.get("at") and not about(out, f"unapproved #{hand}:")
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
    written = [{"type": "user", "message": {"content": [{"type": "text", "text": "go on"}]}}]
    for number, (name, content, result) in enumerate(pairs):
        written += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{number}", "name": name, "input": {}}]}},
                    {"type": "user", "toolUseResult": result, "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{number}", "content": content}]}}]
    return written


def harness(team):
    transcript = team.sandbox.config / "projects" / "p" / "sess1.jsonl"
    transcript.parent.mkdir(parents=True)
    team.file("Probe a task a harness runs", holder="b-worker")
    return transcript


def stopped_cases(team, cases):
    transcript = harness(team)
    stop = {"type": "user", "timestamp": "2026-12-29T01:02:03.000Z", "message": {"content": [{"type": "text", "text": "[Request interrupted by user]"}]}}
    ask, reply = ({"type": kind, "message": {"content": "go on"}} for kind in ("user", "assistant"))
    over = {"type": "system", "subtype": "turn_duration"}
    seen = []
    for rows in ([ask, reply, stop], [ask, reply, stop, over], [ask, reply, stop, ask, reply, over], [ask, reply, over], [ask, reply, stop, reply, over],
                 [{"type": "user", "message": {"content": "<command-name>/clear</command-name>"}}]):
        transcript.write_text("".join(json.dumps(record) + "\n" for record in rows))
        seen.append(about(team.heartbeat(BACKGROUND), "idle b-worker"))
    transcript.write_text("".join(json.dumps(record) + "\n" for record in (ask, reply, stop)))
    seen.append(about(team.heartbeat({**BACKGROUND, "agent_status": "done"}), "idle b-worker"))
    words = "the owner stopped it by Esc at 2026-12-29T01:02:03.000Z: carry out first what they typed there, then tell them"
    cases.step("idle-stopped", all(len(lines) == 1 for lines in seen) and [words in lines[0] for lines in seen] == [True, True, False, False, False, False, True], seen)


def transcript_cases(team, cases):
    transcript = harness(team)
    row = b'{"type":"custom-title","customTitle":"%s"}\n'
    (team.work / "titles.jsonl").write_bytes(row % b"one" + b'{"text":"\xff"}\n' + row % b"two")
    found = team.sandbox.evaluate("import agent, json, sys; print(json.dumps(agent.titles(sys.argv[1])))", team.work / "titles.jsonl")
    cases.step("titles-bad-byte", found == ["one", "two"], str(found))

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
    printed = said("Command was moved to the background (ID: abc)", stdout="Command was moved to the background (ID: abc)")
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
    newer = [("Monitor", event, told(f"[{end}]")) for end in ("WebSocket error: reset", "Subscription ended: done", "Subscription stopped: off")]
    calls = still + ended + newer
    heard = list(concurrent.futures.ThreadPoolExecutor(len(calls)).map(lambda call: notified(*call), calls))
    busy, idle, idle_newer = [line for lines in heard[:len(still)] for line in lines], heard[len(still):-len(newer)], heard[-len(newer):]
    cases.step("idle-monitor-newer", all(len(lines) == 1 for lines in idle_newer), idle_newer)
    cases.step("idle-monitor", not busy and all(len(lines) == 1 for lines in idle), "\n".join(busy + ["--"] + [str(lines) for lines in idle]))


def feed_cases(team, cases):
    sandbox = team.sandbox
    root = team.file("Probe a root the worker reports on", holder="r-worker")
    sandbox.herdr([manager, replay_probe.agent("r-worker", 9, "working")])
    with sandbox.monitor("w1:p1", 2000, team.work / "feed.log") as live:
        # a first read feeds nothing old, and a manager's poll lists the sessions once, and once more before a line, so a third list opens its second poll at the latest
        live.until(lambda: live.lists() >= 3)
        for line in ("criteria at 0123abc", "task filed", "landed in the probe change"):
            team.use("comment", root, "--reported", line, pane="w1:p9")
        mine = team.use("comment", root, "--reported", "the manager's own note")
        succeeded = sandbox.python(SCRIPTS / "use-board.py", "comment", root, "--reported", "the successor's note", pane="w1:p1", claude=["--name", "x-manager-next"]).stdout.strip()
        settled = live.polls(2)  # two whole polls read every comment above; the monitor is ended on leaving
    fed = [line for line in live.text().splitlines() if line.startswith("feed ")]
    said = " ".join(fed) + ("" if settled else " ended before two polls")
    cases.step("feed-steps", "landed in the probe change" in said and "criteria at" not in said and "task filed" not in said and settled, live.text())
    cases.step("feed-own", fed and all(line.startswith(f"feed #{root} ") for line in fed) and "own note" not in said and mine, live.text())
    cases.step("feed-succeeded", succeeded and "successor's note" not in said and settled, live.text())
    owner, words = sandbox.decider("owner", "go left", manager="x-manager")
    answers = []
    for asker, listed in (("x-manager-next", "x-manager"), ("x-manager", "x-manager-next")):
        sandbox.herdr([{**manager, "name": listed}, replay_probe.agent("r-worker", 9, "working")])
        asked = sandbox.python(SCRIPTS / "use-board.py", "comment", root, "--blocked", "which way?", "--asks", "owner", "--option", "left", "--option", "right", pane="w1:p1", claude=["--name", asker]).stdout.strip()
        answers.append(sandbox.python(SCRIPTS / "use-board.py", "decide", root, "--decision", "Go left", *words, "--answers", asked, pane="w1:p1", **owner))
    cases.step("asker-succeeded", all(done.returncode == 0 and "is closed" not in done.stdout for done in answers), "\n".join(done.stdout + done.stderr for done in answers))


def parked_cases(team, cases):
    covered = "Probe the heartbeat. covers: `probe/shared.py`\n"
    free = team.file("Probe a task nobody holds", text=covered)
    sharing = team.file("Probe a task sharing a file", holder="s-worker", depends=[free], text=covered)
    other = team.file("Probe another task sharing it", holder="s-worker", text=covered)
    kept = team.file("Probe a task its worker keeps", holder="k-worker")
    first = team.file("Probe a first task", holder="o-worker")
    queue = [team.file(f"Probe a queued task {place}", holder="q-worker", depends=[first]) for place in range(policy.QUEUE)]
    waiting = team.file("Probe an unheld waiting task", depends=[first])
    asking = team.file("Probe an unheld asking task")
    team.use("comment", asking, "--blocked", "which way?", "--asks", "owner", "--option", "ok: this", "--option", "no: that")
    for place in range(policy.QUEUE):
        team.file(f"Probe a started task {place}", holder="o-worker")
    agents = [replay_probe.agent(name, tab, status) for tab, (name, status) in enumerate((("k-worker", "idle"), ("o-worker", "working"), ("q-worker", "working"), ("s-worker", "working")), 2)]

    def seen():
        out = team.heartbeat(*agents)
        return [bool(about(out, f"route #{free} ")), bool(about(out, f"holds #{kept};")), bool(about(out, "rebalance q-worker")),
                bool(about(out, "rebalance s-worker has"))], out

    def quiet(out):
        return not any(about(out, f"route #{task} ") for task in (sharing, first, waiting, asking)) and not about(out, "rebalance o-worker")

    before, first_out = seen()
    for task, holders in ((free, "owner"), (other, "owner"), (kept, "owner"), (queue[0], "owner")):
        team.owner_holds(task, holders, "hold this, do not start")
    parked, parked_out = seen()
    team.owner_holds(queue[0], "q-worker", "start the queued one")
    team.owner_holds(first, "owner", "hold the one they wait on")
    behind = about(team.heartbeat(*agents), "rebalance q-worker")
    for task, holders in ((free, ""), (other, "s-worker"), (kept, "k-worker"), (first, "o-worker")):
        team.owner_holds(task, holders, "start it now")
    after, after_out = seen()
    cases.step("parked-task-silent", all(before) and not any(parked) and not behind and all(after) and all(map(quiet, (first_out, parked_out, after_out))),
               f"route, idle, queue, shared seen before {before} {first_out} parked {parked} {parked_out} behind {behind} after {after} {after_out}")


GROUPS = {"prompts": monitor_cases, "landing": line_cases, "transcript": transcript_cases, "stopped": stopped_cases, "notices": notice_cases, "feed": feed_cases, "parked-task-silent": parked_cases}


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
