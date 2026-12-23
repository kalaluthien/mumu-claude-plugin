#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the heartbeat `print-team-gaps.py` and the SessionStart hook on a sandbox repository with a git board and the fake herdr, through stand-in `herdr` and `git`
commands that fail while a flag file exists, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS heartbeat failures` or `FAIL heartbeat failures`; exit 1 on any failure:
- `host-fail`: while `herdr agent list` fails for several polls, a manager's heartbeat prints nothing and asks herdr at most once a poll period, and its route line and a `done` worker's idle line, shown before, are not printed again after;
- `one-fail`: after each of several single failed `herdr agent list` calls, whose next call works, the lines shown before are kept, not printed again;
- `error`: while git fails to read the board's tree, the heartbeat prints one `error heartbeat:` line however many polls fail, then routes a task filed after git works again;
- `session-error`: while `herdr agent list` gives agents that are no objects, so reading the sessions raises, the heartbeat prints one `error heartbeat:` line however many
  polls fail and keeps running, then routes a task filed after the list is whole again;
- `no-repository`: a manager's heartbeat run outside a repository prints nothing;
- `start-role`: SessionStart prints a manager's role line and its gaps, the role line and one `error gaps:` line when the gap read fails, and the role line alone outside a repository;
- `manager-gone`: a worker's heartbeat prints one `manager gone` line each time no manager lives in its workspace, none while only the successor `-manager-next` and a nameless pane live, a manager in another workspace not counting,
  and a session with no team role prints none; no heartbeat prints an `error` line, and the worker, which holds nothing, gets one `holds nothing` line;
- `sub-folder question`: the heartbeat of a manager at the repository root prints one `answer`, `feed` and `route` line each for tasks filed in a sub-folder, owner question included, and no `superseded twice` line, as `decide` refuses a second supersede,
  though the folder's own manager watches a worker, and no `route` line for a sub-folder task held by that manager's worker or by a tab of its workspace, but one for a root task its worker holds; the folder's manager prints its own tasks' lines, a `route` line for one held outside its workspace included, and none of the root's, its idle worker holding a root task;
- `folder rebalance`: of two tasks that each wait on another only for a file both change, one pair at the root and one in a sub-folder, the sub-folder's manager prints a `rebalance` line for its own alone, the root's manager for both, and a worker's queue of waiting tasks names the sub-folder's alone to that manager;
- `session-killed`: a heartbeat whose `claude` is killed ends by itself, and one that may not signal its living `claude` polls on (`session-unsignalled`);

Each group of cases runs at once in a sandbox of its own, a process each, so the longest group alone sets the wall time; then it prints `PASS` or `FAIL`, each failing group's last lines and `FAIL <group>` before it.

usage: replay-heartbeat-failures.py [--case <group>]   (a group: host, start-role, manager-gone, sub-folder, session-killed)"""
import json
import os
import pathlib
import shlex
import shutil
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"
POLLS = 2000  # far more than the cases take, also on a loaded machine where one ran past 400, so the monitor still polls when a case ends
FAILED_POLLS = 8  # polls the host or git fails for, each of which would print a line a failure wrongly makes
ONE_OFF_FAILURES = 6  # single failed lists, each landing on whichever list the monitor makes next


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
        plain = replay_probe.agent("probe-shell", 4, "idle")
        elsewhere = replay_probe.agent("y-manager", 5, "working", workspace="w2")
        sandbox.herdr([manager, worker, plain, elsewhere])
        panes = {"worker": "w1:p2", "plain": "w1:p4"}
        with sandbox.monitor(panes["worker"], POLLS, work / "worker.log") as mine, \
                sandbox.monitor(panes["plain"], POLLS, work / "plain.log") as other:
            live = {"worker": mine, "plain": other}
            def gone_lines(settled):
                return settled and {name: monitor.text().count("manager gone") for name, monitor in live.items()}

            def left(times):
                sandbox.herdr([worker, plain, elsewhere])
                return gone_lines(all(monitor.until(lambda: monitor.text().count("manager gone") == times) for monitor in (mine,))
                                  and all(monitor.polls(3) for monitor in live.values()))

            calm = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            nameless = {**replay_probe.agent("shell", 7), "name": None}  # herdr lists a pane no session named with no name
            sandbox.herdr([nameless, replay_probe.agent("x-manager-next", 1, "working"), worker, plain, elsewhere])
            successor = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            first = left(1)
            sandbox.herdr([manager, worker, plain, elsewhere])
            back = gone_lines(all(monitor.polls(3) for monitor in live.values()))
            counts = left(2)
            errors = [line for monitor in live.values() for line in monitor.text().splitlines() if line.startswith("error ")]
            none = {"worker": 0, "plain": 0}
            cases.step("manager-gone", calm == none and successor == none and first == back == {"worker": 1, "plain": 0} and counts == {"worker": 2, "plain": 0}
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
        busy = put("Probe a task the folder's worker holds", "z", "t-worker")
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
        twice = [decide("--supersedes", target) for _ in range(2)]
        keys = (f"answer #{asked}:", f"question #{owned} ", f"feed #{asked} ", f"route #{loose} ", "superseded twice ", f"route #{rooted} ", f"route #{busy} ", "error ", f"route #{asked} ", f"route #{far} ", f"route #{starting} ", f"idle i-worker: holds #{far};",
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
        with replay_probe.ClaudeProcess(sandbox, "starting", "--name", "u-worker"):
            above, below = heard("w3:p8", "root.log"), heard("w4:p10", "folder.log")
        cases.step("sub-folder question", above[:-3] == [1, 1, 1, 1, 0, 1, 0, 0, 0, 1, 0, 0] and below[:-3] == [1, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 1] and twice[0] and not twice[1],
                   {"twice": twice, "keys": keys, "root": above, "the folder's manager": below})
        cases.step("folder rebalance", above[-3:] == [1, 1, 0] and below[-3:] == [0, 1, 1], {"keys": keys[-3:], "root": above[-3:], "the folder's manager": below[-3:]})


def session_killed(cases):
    """The monitor in a process group of its own, as Claude Code starts it, outlives a kill of its `claude` alone unless it looks for it."""
    with replay_probe.scratch("heartbeat-killed-") as work:
        sandbox, pid = replay_probe.Sandbox(work, [MANAGER, WORKER]), work / "pid"
        own_group = "import os, sys; os.setpgid(0, 0); os.execv(sys.argv[1], sys.argv[1:])"
        monitor = shlex.join([sys.executable, "-c", own_group, sys.executable, str(replay_probe.MONITOR), "--polls", str(POLLS)])
        claude = sandbox.start(["/bin/sh", "-c", "exit"], work / "stand-in.log")  # makes the stand-in
        claude.wait()
        claude = replay_probe.Group([str(work / "stand-in" / "claude"), "-c", f"{monitor} & echo $! > {pid}; wait"], cwd=sandbox.repository,
                                    env={**sandbox.environment, "HERDR_PANE_ID": "w1:p1", "TEAMWORK_MONITOR_POLL": "0.1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        lists = lambda: sandbox.herdr_calls().count(["agent", "list"])
        end = time.monotonic() + 30
        while lists() < 4 and time.monotonic() < end:
            time.sleep(0.05)
        polled, beat = lists() >= 4, int(pid.read_text())
        os.kill(claude.pid, signal.SIGKILL)
        claude.wait()
        end = time.monotonic() + 10
        while shell.send(beat, 0) and time.monotonic() < end:
            time.sleep(0.05)
        stayed = shell.send(beat, signal.SIGKILL)
        cases.step("session-killed", polled and not stayed, f"polled before the kill: {polled}; still running 10 s after it: {stayed}")
        if shutil.which("sandbox-exec"):
            began = lists()
            wall = '(version 1)(allow default)(deny signal)(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
            barred = shlex.join(["sandbox-exec", "-p", wall, sys.executable, str(replay_probe.MONITOR), "--polls", "3"])
            subprocess.run([str(work / "stand-in" / "claude"), "-c", f"{barred}; true"], cwd=sandbox.repository, timeout=60,
                           env={**sandbox.environment, "HERDR_PANE_ID": "w1:p1", "TEAMWORK_MONITOR_POLL": "0.1"}, stdout=subprocess.DEVNULL)
            cases.step("session-unsignalled", lists() - began >= 3, f"{lists() - began} lists in 3 polls")


GROUPS = {"host": host, "start-role": start_role, "manager-gone": manager_gone,
          "sub-folder": sub_folder, "session-killed": session_killed}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args and (len(args) != 2 or args[0] != "--case" or args[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", list(GROUPS))
    cases = replay_probe.Cases("heartbeat failures")
    GROUPS[args[1]](cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
