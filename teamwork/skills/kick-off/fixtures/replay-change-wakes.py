#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the changes a worker's heartbeat wakes it for, on a scratch repository with a git board and the fake herdr, the real heartbeat run as that worker
and the Stop hook as it, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS change wakes` or `FAIL change wakes`; exit 1 on any failure:
- `names`: a manager's decision on a held task prints at once one `changed` line naming that record, its kind, author and line, and the `read --since` that reads past the one before;
- `own`: a report the worker writes on its own task prints nothing, and the manager's next decision names only that decision, read past the worker's report;
- `batch`: two reports by the manager inside one batch window print one `changed` line naming both, and none before the window ends;
- `dropped`: the manager handing the task to another holder prints one line saying it no longer names the worker;
- `default`: with no TEAMWORK_BATCH_SECONDS a report prints nothing for several polls, since the window is 300 seconds;
- `since`: `use-board.py read <task> --since <k>`, `<k>` a number or a record's url, prints a header counting the records after `comment-<k>`, those records and neither
  earlier ones nor the body; a malformed `<k>` or `--body` with `--since`, `--as` or `--full` is refused with exit 2, and a missing task exits 1 naming it;
- `roles`: a plain `read --as worker` prints every record, and `--as judge` leaves out a question that `--as worker` shows;
- `start`: SessionStart tells the worker which held task is open and which waits on its question to the owner;
- `stop`: the Stop hook lets a worker stop whose one held task waits on its open question to the owner, and blocks one that also holds an open task with none, naming only that one.

usage: replay-change-wakes.py"""
import re
import sys
import time

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
POLLS = 2000  # far more than the cases take, so the monitor still polls when a case ends
BATCH = 4  # seconds of the batch window, several polls long; `main` widens it where writes are slow, as under load


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases("change wakes")
    with replay_probe.scratch("change-wakes-") as work:
        sandbox = replay_probe.Sandbox(work, [replay_probe.agent("w-manager", 1, "working"), replay_probe.agent("w-worker", 2, "working")])
        (sandbox.repository / "x").mkdir()  # the scope folder each filed task names

        def run(pane, *argv):
            return sandbox.python(USE_BOARD, *argv, pane=pane)

        def use(pane, *argv):
            return run(pane, *argv).stdout.strip()

        def file(title):
            return use("w1:p1", "file", "--title", title, "--body", replay_probe.write_text(work, "body.md", "Carry the change.\n"), "--scope", "x").rsplit("/", 1)[-1].removesuffix(".json")

        def changes():
            return [line for line in live.text().splitlines() if line.startswith(f"changed #{number} ")]

        def record(url):
            return int(url.rsplit("-", 1)[-1])

        def records(text):
            return [record(url) for url in re.findall(r"^--- (\S+#comment-\d+)", text, re.M)]

        number = file("Carry a change to its worker")
        began = time.monotonic()
        use("w1:p1", "decide", number, "--decision", "w-worker holds this.", "--holders", "w-worker")
        batch = max(BATCH, 6 * (time.monotonic() - began))  # so two writes still fall in one window
        with sandbox.monitor("w1:p2", POLLS, work / "monitor.log", TEAMWORK_BATCH_SECONDS=batch) as live:
            live.until(lambda: live.lists() >= 4)
            decided = record(use("w1:p1", "decide", number, "--decision", "use the narrow interface."))
            began = time.monotonic()
            named = live.until(lambda: changes()) and changes()
            soon = time.monotonic() - began < batch
            cases.step("names", named and len(named) == 1 and soon and f"(comment-{decided})" in named[0] and "decision by" in named[0] and "w-manager" in named[0]
                       and "use the narrow interface." in named[0] and f"--since {decided - 1}`" in named[0], f"after {time.monotonic() - began:.1f}s: {live.text()!r}")

            own = record(use("w1:p2", "comment", number, "--reported", "my own step"))
            live.polls(5)
            quiet = changes()[1:]
            second = record(use("w1:p1", "decide", number, "--decision", "keep the narrow interface."))
            named = live.until(lambda: len(changes()) > 1) and changes()[1:]
            cases.step("own", not quiet and len(named) == 1 and f"(comment-{second})" in named[0] and f"--since {own}`" in named[0], f"after its own report: {quiet}; after the decision: {named}")

            time.sleep(batch)  # a window opened by a poll with no record would have ended by now, so the reports would wake at once
            began = time.monotonic()  # before the first write, since a poll may open the window as soon as that one stands
            urls = [use("w1:p1", "comment", number, "--reported", text) for text in ("first finding", "second finding")]
            reports = [record(url) for url in urls]
            live.until(lambda: len(changes()) > 2)
            waited = time.monotonic() - began
            live.polls(5)
            after = changes()[2:]
            cases.step("batch", waited >= batch and len(after) == 1 and all(f"comment-{k}" in after[0] for k in reports) and f"--since {second}`" in after[0],
                       f"the wake came {waited:.1f}s after the first write began, its window {batch:.1f}s: {after}")

            handed = record(use("w1:p1", "hold", number, "--holders", "w-manager"))
            gone = live.until(lambda: len(changes()) > 3) and changes()[3:]
            cases.step("dropped", len(gone) == 1 and f"(`holders` by comment-{handed}): it no longer names you" in gone[0], f"after the hand-over: {gone}")
            use("w1:p1", "hold", number, "--holders", "w-worker")

        with sandbox.monitor("w1:p2", POLLS, work / "default.log") as live:
            live.until(lambda: live.lists() >= 4)
            use("w1:p1", "comment", number, "--reported", "a finding that waits")
            live.polls(10)
            cases.step("default", not changes() and live.process.poll() is None, live.text())

        whole = use("w1:p2", "read", number)
        later = [k for k in records(whole) if k > reports[0]]
        by_number, by_url = (run("w1:p2", "read", number, "--since", since) for since in (str(reports[0]), urls[0]))
        refused = [run("w1:p2", "read", number, *flags).returncode for flags in (["--since", "x"], ["--body", "--since", "1"], ["--body", "--as", "worker"], ["--body", "--full"])]
        missing = run("w1:p2", "read", "999", "--since", "1")
        cases.step("since", all(read.returncode == 0 and records(read.stdout) == later and f"records after comment-{reports[0]}: {len(later)}" in read.stdout
                                and "Carry the change." not in read.stdout for read in (by_number, by_url)) and later and refused == [2, 2, 2, 2]
                   and missing.returncode == 1 and "no task #999" in missing.stderr, f"later records {later}; by number: {by_number.stdout!r}; by url: {by_url.stdout!r} {by_url.stderr!r};"
                   f" refusals exited {refused}; a missing task exited {missing.returncode}: {missing.stderr!r}")

        asked = file("Wait on the owner")
        use("w1:p1", "hold", asked, "--holders", "w-worker")
        use("w1:p1", "hold", number, "--holders", "w-manager")
        question = use("w1:p2", "comment", asked, "--blocked", "may the probe write the board", "--asks", "owner", "--option", "yes", "--option", "no")
        plain = run("w1:p2", "read", asked, "--as", "worker")
        judged, worked = (use("w1:p2", "read", asked, "--as", role, "--since", "0") for role in ("judge", "worker"))
        cases.step("roles", plain.returncode == 0 and record(question) in records(plain.stdout) and question in worked and question not in judged,
                   f"plain read exited {plain.returncode}: {plain.stdout[-300:]!r}; as worker: {worked!r}; as judge: {judged!r}")
        event = {"hook_event_name": "Stop", "session_id": "s-worker", "cwd": str(sandbox.repository), "stop_hook_active": False, "transcript_path": ""}
        waits = sandbox.route(event, pane="w1:p2")
        use("w1:p1", "hold", number, "--holders", "w-worker")
        started = sandbox.route({"hook_event_name": "SessionStart", "session_id": "s-worker", "cwd": str(sandbox.repository), "source": "startup"}, pane="w1:p2")
        context = started.get("hookSpecificOutput", {}).get("additionalContext", "")
        cases.step("start", f"#{asked} waits on your manager" in context and f"#{number} is open" in context, context)
        blocks = sandbox.route(event, pane="w1:p2")
        reason = blocks.get("reason", "")
        cases.step("stop", waits == {} and blocks.get("decision") == "block" and f"#{number} " in reason and f"#{asked} " not in reason, f"question {question!r}; asking only: {waits}; with an open task too: {blocks}")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
