#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a team near the end of its week's usage, on a scratch repository with a git board, the fake herdr, the real heartbeats, hook and `start`, a state file of the keys Claude Code
writes and a stand-in `claude`, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS week bound` or `FAIL week bound`; exit 1 on any failure:
- `bound`: at 94.9% neither heartbeat says anything of the week (`bound-open`); from 95% the worker's alone prints one `near` line (`bound-near`); at 99% each prints one `full` line with
  the reset, and the manager's no `route` line for a task filed then (`bound-full`), the Stop hook lets the worker go (`bound-stop`) and `start` refuses a worker, naming the bound
  and the reset (`bound-start`); past the reset each prints one `go on` line and the manager's its `route` line (`bound-again`), and the hook holds the worker and `start` refuses nothing for the week (`bound-held`);
  a week that falls below the bound before its reset sends both on too (`bound-lowered`); a manager whose team closed at 96% gets one `go on` line at the reset, none before, also when its code changed meanwhile (`bound-alone`), and a worker told only `near` gets one too, also when the week falls below that before its reset (`bound-near-reset`);
  a `start` line whose wait ends at 99% comes with the `go on` line, once, and a `route` line settled meanwhile never (`bound-late`);
  a line still due at the `go on` line comes once with it, as does one that fell due twice while the week was full, one said there comes with no later one, and a manager first seen at 99% with no team is sent on too (`bound-once`);
  at 99% a manager's and a worker's SessionStart, as after a compaction, say `full` and hand out no work (`bound-compact`), and each line that asks for work is held back while any other stays (`bound-holds`);
  with no CLAUDE_CONFIG_DIR the state file beside ~/.claude is read (`bound-home`); a policy file that lacks the week's values stops a command, naming them, and stops no session (`bound-policy`);
- `unread`: a state file that is missing, empty, broken, of another shape, short of a key or with a text, a null, a negative or an endless number for one, and a full week read two hours ago
  leave the Stop hook holding the worker, and none ends a heartbeat (`unread-<kind>`); a full week read a minute under two hours ago stops it (`unread-bound`);
- `renew`: a manager's heartbeat starts one call for a week read half an hour ago and polls on while it hangs (`renew-hangs`), ends one that runs too long with all it started (`renew-ended`), and with no team asks near the end of a week only (`renew-alone`), and takes in what the call wrote (`renew-taken`); it starts none for one read a minute
  under that, but does for one at 95% read five minutes ago, and none a second under those (`renew-spans`); a worker's starts none (`renew-worker`); a call that leaves the week unread makes one `unread` line, and the same call is not made
  again at once (`renew-failed`); with no state file none is made (`renew-none`).

usage: replay-week-bound.py [--case <name>]"""
import contextlib
import datetime
import json
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

USE_SESSION = ROOT / "skills" / "kick-off" / "scripts" / "use-session.py"
POLLS = 3000  # more than any case takes, so a heartbeat still polls when it ends, yet few enough that one whose run was killed outright soon ends by itself
WORDS = ("near:", "full:", "go on:", "unread:", "error")
MISSING = object()


def kept(percent=50.0, resets=86400, read=0, **changed):
    """The state file of a week at PERCENT that resets in RESETS seconds and was read READ seconds ago, a key of `seven_day` CHANGED, or left out for MISSING."""
    week = {"utilization": round(percent), "utilization_precise": percent, "resets_at": (datetime.datetime.now(datetime.UTC) + datetime.timedelta(seconds=resets)).isoformat(),
            "limit_dollars": None, **changed}
    return json.dumps({"numStartups": 3, "cachedUsageUtilization": {"fetchedAtMs": round((time.time() - read) * 1000), "accountUuid": "probe",
                                                                    "utilization": {"five_hour": None, "seven_day": {key: value for key, value in week.items() if value is not MISSING}}}})


class Team:
    """A manager and a worker that holds one task."""

    def __init__(self, work):
        self.work = work
        self.box = replay_probe.Sandbox(work, [replay_probe.agent("w-manager", 1, "working"), replay_probe.agent("w-worker", 2, "working")])
        (self.box.repository / "w").mkdir()
        self.asked = work / "asked.log"
        self.held = self.file("Carry a change", holders="w-worker")

    def file(self, title, **options):
        return self.box.task(title, "--scope", "w", pane="w1:p1", **options)

    def week(self, text):
        """The state file holding TEXT, put there at once, since a heartbeat may read it now; none for None."""
        path = self.box.config / ".claude.json"
        if text is None:
            path.unlink(missing_ok=True)
        else:
            (made := path.with_name("new")).write_text(text)
            made.replace(path)

    def claude(self, then):
        """A stand-in `claude` that logs its arguments and runs the shell text THEN."""
        replay_probe.write_text(self.box.bin, "claude", f"#!/bin/sh\necho \"$@\" >> '{self.asked}'\n{then}\n").chmod(0o755)

    def calls(self):
        return self.asked.read_text().splitlines() if self.asked.exists() else []

    @contextlib.contextmanager
    def heartbeat(self, name, script=replay_probe.MONITOR):
        with self.box.monitor({"manager": "w1:p1", "worker": "w1:p2"}[name], POLLS, self.work / f"{name}-{time.monotonic_ns()}.log", script=script) as live:
            live.until(lambda: live.lists() >= 4)
            yield live

    def stop(self):
        """Whether the Stop hook lets the worker go."""
        return self.box.route({"hook_event_name": "Stop", "session_id": "s-worker", "cwd": str(self.box.repository), "stop_hook_active": False, "transcript_path": ""}, pane="w1:p2") == {}

    def start(self):
        url = f"git+file://{self.box.repository}/.git/teamwork/store.git/refs/teamwork-blackboard/w/{self.held}"
        self.box.board("decide", self.held, "--decision", "w-worker holds this.", "--holders", "w-worker", "--tier", "deep: the design of the change is left to its worker", pane="w1:p1")
        return self.box.python(USE_SESSION, "start", "x-worker", self.box.worktree("x-worker"), f"worker x-worker manager w-manager {url}", "--effort", "low", pane="w1:p1", check=False)


def said(live, *words):
    """The lines of the heartbeat LIVE that open with one of WORDS."""
    return [line for line in live.text().splitlines() if line.startswith(words or WORDS)]


def bound_case(work, cases):
    team = Team(work)
    team.claude("exit 1")
    team.week(kept(94.9))
    with team.heartbeat("manager") as manager, team.heartbeat("worker") as worker:
        def seen(count_manager, count_worker):
            """The lines of the week each has printed, once they are as many as told and 5 polls more passed."""
            manager.until(lambda: len(said(manager)) >= count_manager and len(said(worker)) >= count_worker)
            manager.polls(5), worker.polls(5)
            return said(manager), said(worker)
        cases.step("bound-open", seen(0, 0) == ([], []), (manager.text(), worker.text()))
        team.week(kept(95.0))
        led, near = seen(0, 1)
        cases.step("bound-near", led == [] and len(near) == 1 and near[0].startswith("near: the week's usage passed 95% and the team stops at 99%"), (led, near))
        team.week(full := kept(99.0))
        reset = json.loads(full)["cachedUsageUtilization"]["utilization"]["seven_day"]["resets_at"]
        rounded = datetime.datetime.fromisoformat(reset).timestamp()
        stamped = time.strftime("%Y-%m-%dT%H:%M:00Z", time.gmtime(round(rounded / 60) * 60))
        led, near = seen(1, 2)
        late = team.file("Wait for the reset")
        manager.polls(5)
        cases.step("bound-full", len(led) == 1 and len(near) == 2 and all(line.startswith("full: ") and f"resets at {stamped}" in line for line in (led[0], near[1]))
                   and "hand out nothing" in led[0] and "sound point" in near[1] and not [line for line in said(manager, "route ") if f"#{late} " in line], (led, near, manager.text()))
        cases.step("bound-stop", team.stop())
        refused = team.start()
        cases.step("bound-start", refused.returncode == 2 and "stands at 99%" in refused.stderr and "`WEEK_BOUND` 99" in refused.stderr and "resets at" in refused.stderr, refused)
        team.week(kept(99.0, resets=-1))
        led, near = seen(2, 3)
        manager.until(lambda: any(f"#{late} " in line for line in said(manager, "route ")))
        cases.step("bound-again", len(led) == 2 and len(near) == 3 and led[1].startswith("go on: ") and near[2].startswith("go on: ") and [line for line in said(manager, "route ") if f"#{late} " in line], (led, near, manager.text()))
        let = team.start()
        cases.step("bound-held", not team.stop() and "week's usage" not in let.stderr, let)
        team.week(kept(99.5))
        seen(3, 4)
        team.week(kept(48.0))
        led, near = seen(4, 5)
        cases.step("bound-lowered", [line.split(":")[0] for line in led] == ["full", "go on"] * 2 and [line.split(":")[0] for line in near] == ["near"] + ["full", "go on"] * 2, (led, near))
    plugin = work / "plugin"
    shutil.copytree(replay_probe.PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
    team.week(kept(96.0))
    with team.heartbeat("manager", plugin / "monitors" / "print-team-gaps.py") as manager:
        manager.polls(5)
        team.box.board("hold", team.held, "--holders", "", pane="w1:p1")
        team.box.herdr([replay_probe.agent("w-manager", 1, "working")])
        manager.polls(5)
        with open(plugin / "lib" / "rules.py", "a") as code:  # the heartbeat goes on by the new code, and must still know the week that came near
            code.write("\nprint('renewed', flush=True)\n")
        manager.until(lambda: "renewed" in manager.text())
        manager.polls(5)
        early = said(manager)
        team.week(kept(96.0, resets=-1))
        manager.until(lambda: said(manager))
        manager.polls(5)
        cases.step("bound-alone", early == [] and "renewed" in manager.text() and len(said(manager)) == 1 and said(manager)[0].startswith("go on: "), (early, manager.text()))
    team.box.herdr([replay_probe.agent("w-manager", 1, "working"), replay_probe.agent("w-worker", 2, "working")])
    team.box.board("hold", team.held, "--holders", "w-worker", pane="w1:p1")
    team.week(kept(96.0))
    with team.heartbeat("worker") as worker:
        worker.until(lambda: said(worker))
        team.week(kept(96.0, resets=-1))
        worker.until(lambda: len(said(worker)) >= 2)
        worker.polls(5)
        team.week(kept(96.0))
        worker.until(lambda: len(said(worker)) >= 3)
        team.week(kept(48.0))
        worker.until(lambda: len(said(worker)) >= 4)
        worker.polls(5)
        cases.step("bound-near-reset", [line.split(":")[0] for line in said(worker)] == ["near", "go on"] * 2, worker.text())
    ahead = team.file("Go ahead", holders="w-worker")
    behind = team.box.task("Wait for it", "--scope", "w", "--depends", ahead, holders="w-worker", pane="w1:p1")
    with team.heartbeat("worker") as worker, team.heartbeat("manager") as manager:
        team.week(kept(99.0))
        worker.until(lambda: said(worker)), manager.until(lambda: said(manager))
        loose = team.file("Route me")
        manager.polls(40)
        team.box.board("hold", loose, "--holders", "w-worker", pane="w1:p1")
        team.box.board("resolve", ahead, "--summary", "it landed", pane="w1:p2")
        worker.polls(40), manager.polls(40)
        early = said(worker, "start ")
        team.week(kept(48.0))
        worker.until(lambda: len(said(worker)) >= 2), manager.until(lambda: len(said(manager)) >= 2)
        worker.polls(5), manager.polls(5)
        cases.step("bound-late", early == [] and [line.split(":")[0] for line in said(worker, "start ")] == [f"start #{behind}"] and f"route #{loose} " not in manager.text(), (worker.text(), manager.text()))
    begun = lambda pane: team.box.route({"hook_event_name": "SessionStart", "session_id": pane, "cwd": str(team.box.repository), "source": "compact"}, pane=pane)["hookSpecificOutput"]["additionalContext"]
    team.week(kept(50.0))
    free = begun("w1:p1")
    team.week(kept(99.0))
    led, near = begun("w1:p1"), begun("w1:p2")
    cases.step("bound-compact", "\nroute #" in free and "\nfull:" not in free and "\nfull: " in led and "\nroute #" not in led and "start nothing and hand out nothing" in led and "\nfull: " in near and "stop at your next sound point, a judged" in near and f"#{team.held} " in near, (free, led, near))
    held = [f"{word} #1 x" for word in ("route", "idle", "rebalance", "order", "upkeep", "start", "midway")] + ["x-worker ended and holds #1; route its work anew", "x-worker is missing; run `use-session.py restore x-worker`"]
    stays = ["answer #1: its worker asks", "changed #1 (comment-2)", "feed #1 has a report", "x-worker started again by itself", "rebase #2: it conflicts with its base"]
    lines = team.box.evaluate("import json, sys, time, forecast; now = time.time(); print(json.dumps(forecast.bounded(json.loads(sys.argv[1]), True, forecast.Week(99.0, now + 60, now), now, forecast.Told())))", json.dumps(held + stays))
    cases.step("bound-holds", lines[:-1] == stays and lines[-1].startswith("full: "), lines)
    turns = team.box.evaluate("""
import json, time, forecast
now, told, alone = time.time(), forecast.Told(), forecast.Told()
week = lambda percent: forecast.Week(percent, now + 60, now)
said = [forecast.bounded(lines, True, week(percent), now, told) for lines, percent in ((["start #1 x"], 99.0), (["answer #2 x", "start #1 x"], 50.0), ([], 99.0), ([], 50.0))]
said += [forecast.alone(week(percent), now, alone) for percent in (99.0, 50.0, 96.0)] + [forecast.alone(None, now + late, alone) for late in (59, 60)]
twice = forecast.Told()
said += [forecast.bounded(lines, False, week(percent), now, twice) for lines, percent in ((["start #1 x"], 99.0), ([], 99.0), (["start #1 x"], 99.0), ([], 99.0), ([], 50.0))]
print(json.dumps([[line.split(" x")[0].split(":")[0] for line in lines] for lines in said]))
""")
    cases.step("bound-once", turns == [["full"], ["answer #2", "start #1", "go on"], ["full"], ["go on"], [], ["go on"], [], [], ["go on"], *[["full"]] * 4, ["start #1", "go on"]], turns)
    replay_probe.write_text(team.box.home, ".claude.json", kept(99.0))
    team.week(kept(50.0))
    told = "import json, forecast; print(json.dumps(forecast.full() and forecast.full().percent))"
    away = team.box.run([sys.executable, "-c", told], CLAUDE_CONFIG_DIR="", PYTHONPATH=ROOT / "lib")
    cases.step("bound-home", team.box.evaluate(told) is None and away.stdout.strip() == "99.0", away)
    team.week(kept(99.0))
    lacking = team.box.evaluate("import json, policy; del policy.WEEK, policy.WEEK_BOUND; import forecast; print(json.dumps(forecast.full()))")
    stopped = team.box.run([sys.executable, "-c", "import policy; del policy.WEEK, policy.WEEK_BOUND; import shell; shell.require_values()"], PYTHONPATH=ROOT / "lib")
    values = team.box.python(USE_SESSION, "policy", pane="w1:p1").stdout
    cases.step("bound-policy", lacking is None and stopped.returncode == 1 and "WEEK_BOUND" in stopped.stderr + stopped.stdout and "WEEK_BOUND = 99  # the owner's word, kept in task 1924" in values, (lacking, stopped, values))


def unread_case(work, cases):
    team = Team(work)
    team.claude("exit 1")
    whole = json.loads(kept(99.0))
    kinds = {"missing": None, "empty": "", "broken": kept(99.0)[:-9], "list": "[]", "no-reading": '{"numStartups": 3}', "null-reading": '{"cachedUsageUtilization": null}',
             "no-week": json.dumps({"cachedUsageUtilization": {**whole["cachedUsageUtilization"], "utilization": {"seven_day": None}}}),
             "no-reset": kept(99.0, resets_at=MISSING), "null-reset": kept(99.0, resets_at=None), "bad-reset": kept(99.0, resets_at="Jan 5 at 10pm"),
             "no-percent": kept(99.0, utilization=MISSING, utilization_precise=MISSING), "text-percent": kept(99.0, utilization_precise="most"),
             "negative": kept(99.0, utilization_precise=-1), "endless": kept(99.0, utilization_precise=float("inf")),
             "text-time": kept(99.0).replace('"fetchedAtMs": ', '"fetchedAtMs": "x", "was": '), "old": kept(99.0, read=7200)}
    with team.heartbeat("manager") as manager, team.heartbeat("worker") as worker:
        for kind, text in kinds.items():
            team.week(text)
            held = not team.stop()
            polled = manager.polls(2) and worker.polls(2)
            cases.step(f"unread-{kind}", held and polled and not said(manager, "full:", "error") and not said(worker, "full:", "error"), (held, manager.text(), worker.text()))
    team.week(kept(99.0, read=6600))
    late = team.stop()
    team.week(kept(99.0, utilization_precise=MISSING))
    cases.step("unread-bound", late and team.stop(), "a full week was not taken for one")


def renew_case(work, cases):
    team = Team(work)
    fresh = work / "fresh.json"
    fresh.write_text(kept(97.0))
    state = team.box.config / ".claude.json"
    opened = work / "go"
    team.claude(f"while [ ! -e '{opened}' ]; do sleep 0.1; done; cp '{fresh}' '{state}'")
    team.week(kept(50.0, read=1800))
    with team.heartbeat("manager") as manager, team.heartbeat("worker") as worker:
        moved = manager.until(lambda: team.calls()) and manager.polls(10)
        cases.step("renew-hangs", moved and team.calls() == ["-p /usage --setting-sources  --strict-mcp-config --no-session-persistence"], (moved, team.calls()))
        opened.touch()
        worker.until(lambda: said(worker, "near:"))
        manager.polls(10)
        cases.step("renew-taken", len(said(worker, "near:")) == 1 and len(team.calls()) == 1 and not said(manager), (worker.text(), manager.text(), team.calls()))
    team.claude("exit 0")
    asked = team.box.evaluate("""
import json, time, forecast
now, asked = time.time(), []
for percent, read in ((50.0, 1799), (50.0, 1800), (94.9, 1799), (95.0, 299), (95.0, 300)):
    renewal = forecast.Renewal()
    renewal.poll(forecast.Week(percent, now + 60, now - read), now)
    asked.append(renewal.process is not None and renewal.process.wait() == 0)
print(json.dumps(asked))
""")
    cases.step("renew-spans", asked == [False, True, False, False, True], asked)
    team.asked.unlink(missing_ok=True)
    with team.heartbeat("worker") as worker:
        worker.polls(10)
        cases.step("renew-worker", not team.calls(), team.calls())
    team.week('{"numStartups": 3}')
    with team.heartbeat("manager") as manager:
        manager.until(lambda: said(manager))
        manager.polls(10)
        cases.step("renew-failed", [line.split(":")[0] for line in said(manager)] == ["unread"] and len(team.calls()) == 1, (manager.text(), team.calls()))
    listed = team.box.herdr_state()["agents"]
    team.box.herdr(listed[:1])
    team.box.board("hold", team.held, "--holders", "", pane="w1:p1")
    counts = []
    for percent in (50.0, 96.0):
        team.asked.unlink(missing_ok=True)
        team.week(kept(percent, read=1900))
        with team.heartbeat("manager") as manager:
            manager.polls(10)
            counts.append(len(team.calls()))
    cases.step("renew-alone", counts == [0, 1], counts)
    team.box.herdr(listed)
    team.box.board("hold", team.held, "--holders", "w-worker", pane="w1:p1")
    lasting = work / "lasting"
    team.claude(f"sleep 600 & echo $! > '{lasting}'; wait")
    team.box.evaluate("""
import json, os, sys, time, forecast, policy
policy.WEEK["renewal"] = 1
asked, now = forecast.Renewal(), time.time()
asked.poll(None, now)
while not (os.path.exists(sys.argv[1]) and open(sys.argv[1]).read().strip()):
    time.sleep(0.05)
asked.poll(None, now + 2)
print(json.dumps(asked.failed and asked.process is None or asked.began))
""", lasting)
    child = int(lasting.read_text())
    ended = lambda: not replay_probe.sh("ps", "-o", "stat=", "-p", child, cwd=work, environment=None, check=False).stdout.strip().strip("Z")
    for _ in range(100):
        if ended():
            break
        time.sleep(0.05)
    cases.step("renew-ended", ended(), child)
    team.asked.unlink(missing_ok=True)
    team.week(None)
    with team.heartbeat("manager") as manager:
        manager.polls(10)
        cases.step("renew-none", not team.calls() and not said(manager), (manager.text(), team.calls()))


CASES = {"bound": bound_case, "unread": unread_case, "renew": renew_case}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in CASES):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    cases = replay_probe.Cases("week bound")
    with replay_probe.scratch("week-bound-") as work:
        CASES[args[1]](work, cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
