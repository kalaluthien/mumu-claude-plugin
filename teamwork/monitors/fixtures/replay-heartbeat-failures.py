#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the heartbeat `print-team-gaps.py` and the SessionStart hook on a sandbox repository with a git board and the fake herdr, through stand-in `herdr` and `git`
commands that fail while a flag file exists, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS heartbeat failures` or `FAIL heartbeat failures`; exit 1 on any failure:
- `host-fail`: while `herdr agent list` fails for several polls, a manager's heartbeat prints nothing and asks herdr at most once a poll period, and its route line and a `done` worker's idle line, shown before, are not printed again after;
- `recheck-fail`: while two `herdr agent list` calls in a row of every five fail, so in turn a poll's own list fails and the read again that confirms a line fails, whichever calls a poll makes, the route and idle lines shown before are kept, not printed again;
- `one-fail`: after each of several single failed `herdr agent list` calls, whose next call works, the lines shown before are kept, not printed again;
- `error`: while git fails to read the board's tree, the heartbeat prints one `error heartbeat:` line however many polls fail, then routes a task filed after git works again;
- `session-error`: while `herdr agent list` gives agents that are no objects, so reading the sessions raises, the heartbeat prints one `error heartbeat:` line however many
  polls fail and keeps running, then routes a task filed after the list is whole again;
- `start-error`: a heartbeat whose sessions read fails, or whose list holds an agent whose name is no string, from its first poll prints one `error heartbeat:` line and keeps running, then routes a task filed
  after the fault ends;
- `restart-feed`: a report posted while no heartbeat ran is fed once by the next one, and a report the last one fed is not fed again;
- `damaged-feed`: a kept feed file cut short, nested past the parser's depth, holding no object, or holding a time or urls of the wrong type or form, starts the feed afresh with no `error heartbeat:` line, and is written anew;
- `no-repository`: a manager's heartbeat run outside a repository prints nothing;
- `start-role`: SessionStart prints a manager's role line and its gaps, the role line and one `error gaps:` line when the gap read fails, and the role line alone outside a repository;
- `manager-gone`: a sentinel's and a worker's heartbeat print one `manager gone` line each time no manager lives in their workspace, none while only the successor `-manager-next` and a nameless pane live, a manager in another workspace not counting,
  and a session with no team role prints none; no heartbeat prints an `error` line, and the worker, which holds nothing, gets one `holds nothing` line;
- `sub-folder question`: the heartbeat of a manager at the repository root prints one `answer`, `feed`, `route`, `links` and `superseded twice` line each for tasks filed in a sub-folder, owner question included,
  though the folder's own manager watches a worker, and no `route` line for a sub-folder task held by that manager's worker or by a tab of its workspace, even when that worker is listed only at the read again,
  but one for a root task its worker holds; the folder's manager prints its own tasks' lines, a `route` line for one held outside its workspace included, and none of the root's, its idle worker holding a root task;
- `folder rebalance`: of two tasks that each wait on another only for a file both change, one pair at the root and one in a sub-folder, the sub-folder's manager prints a `rebalance` line for its own alone, the root's manager for both, and a worker's queue of waiting tasks names the sub-folder's alone to that manager;
- `young-run-old-shell`: on a stand-in `ps`, a `run-criteria.py` run aged ten minutes under a shell aged two hours whose command line names it prints no `slow` line, while
  runs past an hour, started by `uv` or by Python alone, each print one dated by their own process.

Each group of cases runs at once in a sandbox of its own, a process each, so the longest group alone sets the wall time; then it prints `PASS` or `FAIL`, each failing group's last lines and `FAIL <group>` before it.

usage: replay-heartbeat-failures.py [--case <group>]   (a group: host, start-error, restart-feed, damaged-feed, start-role, manager-gone, sub-folder, young-run-old-shell)"""
import concurrent.futures
import json
import os
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
POLLS = 400  # far more than the cases take, so the monitor still polls when a case ends
FAILED_POLLS = 8  # polls the host or git fails for, each of which would print a line a failure wrongly makes
# a kept feed file cut short, holding no object, or holding a time or urls of the wrong type or form
DAMAGED = ('{"since": ', "[]", '{"since": null, "fed": 5}', '{"since": [1], "fed": []}', '{"since": "now", "fed": []}', '{"since": "2026-01-01T00:00:00Z", "fed": [[1]]}',
           '{"since": "2026-01-01T00:00:00Z", "fed": [1, 2]}', '{"since": "2026-01-01T00:00:00Z", "fed": "abc"}', '{"since": "2026-01-01T00:00:00Z", "fed": {"a": 1}}',
           '{"since": "2026-1-1T0:0:0Z", "fed": []}', '{"since": "2026-01-01T00:00:00Zjunk", "fed": []}',
           "[" * 100000)
ONE_OFF_FAILURES = 6  # single failed lists, each landing on whichever list the monitor makes next
ALTERNATE_CALLS = 30  # list calls the alternate failures run for, enough that both a poll's own list and its read again fail several times


def stand_ins(sandbox, work):
    """(the herdr flag, the alternate flag, the one-off flag, the git flag, the garbled flag, the misnamed flag): files whose presence makes `herdr agent list`, or two in
    a row of every five, or the next one alone, or git's tree reads, fail as a host or repository fault does, or `herdr agent list` print agents that are no objects, or add
    an agent whose name is no string to the manager's workspace."""
    herdr_flag, alternate_flag, once_flag, git_flag = work / "herdr-off", work / "herdr-alternate", work / "herdr-once", work / "git-off"
    garbled_flag, misnamed_flag = work / "herdr-garbled", work / "herdr-misnamed"
    replay_probe.write_text(sandbox.bin, "herdr", f'''#!/bin/sh
if [ "$1 $2" = "agent list" ]; then
  if [ -e "{herdr_flag}" ]; then echo x >> "{herdr_flag}"; exit 1; fi
  if [ -e "{garbled_flag}" ]; then echo '{{"result": {{"agents": [5]}}}}'; exit 0; fi
  if [ -e "{misnamed_flag}" ]; then "{replay_probe.FAKE_HERDR / "herdr"}" "$@" | "{sys.executable}" -c 'import json, sys; out = json.load(sys.stdin); out["result"]["agents"].append({{"name": 5, "pane_id": "w1:p9", "workspace_id": "w1"}}); print(json.dumps(out))'; exit 0; fi
  if [ -e "{once_flag}" ]; then rm -f "{once_flag}"; exit 1; fi
  if [ -e "{alternate_flag}" ]; then echo x >> "{alternate_flag}"; case $(( $(wc -l < "{alternate_flag}") % 5 )) in 0|1) exit 1;; esac; fi
fi
exec "{replay_probe.FAKE_HERDR / "herdr"}" "$@"
''').chmod(0o755)
    real = shutil.which("git")
    replay_probe.write_text(sandbox.bin, "git", f'#!/bin/sh\nif [ -e "{git_flag}" ]; then case "$*" in *ls-tree*|*diff-tree*) echo "fatal: probe fault" >&2; exit 128;; esac; fi\nexec "{real}" "$@"\n').chmod(0o755)
    return herdr_flag, alternate_flag, once_flag, git_flag, garbled_flag, misnamed_flag


def wait(live, polls, seen):
    """Whether the monitor still runs once SEEN came true and then the wall time of POLLS polls at its period passed, since a failed list leaves no call in the
    fake herdr's log to count, and a monitor slow to start under load would otherwise meet no fault at all."""
    shown = live.until(seen)
    time.sleep(polls * 0.1 + 0.5)
    return shown and live.process.poll() is None


def erred(live):
    return lambda: "error heartbeat:" in live.text()


def young_run_old_shell(cases):
    """The `slow` lines of a manager's heartbeat over runs a stand-in `ps` lists, since no real process can be made hours old."""
    with replay_probe.scratch("heartbeat-slow-") as work:
        workers = ("young-worker", "uv-worker", "python-worker")
        agents = [replay_probe.agent(name, pane, "working", agent_session={"value": f"slow-{name}"}) for pane, name in enumerate(workers, 2)]
        sandbox = replay_probe.Sandbox(work, [replay_probe.agent("x-manager", 1, "working"), *agents])
        # each tree: a system shell, which `ps -E` shows no environment for, aged two hours, over the run; (pid, parent, age, command)
        trees = (("young-worker", 1000, "10:00", "uv run --script /p/run-criteria.py 7 --hunks"),
                 ("uv-worker", 2000, "01:10:00", "/opt/bin/uv run --script /p/run-criteria.py 8 --hunks"),
                 ("python-worker", 3000, "01:20:00", "/p/Python.app/Contents/MacOS/Python -u run-criteria.py 9"))
        rows = []
        for name, pid, age, command in trees:
            rows.append(f"{pid} 1 {pid} 02:00:00 0:00.10 /bin/zsh -c source snapshot && {command}")
            rows.append(f"{pid + 1} {pid} {pid} {age} 0:00.10 {command} CLAUDE_CODE_SESSION_ID=slow-{name}")
        listing = replay_probe.write_text(work, "ps.txt", "\n".join(rows) + "\n")
        replay_probe.write_text(sandbox.bin, "ps", f'#!/bin/sh\ncase "$*" in *ppid=,pgid=,etime=,time=*) exec cat "{listing}";; esac\nexec /bin/ps "$@"\n').chmod(0o755)
        with sandbox.monitor("w1:p1", POLLS, work / "slow.log") as live:
            shown = live.until(lambda: live.text().count("slow ") >= 2) and live.polls(2)
            slow = sorted(line.split("`")[0] + line.split("`")[1] for line in live.text().splitlines() if line.startswith("slow "))
        expected = ["slow python-worker: Python -u run-criteria.py 9", "slow uv-worker: uv run --script run-criteria.py 8 --hunks"]
        cases.step("young-run-old-shell", shown and slow == expected, f"slow lines {slow}")


MANAGER, WORKER = replay_probe.agent("x-manager", 1, "working"), replay_probe.agent("r-worker", 2, "working")


class Team:
    """A sandbox in WORK whose workspace holds a working manager of project x, a working worker and a `done` one, its fault flags as `stand_ins` names them,
    a task body, and one task `first` filed for that manager, whose `route` line, beside the done worker's `idle` line, its heartbeat prints."""

    def __init__(self, work):
        self.sandbox = replay_probe.Sandbox(work, [MANAGER, WORKER, replay_probe.agent("d-worker", 6, "done")])
        self.flags = stand_ins(self.sandbox, work)
        self.body = replay_probe.write_text(work, "body.md", "Probe the heartbeat.\n")
        (self.sandbox.repository / "x").mkdir()  # the scope of a task filed for the manager of project x
        self.first = self.file("Probe an unrouted task")
        self.route, self.idle = f"route #{self.first} ", "idle d-worker: holds nothing open"

    def file(self, title):
        return self.sandbox.python(USE_BOARD, "file", "--title", title, "--body", self.body, "--scope", "x", pane="w1:p1").stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")


def host(cases):
    with replay_probe.scratch("heartbeat-host-") as work:
        team = Team(work)
        sandbox, file, first, route, idle = team.sandbox, team.file, team.first, team.route, team.idle
        herdr_flag, alternate_flag, once_flag, git_flag, garbled_flag, misnamed_flag = team.flags
        with sandbox.monitor("w1:p1", POLLS, work / "host.log") as live:
            shown = live.until(lambda: route in live.text() and idle in live.text())
            before = live.text()
            herdr_flag.touch()
            began = time.monotonic()
            during = wait(live, FAILED_POLLS, lambda: herdr_flag.read_text().count("x") >= FAILED_POLLS) and live.text()
            calls, spent = herdr_flag.read_text().count("x"), time.monotonic() - began
            herdr_flag.unlink()
            after = live.polls(3) and live.text()
            # a poll whose list failed still waits its period, so a failing host is not asked again at once
            cases.step("host-fail", shown and during == before and after and after.count(route) == 1 and after.count(idle) == 1 and after == before and calls <= spent / 0.1 + 2,
                       f"route and idle shown: {shown}; while herdr failed it printed {(during or "")[len(before):]!r} in {calls} lists over {spent:.1f} s;"
                       f" after: {(after or '')[len(before):]!r}")

            alternate_flag.touch()
            alternating = live.until(lambda: alternate_flag.read_text().count("x") >= ALTERNATE_CALLS) and live.text()
            alternate_flag.unlink()
            again = live.polls(3) and live.text()
            cases.step("recheck-fail", alternating == before and again == before, f"while two lists of every five failed: {(alternating or '')[len(before):]!r}; after: {(again or '')[len(before):]!r}")

            alone = []
            for _ in range(ONE_OFF_FAILURES):  # most land on a poll's own list, whose next list, the one asking whether herdr answered, works
                once_flag.touch()
                alone.append(live.until(lambda: not once_flag.exists()) and live.polls(2) and live.text())
            cases.step("one-fail", alone == [before] * ONE_OFF_FAILURES, f"after single failed lists: {[(text or '')[len(before):] for text in alone]!r}")

            git_flag.touch()
            # a write by the real git signals a change, so the next poll reads the board through the failing one
            sandbox.python(USE_BOARD, "comment", first, "--reported", "probe the fault", pane="w1:p2", PATH=sandbox.environment["PATH"].split(os.pathsep, 1)[1])
            failing = wait(live, FAILED_POLLS, erred(live)) and live.text()
            git_flag.unlink()
            second = file("Probe a task after the fault")
            routed = live.until(lambda: f"route #{second} " in live.text())
            errors = [line for line in live.text().splitlines() if line.startswith("error heartbeat:")]
            cases.step("error", failing and len(errors) == 1 and routed and live.process.poll() is None, f"error lines {errors}; routed after: {routed}; {live.text()[-400:]!r}")

            garbled_flag.touch()
            garbled = wait(live, FAILED_POLLS, lambda: live.text().count("error heartbeat:") == 2) and live.text()
            garbled_flag.unlink()
            third = file("Probe a task after the garbled list")
            routed = live.until(lambda: f"route #{third} " in live.text())
            errors = [line for line in live.text()[len(failing or ""):].splitlines() if line.startswith("error heartbeat:")]
            cases.step("session-error", garbled and len(errors) == 1 and routed and live.process.poll() is None,
                       f"error lines {errors}; routed after: {routed}; {live.text()[-400:]!r}")


def start_error(cases):
    with replay_probe.scratch("heartbeat-start-") as work:
        team = Team(work)
        sandbox, file = team.sandbox, team.file
        garbled_flag, misnamed_flag = team.flags[4:]
        started = {}
        for flag, fault in ((garbled_flag, "garbled"), (misnamed_flag, "misnamed")):  # a fault from the first poll on, before any poll has worked
            flag.touch()
            with sandbox.monitor("w1:p1", POLLS, work / f"start-{flag.name}.log") as live:
                failing = wait(live, FAILED_POLLS, erred(live)) and live.text()
                flag.unlink()
                task = file(f"Probe a task after a {fault} start")
                routed = live.until(lambda: f"route #{task} " in live.text())
                errors = [line for line in live.text().splitlines() if line.startswith("error heartbeat:")]
                started[flag.name] = failing and len(errors) == 1 and routed and live.process.poll() is None or f"error lines {errors}; #{task} routed: {routed}; {live.text()[-300:]!r}"
        cases.step("start-error", all(result is True for result in started.values()), started)


def restart_feed(cases):
    with replay_probe.scratch("heartbeat-feed-") as work:
        team = Team(work)
        sandbox, first = team.sandbox, team.first

        def feeds(log, after=None):
            with sandbox.monitor("w1:p1", POLLS, work / log) as live:
                live.polls(2)
                if after:
                    after()
                    live.until(lambda: "feed " in live.text())
                    live.polls(2)
                return [line for line in live.text().splitlines() if line.startswith("feed ")]

        fed_first = feeds("feed-1.log", lambda: sandbox.python(USE_BOARD, "comment", first, "--reported", "fed while running", pane="w1:p2"))
        sandbox.python(USE_BOARD, "comment", first, "--reported", "posted while down", pane="w1:p2")
        fed_next = feeds("feed-2.log")
        said = " ".join(fed_next)
        cases.step("restart-feed", len(fed_first) == 1 and len(fed_next) == 1 and "posted while down" in said and "fed while running" not in said, fed_first + fed_next)


def damaged_feed(cases):
    def started(text):
        """(the `error` and `feed` lines of a heartbeat that starts on a kept feed file holding TEXT, whether it wrote that file anew), in a sandbox of its own."""
        with replay_probe.scratch("heartbeat-damaged-") as work:
            sandbox = Team(work).sandbox
            kept = sandbox.repository / ".teamwork" / "heartbeat" / "x-manager.json"
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(text)
            with sandbox.monitor("w1:p1", POLLS, work / "damaged.log") as live:
                live.polls(3)
                return [line for line in live.text().splitlines() if line.startswith(("error ", "feed "))], kept.read_text() != text

    seen = dict(zip(DAMAGED, concurrent.futures.ThreadPoolExecutor(len(DAMAGED)).map(started, DAMAGED)))
    damaged, rewritten = {text: lines for text, (lines, _) in seen.items()}, {text: anew for text, (_, anew) in seen.items()}
    cases.step("damaged-feed", damaged == dict.fromkeys(DAMAGED, []) and all(rewritten.values()), {"lines": damaged, "rewritten": rewritten})


def start_role(cases):
    with replay_probe.scratch("heartbeat-role-") as work:
        team = Team(work)
        sandbox, route, git_flag = team.sandbox, team.route, team.flags[3]
        with sandbox.monitor("w1:p1", POLLS, work / "outside.log", GIT_DIR=work / "no-repository") as live:
            live.polls(3)
            outside = live.text()
        cases.step("no-repository", outside == "", outside)

        event = {"hook_event_name": "SessionStart", "session_id": "s-manager", "cwd": str(sandbox.repository), "transcript_path": ""}
        whole = sandbox.route(event, pane="w1:p1").get("hookSpecificOutput", {}).get("additionalContext", "")
        git_flag.touch()
        broken = sandbox.route(event, pane="w1:p1").get("hookSpecificOutput", {}).get("additionalContext", "")
        git_flag.unlink()
        role = "You are x-manager, a teamwork manager"
        (work / "outside").mkdir()
        outside = sandbox.route({**event, "cwd": str(work / "outside")}, pane="w1:p1").get("hookSpecificOutput", {}).get("additionalContext", "")
        cases.step("start-role", whole.startswith(role) and route in whole and "error gaps:" not in whole and broken.startswith(role) and broken.count("error gaps:") == 1
                   and outside.startswith(role) and "\n" not in outside, f"read whole: {whole!r}; with git failing: {broken!r}; outside a repository: {outside!r}")


def manager_gone(cases):
    with replay_probe.scratch("heartbeat-gone-") as work:
        sandbox, manager, worker = Team(work).sandbox, MANAGER, WORKER
        sentinel, plain = replay_probe.agent("x-sentinel", 3, "idle"), replay_probe.agent("probe-shell", 4, "idle")
        elsewhere = replay_probe.agent("y-manager", 5, "working", workspace="w2")
        sandbox.herdr([manager, worker, sentinel, plain, elsewhere])
        panes = {"sentinel": "w1:p3", "worker": "w1:p2", "plain": "w1:p4"}
        with sandbox.monitor(panes["sentinel"], POLLS, work / "sentinel.log") as watch, sandbox.monitor(panes["worker"], POLLS, work / "worker.log") as mine, \
                sandbox.monitor(panes["plain"], POLLS, work / "plain.log") as other:
            live = {"sentinel": watch, "worker": mine, "plain": other}
            def gone_lines(settled):
                return settled and {name: monitor.text().count("manager gone") for name, monitor in live.items()}

            def left(times):
                sandbox.herdr([worker, sentinel, plain, elsewhere])
                return gone_lines(all(monitor.until(lambda: monitor.text().count("manager gone") == times) for monitor in (watch, mine))
                                  and all(monitor.polls(3) for monitor in live.values()))

            calm = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            nameless = {**replay_probe.agent("shell", 7), "name": None}  # herdr lists a pane no session named with no name
            sandbox.herdr([nameless, replay_probe.agent("x-manager-next", 1, "working"), worker, sentinel, plain, elsewhere])
            successor = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            first = left(1)
            sandbox.herdr([manager, worker, sentinel, plain, elsewhere])
            back = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            counts = left(2)
            errors = [line for monitor in live.values() for line in monitor.text().splitlines() if line.startswith("error ")]
            none = {"sentinel": 0, "worker": 0, "plain": 0}
            cases.step("manager-gone", calm == none and successor == none and first == back == {"sentinel": 1, "worker": 1, "plain": 0} and counts == {"sentinel": 2, "worker": 2, "plain": 0}
                       and mine.text().count("holds nothing:") == 1 and not errors,
                       f"with the manager: {calm}; with only its successor: {successor}; after it left: {first}; back: {back}; after it left again: {counts}; errors: {errors};"
                       f" the worker's: {mine.text()!r}")


def sub_folder(cases):
    with replay_probe.scratch("heartbeat-folder-") as work:
        team = Team(work)
        sandbox, body = team.sandbox, team.body
        (sandbox.repository / "z" / "deep").mkdir(parents=True)
        boss = replay_probe.agent("top-manager", 8, "working", workspace="w3")
        helper = replay_probe.agent("s-worker", 9, "working", workspace="w3")
        folder = replay_probe.agent("z-manager", 10, "working", workspace="w4")
        resting = replay_probe.agent("i-worker", 12, workspace="w4")
        crew = replay_probe.agent("t-worker", 11, "working", workspace="w4")

        def put(title, scope, holder=None):
            number = sandbox.python(USE_BOARD, "file", "--title", title, "--body", body, "--scope", scope, pane="w3:p9").stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
            if holder:
                sandbox.python(USE_BOARD, "hold", number, "--holders", holder, pane="w3:p9")
            return number

        asked, loose, rooted = put("Probe a sub-folder question", "z/deep", "s-worker"), put("Probe a sub-folder route", "z"), put("Probe a root route", "")
        owned = put("Probe a question to the owner", "z", "s-worker")
        sandbox.python(USE_BOARD, "comment", asked, "--blocked", "which way", pane="w3:p9")
        sandbox.python(USE_BOARD, "comment", owned, "--blocked", "which road", "--asks", "owner", "--option", "left", "--option", "right", pane="w3:p9")
        knot = [put("Probe a link cycle", "z", "s-worker"), put("Probe its other end", "z", "s-worker")]
        busy = put("Probe a task the folder's worker holds", "z", "t-worker")
        # written past the link check, which two writes racing can each pass alone
        for number, part in zip(knot, knot[::-1]):
            sandbox.python("-c", "import sys; sys.path.insert(0, sys.argv[1]); import board_git\n"
                           "board_git.STORE.write(lambda: [board_git.STORE.stage(sys.argv[2], f'## Definition of done\\n\\n1. [task] #{sys.argv[3]} x\\n')])",
                           ROOT / "lib", f"z/{number}/body.md", part, pane="w3:p9")

        covering = replay_probe.write_text(work, "covering.md", "Probe a shared file.\n\nIt covers: `probe.py`.\n")

        def waits(scope):
            """The number of a task filed in SCOPE that waits on another there for a file both cover."""
            first, second = (sandbox.python(USE_BOARD, "file", "--title", f"Probe a shared file {end}", "--body", covering, "--scope", scope, pane="w3:p9").stdout.strip()
                             .rsplit("/", 1)[-1].removesuffix(".json") for end in ("first", "second"))
            sandbox.python(USE_BOARD, "depend", second, "--depends", first, pane="w3:p9")
            return second

        outside, inside, *queued = waits(""), waits("z"), waits("z"), waits("z")
        queued = [inside, *queued]
        for number in (outside, *queued):
            sandbox.python(USE_BOARD, "hold", number, "--holders", "t-worker", pane="w3:p9")
        far = put("Probe a root task a folder worker holds", "", "i-worker")
        starting = put("Probe a task a starting worker holds", "z", "u-worker")

        def decide(*more):
            return sandbox.python(USE_BOARD, "decide", busy, "--decision", "probe", *more, pane="w3:p9", **sandbox.decider("probe-manager")[0]).stdout.strip()

        sandbox.herdr([replay_probe.agent("probe-manager", 9, "working", workspace="w3")])  # a decision is written only by a named session
        target = decide()
        for _ in range(2):
            decide("--supersedes", target)
        keys = (f"answer #{asked}:", f"question #{owned} ", f"feed #{asked} ", f"route #{loose} ", "links cycle ", "superseded twice ", f"route #{rooted} ", f"route #{busy} ", "error ", f"route #{asked} ", f"route #{far} ", f"route #{starting} ", f"idle i-worker: holds #{far};",
                f"rebalance #{outside} ", f"rebalance #{inside} ", f"rebalance t-worker holds {' '.join(f'#{number}' for number in queued[::-1])}, ")

        def heard(pane, log):
            """The count of each of KEYS in PANE's lines."""
            with sandbox.monitor(pane, POLLS, work / log) as live:
                live.polls(2)
                sandbox.python(USE_BOARD, "comment", asked, "--reported", f"probe {log}", pane="w3:p9")
                live.until(lambda: f"feed #{asked} " in live.text())
                live.polls(3)
                return [sum(key in line for line in live.text().splitlines()) for key in keys]

        sandbox.herdr([boss, helper, folder, crew, resting])
        state = sandbox.herdr_state()
        state["tabs"].append({"tab_id": "w4:t13", "workspace_id": "w4", "label": "u-worker"})  # a started worker's tab, before its agent is live
        sandbox.state.write_text(json.dumps(state))
        above, below = heard("w3:p8", "root.log"), heard("w4:p10", "folder.log")
        # the root's gaps from a list read before the folder's worker started, which the read again finds
        early = sandbox.python("-c", "import sys; sys.path.insert(0, sys.argv[1]); import team_gaps\nfrom session import sessions\n"
                               "me = next(agent for agent in sessions()[0] if agent['name'] == 'top-manager')\nprint(*team_gaps.manager_actions(me, [me]), sep='\\n')",
                               ROOT / "lib", pane="w3:p8").stdout
        late = [f"route #{loose} " in early, f"route #{busy} " in early]
        cases.step("sub-folder question", above[:-3] == [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0] and below[:-3] == [1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1] and late == [True, False],
                   {"keys": keys, "root": above, "the folder's manager": below, "the read again": late})
        cases.step("folder rebalance", above[-3:] == [1, 1, 0] and below[-3:] == [0, 1, 1], {"keys": keys[-3:], "root": above[-3:], "the folder's manager": below[-3:]})


GROUPS = {"host": host, "start-error": start_error, "restart-feed": restart_feed, "damaged-feed": damaged_feed, "start-role": start_role, "manager-gone": manager_gone,
          "sub-folder": sub_folder, "young-run-old-shell": young_run_old_shell}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args and (len(args) != 2 or args[0] != "--case" or args[1] not in GROUPS):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", list(GROUPS))
    cases = replay_probe.Cases("heartbeat failures")
    GROUPS[args[1]](cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
