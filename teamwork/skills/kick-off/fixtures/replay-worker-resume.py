#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a worker's long wait on the owner, on a scratch repository with a git board and the fake herdr, the real heartbeat run as the worker and as
its manager, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS worker resume` or `FAIL worker resume`; exit 1 on any failure:
- `none`: a worker holding nothing gets no `close` line and no `error` line once TEAMWORK_CLOSE_WAIT_SECONDS is a second;
- `default`: a worker whose one held task holds its question to the owner, asked a moment ago, gets no `close` line under the default wait of an hour;
- `close`: the same worker, its task holding a second question to the owner asked later, gets one `close` line naming that task and the time of the first
  question once TEAMWORK_CLOSE_WAIT_SECONDS is shorter than the wait;
- `busy`: the same worker also holding an open task with no question gets none;
- `manager`: the same worker also holding a task whose open question asks the manager gets none, and no `error` line;
- `held`: the manager's heartbeat, which watches while another worker lives, prints no `route` line for the task while the owner's answer is due, though no
  live worker holds it;
- `start`: the owner's answer, recorded once the worker has closed, prints a `start` line naming the task and its asker, and a `read --as worker` of the
  task shows that answer and the worker's last report;
- `unlisted`: the same answer recorded while herdr gives no list, as outside herdr, prints no `start` line and exits 0;
- `empty`: the same answer recorded while herdr lists no session, the asker among them, prints the `start` line;
- `live`: the same answer to a question whose asker is still live prints no `start` line.

usage: replay-worker-resume.py"""
import sys
import time

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import iso_time  # noqa: E402
import replay_probe  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
POLLS = 2000  # far more than the cases take, so the monitor still polls when a case ends
WAIT = 1  # seconds of the close wait, shorter than the polls a case watches


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases("worker resume")
    with replay_probe.scratch("worker-resume-") as work:
        manager, worker = replay_probe.agent("r-manager", 1, "working"), replay_probe.agent("r-worker", 2, "working")
        sandbox = replay_probe.Sandbox(work, [manager, worker])
        (sandbox.repository / "r").mkdir()  # the project folder of r-manager, which each filed task names as its scope

        def run(pane, *argv, **options):
            return sandbox.python(USE_BOARD, *argv, pane=pane, **options)

        def use(pane, *argv):
            return run(pane, *argv).stdout.strip()

        def task(title):
            number = use("w1:p1", "file", "--title", title, "--body", replay_probe.write_text(work, "body.md", "Wait for the owner.\n"), "--scope", "r").rsplit("/", 1)[-1].removesuffix(".json")
            use("w1:p1", "decide", number, "--decision", "r-worker holds this.", "--holders", "r-worker")
            return number

        def ask(number):
            return use("w1:p2", "comment", number, "--blocked", "which sample proves the probe", "--asks", "owner", "--option", "ok: the first", "--option", "no: the second")

        def answer(number, asked, **variables):
            owner, said = sandbox.decider("owner", "use the first", manager="r-manager")
            return run("w1:p1", "decide", number, "--decision", "use the first sample", *said, "--answers", asked, **owner, **variables)

        def lines(live, verb):
            return [line for line in live.text().splitlines() if line.startswith(verb)]

        def watch(log, polls):
            """The close and error lines of the worker's heartbeat over POLLS polls with a close wait of WAIT."""
            with sandbox.monitor("w1:p2", POLLS, work / log, TEAMWORK_CLOSE_WAIT_SECONDS=WAIT) as live:
                live.until(lambda: live.lists() >= polls)
                return lines(live, "close ") + lines(live, "error ")

        shown = watch("none.log", 30)
        cases.step("none", not shown, shown)
        waits = task("Wait for the owner's sample")
        asked = ask(waits)
        report = use("w1:p2", "comment", waits, "--reported", "the probe is built; the owner's sample decides its check")
        with sandbox.monitor("w1:p2", POLLS, work / "default.log") as live:
            live.until(lambda: live.lists() >= 6)
            closing = lines(live, "close ")
        cases.step("default", not closing, closing)
        time.sleep(1)  # the stamps count whole seconds, so the second question is stamped after the first
        second = time.time()
        use("w1:p2", "comment", waits, "--blocked", "which folder keeps the sample", "--asks", "owner", "--option", "ok: the probe's", "--option", "no: a new one")
        with sandbox.monitor("w1:p2", POLLS, work / "worker.log", TEAMWORK_CLOSE_WAIT_SECONDS=WAIT) as live:
            live.until(lambda: lines(live, "close ") or live.lists() >= 200)
            live.polls(2)
            closing = lines(live, "close ")
        since = closing[0].split(" since ", 1)[1].split(" ", 1)[0] if len(closing) == 1 and " since " in closing[0] else ""
        cases.step("close", len(closing) == 1 and closing[0].startswith(f"close r-worker: #{waits} has waited on the owner since ")
                   and 0 <= time.time() - iso_time.seconds(since) < 3600 and iso_time.seconds(since) < int(second), closing)

        busy = task("Build the next probe")
        shown = watch("busy.log", 30)
        cases.step("busy", not shown, shown)
        use("w1:p1", "resolve", busy, "--summary", "built")

        peer = task("Ask the manager")
        use("w1:p2", "comment", peer, "--blocked", "which folder holds the probe")
        shown = watch("manager.log", 30)
        cases.step("manager", not shown, shown)
        use("w1:p1", "resolve", peer, "--summary", "answered")

        sandbox.herdr([manager, replay_probe.agent("r-other-worker", 3, "working")])  # a manager's heartbeat watches only while a worker of its team lives
        with sandbox.monitor("w1:p1", POLLS, work / "route.log") as live:
            live.polls(3)
            routed = lines(live, f"route #{waits} ")
        cases.step("held", not routed, routed)

        answered = answer(waits, asked)
        start = [line for line in answered.stdout.splitlines() if line.startswith("start ")]
        read = run("w1:p1", "read", waits, "--as", "worker").stdout
        cases.step("start", answered.returncode == 0 and len(start) == 1 and start[0].startswith(f"start #{waits}: its asker r-worker is closed")
                   and "use the first sample" in read and report in read and "the owner's sample decides its check" in read, (answered.returncode, answered.stdout, answered.stderr))

        sandbox.herdr([manager, worker])
        unlisted = task("Wait for the owner once more")
        answered = answer(unlisted, ask(unlisted), TEAMWORK_FAKE_HERDR_STATE=str(work / "missing.json"))
        cases.step("unlisted", answered.returncode == 0 and "start " not in answered.stdout, (answered.returncode, answered.stdout, answered.stderr))

        empty = task("Wait for the owner, unlisted")
        asked = ask(empty)
        sandbox.herdr([])
        answered = answer(empty, asked)
        cases.step("empty", answered.returncode == 0 and f"start #{empty}: its asker r-worker is closed" in answered.stdout, (answered.returncode, answered.stdout, answered.stderr))

        sandbox.herdr([manager, worker])
        again = task("Wait for the owner again")
        answered = answer(again, ask(again))
        cases.step("live", answered.returncode == 0 and "start " not in answered.stdout, (answered.returncode, answered.stdout, answered.stderr))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
