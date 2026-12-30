#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a team whose herdr stops, restarts or loses its state, with a git board and the fake herdr, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-team-restart.py [--only <case>,...]

- `close-own`: a closed worker's own tab shuts, wherever it moved, and its neighbours' stay
- `close-relabelled`: a pane of its old id and label that holds another session stays
- `close-down`: a herdr that stops meanwhile loses no pane; with no list or no terminal id none is closed, and the close says so
- `close-unanswered`: with no list from herdr nothing closes and the task keeps its holder; one missed answer never gets a session at work typed into or closed
- `reboot`: ended sessions come back with their roles' options in the panes herdr kept, the manager first, and a second call starts nothing
- `state-lost`: with nothing kept the manager gets a workspace and the worker a tab of it; a worker alone waits for its manager
- `resuming`: a session herdr resumes meanwhile is started by no one else
- `idle-manager`: a manager no task expects stays ended
- `missing`: a cleared worker keeps the manager, model and effort of its session before; one with none cannot be resumed
- `live`: a live session is `back`, `bare` with its lost limits first, or `unsure` where its signs disagree, never ended
- `bare`: `--all` leaves a bare session alone; its name restarts it once idle with no background command, never when it could not come back
- `unnamed`: a live session herdr lists with no name gets it back
- `unheld`: an ended worker that holds no open task is not brought back until the command the refusal prints gives it back a task it worked on, and a board that cannot be read is told as that
- `start`: a start of a name that runs is refused, also with `--fresh`; a worker that can come back is refused naming `restore`, unless `--fresh`
- `return-row`: a start of an ended manager resumes it or starts anew by the first row that fits, and names the session, its last write and the row, however often it was compacted
- `return-word`: `restore <name>` always resumes a manager and `--fresh` never does, whatever the row; `restore --all` goes by the row
- `return-words-alone`: a manager started anew gets its words alone, no hand-off is written or named, and one left from before goes once it began; one that is resumed keeps its own
- `return-told`: a `restore` of workers that held a task prints one report for the owner, a line per return, and none for a worker that held none, one parked or one not brought back
- `close-unsure`: a close of a worker that runs without its name in herdr closes nothing
- `elsewhere`: a session of the same name in another repository is not the team's
- `two-managers`: of a manager and its successor the live one is right, else the one that wrote last
- `gone-folder`: a holder with no folder, no kept session or one that ended before the hold is named as such
- `heartbeat`: the manager's heartbeat and session start name a holder whose session ended, and give it no `route` line
- `unanswered`: a `restore` with no list from herdr, or no answer from git, says so"""
import concurrent.futures
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import threading
import time
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
from agent import inside  # noqa: E402
import shell  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
agent = replay_probe.agent


def write(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    return replay_probe.write_text(folder, name, text)


def state(*agents, **more):
    return {"n": 20, "agents": list(agents), "tabs": [], **more}


def close(box, *agents, limit="60", **more):
    """Closes a-worker beside AGENTS. A call herdr answers ends the close, never a clock a loaded machine outruns, so LIMIT is short only where the wait itself must run out."""
    box.state.write_text(json.dumps(state(*agents, **more)))
    done = box.run([SCRIPTS / "use-session.py", "close", "a-worker"], TEAMWORK_CLOSE_SESSION_TIMEOUT=limit, TEAMWORK_RENAME_SESSION_DRAFT_WAIT="60")
    left = box.herdr_state()
    return done, sorted(each.get("name") or each.get("label") or "" for each in [*left["agents"], *left.get("shells", [])]), (done.returncode, done.stdout, done.stderr)


def close_own(box):
    manager, moved = agent("b-manager", 1), {"move": "w4:p9", "move_after": 2}
    seen = [close(box, manager, agent("a-worker", 2), agent("c-worker", 3)), close(box, manager, agent("a-worker", 2, **moved), agent("c-worker", 3))]
    return all(done.returncode == 0 and left == ["b-manager", "c-worker"] for done, left, _ in seen), seen


def close_relabelled(box):
    other = {**agent("a-worker", 2), "terminal_id": "term-new", "name": None, "agent": None}
    restarted = state(agent("b-manager", 1), shells=[{**other, "label": "a-worker"}])
    done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2, exit_state=restarted))
    return done.returncode == 0 and left == ["a-worker", "b-manager"], (left, seen)


def close_down(box):
    results = []
    for calls in (1, 2, 3):  # down for the read that finds it gone, and the reads after
        back = state(agent("b-manager", 1), agent("c-worker", 2), down=calls)
        done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2, exit_state=back))
        results.append((done.returncode == 0 and left == ["b-manager", "c-worker"], calls, left, seen))
    return all(result[0] for result in results), results


def each_in(box, function, calls):
    """[FUNCTION(a sandbox of its own, call)] for each of CALLS, a few at once."""
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return list(pool.map(lambda pair: function(replay_probe.Sandbox(box.work / f"call-{pair[0]}"), pair[1]), enumerate(calls)))


def close_missed_list(box):
    manager = agent("b-manager", 1)
    dialog = "▔" * 40 + "\n  a dialog no close answers"

    def missed(own, call):
        kind, verb, at = call
        worker = {"working": agent("a-worker", 2, "working"), "dialog": agent("a-worker", 2, exit_screen=dialog), "idle": agent("a-worker", 2)}[kind]
        done, left, seen = close(own, manager, worker, limit="60" if kind == "idle" else "4", silent=["agent", verb, at])
        typed = [prompt for prompt in own.herdr_calls() if prompt[:2] == ["agent", "prompt"]]
        live = any(each["name"] == "a-worker" for each in own.herdr_state()["agents"])
        kept = done.returncode == 1 and live and left == ["a-worker", "b-manager"]
        why = "herdr gives no list" in done.stderr or "herdr did not type /exit" in done.stderr
        return kept and (kind == "dialog" or not typed) if kind != "idle" else kept and why or done.returncode == 0 and left == ["b-manager"], call, left, typed, seen
    results = each_in(box, missed, [("idle", "prompt", 1), *((kind, "list", at) for kind, last in (("working", 5), ("dialog", 9), ("idle", 7)) for at in range(1, last + 1))])
    return all(result[0] for result in results), [result[1:] for result in results if not result[0]]


def close_moved(box):
    def moved(own, after):
        done, left, seen = close(own, agent("b-manager", 1), agent("a-worker", 2, move="w4:p9", move_after=after), agent("c-worker", 3))
        return done.returncode == 0 and left == ["b-manager", "c-worker"], after, left, seen
    results = each_in(box, moved, range(1, 8))
    return all(result[0] for result in results), [result[1:] for result in results if not result[0]]


def close_leaving(box):
    """The session leaves at the second look for its prompt box, so that a close which looks once is caught."""
    done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2, screen="starting up", leave_after=2))
    return done.returncode == 0 and left == ["b-manager"], (left, seen)


def close_no_panes(box):
    done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2), silent=["pane", "list", 1])
    unknown = {**agent("a-worker", 2), "terminal_id": None}  # herdr gives neither pane a terminal id
    bare, all_left, seen_bare = close(box, unknown, shells=[{**agent("c-worker", 3), "label": "c-worker", "name": None, "terminal_id": None}])
    return done.returncode == bare.returncode == 0 and left == ["a-worker", "b-manager"] and "its own stays open" in done.stdout and all_left == ["a-worker", "c-worker"], (left, seen, all_left, seen_bare)


def close_unanswered(box):
    task = held_task(box, "a-worker")
    box.herdr([agent("a-worker", 2)])
    box.state.write_text(json.dumps(state(agent("a-worker", 2), down=99)))
    done = box.run([SCRIPTS / "use-session.py", "close", "a-worker"], TEAMWORK_CLOSE_SESSION_TIMEOUT="2")
    held = "\nholders: a-worker\n" in box.python(SCRIPTS / "use-board.py", "read", task).stdout
    return done.returncode == 1 and "herdr gives no list" in done.stderr and held, (held, done.returncode, done.stdout, done.stderr)


def both(first, second):
    def case(box):
        seen = first(replay_probe.Sandbox(box.work / "one")), second(replay_probe.Sandbox(box.work / "two"))
        return all(ok for ok, _ in seen), [detail for ok, detail in seen if not ok]
    return case


ID = {name: str(uuid.uuid4()) for name in ("a-worker", "b-manager", "b-manager-next", "c-worker", "d-worker", "e-worker", "f-worker", "g-worker")}
OTHER = str(uuid.uuid4())  # new ids each run, since a process list shows the stand-ins of a run beside this one too


def kept(box, name, folder=None, ago=0, own_id=None, kickoff=True):
    """The session NAME as Claude Code and teamwork leave it on disk, its last line written AGO seconds before now; without KICKOFF its transcript is one a `/clear` opened, which holds neither a kick-off nor a reply."""
    folder, own_id = folder or (box.worktree(name) if name.endswith("-worker") else box.repository), own_id or ID[name]
    said = replay_probe.kick_off(name, "b-manager", 1) if name.endswith("-worker") and kickoff else "route the work"
    transcript = replay_probe.keep_session(box, name, own_id, folder, said, *((("claude-sonnet-5-6", "medium"), ("<synthetic>", "low")) if kickoff else ()))
    os.utime(transcript, (time.time() + 1 - ago,) * 2)
    return transcript


def running_as(box, name, *words, own_id=None, resumed=True):
    own_id = own_id or ID[name]
    return replay_probe.ClaudeProcess(box, own_id, *(["--resume", own_id] if resumed else []), *words)


def row(box, name, number, status="idle", own_id=None, **more):
    return agent(name, number, status, **{"agent_session": {"value": own_id or ID[name]}, "cwd": str(box.worktree(name) if name.endswith("-worker") else box.repository), **more})


def held_task(box, *names):
    return box.task("Probe a held task", holders=" ".join(names))


def restore(box, *argv):
    """(the finished `restore`, its `starts` the words of each `claude` herdr started by name and pane; what a failure shows)."""
    box.calls.unlink(missing_ok=True)
    done = box.run([SCRIPTS / "use-session.py", "restore", *argv], TEAMWORK_RESTORE_SESSION_SETTLE="0", TEAMWORK_START_SESSION_TIMEOUT="60", TEAMWORK_CLOSE_SESSION_TIMEOUT="60",
                   TEAMWORK_RENAME_SESSION_DRAFT_WAIT="60")
    calls = box.herdr_calls()
    assert argv or all(call[:2] == ["agent", "list"] for call in calls), calls
    done.starts = [(call[2], call[call.index("--pane") + 1], call[call.index("--") + 1:]) for call in calls if call[:2] == ["agent", "start"]]
    return done, (done.returncode, done.stdout, done.stderr, done.starts)


def resumed(done):
    """The words of the one `claude` the finished `restore` DONE started, [] when it started none or several."""
    return done.starts[0][2] if len(done.starts) == 1 else []


def typed(box):
    return [call for call in box.herdr_calls() if call[:2] == ["agent", "prompt"]]


def end_with_row(box, running, name="a-worker"):
    """Ends RUNNING, the process of NAME, a moment after its row left herdr, as Claude Code does; a daemon, so a close that never comes leaves the case to fail and not to hang."""
    def end():
        while any(name == each.get("name") or ID[name] == (each.get("agent_session") or {}).get("value") for each in box.herdr_state()["agents"]):
            time.sleep(0.1)
        time.sleep(1)
        running.__exit__()
    threading.Thread(target=end, daemon=True).start()


def whole(words, name, off, model, effort, own_id=None):
    value = lambda option: words[words.index(option) + 1] if option in words else None
    return (value("--resume"), value("--name"), value("--disallowedTools"), value("--model"), value("--effort")) == (own_id or ID[name], name, off, model, effort) \
        and "--plugin-dir" in words and "--settings" in words


WORKER, MANAGER = ("Artifact,AskUserQuestion,ReportFindings", "claude-sonnet-5-6", "medium"), ("Artifact,Workflow,ReportFindings", "opus", "low")


def shell_pane(box, name, pane, workspace="w1"):
    folder = box.worktree(name) if name.endswith("-worker") else box.repository
    return {"pane_id": f"{workspace}:p{pane}", "tab_id": f"{workspace}:t{pane}", "workspace_id": workspace, "label": name, "terminal_id": f"new-{name}", "cwd": str(folder)}


def set_state(box, *agents, **more):
    box.state.write_text(json.dumps(state(*agents, **more)))


def team(box):
    task = held_task(box, "a-worker")
    kept(box, "a-worker")
    kept(box, "b-manager")
    return task


def reboot(box):
    task = team(box)
    set_state(box, shells=[shell_pane(box, "a-worker", 2), shell_pane(box, "b-manager", 1)])
    (listed, seen), (first, seen_first), (second, seen_second) = restore(box), restore(box, "--all"), restore(box, "--all")
    heads = lambda done: [line.split(":")[0] for line in done.stdout.splitlines()]
    return listed.returncode == first.returncode == second.returncode == 0 and f"holds #{task}" in listed.stdout and heads(listed) == ["missing b-manager", "missing a-worker"] \
        and [start[:2] for start in first.starts] == [("b-manager", "w1:p1"), ("a-worker", "w1:p2")] and whole(first.starts[0][2], "b-manager", *MANAGER) \
        and whole(first.starts[1][2], "a-worker", *WORKER) and not second.starts and heads(second) == ["back b-manager", "back a-worker"], (seen, seen_first, seen_second)


def state_lost(box):
    team(box)
    set_state(box)
    (alone, seen_alone), (lost, seen) = restore(box, "a-worker"), restore(box, "--all")
    places = {each["name"]: each["workspace_id"] for each in box.herdr_state()["agents"]}
    return alone.returncode == 1 and not alone.starts and "bring that one back first" in alone.stdout and [start[0] for start in lost.starts] == ["b-manager", "a-worker"] \
        and places["b-manager"] == places["a-worker"], (seen_alone, seen, places)


def resuming(box):
    team(box)
    manager, worker, results = row(box, "b-manager", 1), row(box, "a-worker", 2), []
    for lists, back, says in ((1, worker, "back a-worker: "), (2, worker, "a-worker: it is live by now"), (2, {**worker, "name": "scratch"}, "not brought back: herdr lists it in pane w1:p2 as scratch")):
        set_state(box, manager, then=[lists, state(manager, back)])
        done, seen = restore(box, "--all")
        results.append((not done.starts and says in done.stdout and done.returncode == ("not brought back" in says), seen))
    return all(ok for ok, _ in results), results


def cleared(box):
    team(box)
    kept(box, "a-worker", ago=60)
    kept(box, "a-worker", own_id=OTHER, kickoff=False)
    held_task(box, "c-worker")
    kept(box, "c-worker", kickoff=False)
    held_task(box, "d-worker")
    transcript = kept(box, "d-worker")
    quoted = json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "Run the teamwork:kick-off skill with these arguments: worker d-worker manager b-manager git"}]}})
    transcript.write_text(transcript.read_text().replace("Run the teamwork:kick-off", "Follow the kick-off") + quoted + "\n")  # another's kick-off in a file it read
    queued = kept(box, "a-worker", ago=60)  # its kick-off was typed while a turn ran
    first, *rest = queued.read_text().splitlines()
    first = json.loads(first)
    queued.write_text("\n".join([json.dumps({"type": "attachment", "cwd": first["cwd"], "attachment": {"type": "queued_command", "prompt": first["message"]["content"]}}), *rest]) + "\n")
    os.utime(queued, (time.time() - 60,) * 2)
    set_state(box, agent("b-manager", 1))
    (done, seen), (named, seen_named) = restore(box), restore(box, "a-worker")
    return done.returncode == 0 and whole(resumed(named), "a-worker", *WORKER, own_id=OTHER) and "ended c-worker: its session ended 20" in done.stdout \
        and "cannot be resumed, since its transcript names no model" in done.stdout and "cannot be resumed, since its transcript names no manager" in done.stdout, (seen, seen_named)


def live(box):
    kept(box, "a-worker")
    kept(box, "b-manager")
    kept(box, "a-worker", own_id=OTHER, ago=-60)
    manager, worker = row(box, "b-manager", 1), row(box, "a-worker", 2, "working")
    results, first = [], "bare a-worker: it runs without its role's limits"
    with running_as(box, "a-worker"):
        for rows, says, words in ((worker, first, "it is live; to restart it"), ({**worker, "name": None}, first, "herdr lost its name"),
                                  ({**worker, "name": "scratch"}, "unsure a-worker: ", "herdr lists it in pane w1:p2 as scratch; a `claude` of it runs as pid"), (None, "unsure a-worker: ", "in no pane herdr lists")):
            set_state(box, manager, *([rows] if rows else []))
            (done, seen), (named, seen_named) = restore(box), restore(box, "a-worker")
            results.append((says in done.stdout and words in done.stdout and done.stdout.count("a-worker:") == 1 and (says == first or not resumed(named) and not named.starts), (seen, seen_named)))
        set_state(box, manager, {**worker, "name": "c-worker"})  # herdr gave it another's name: neither line takes it for that one's
        kept(box, "c-worker")
        done, seen = restore(box, "c-worker")
        results.append(("unsure c-worker: herdr lists a session kept as a-worker in pane w1:p2 as c-worker; its session ended 20" in done.stdout and not resumed(done), seen))
        set_state(box, manager, worker)
        done, seen = restore(box, "a-worker")
        results.append((done.returncode == 0 and "and is working; run this again once it is idle" in done.stdout and not typed(box) and not done.starts, seen))
        with running_as(box, "a-worker", own_id=OTHER):
            done, seen = restore(box, "a-worker")
        results.append(("unsure a-worker: herdr lists it in pane w1:p2 as a-worker; a `claude` of it runs as pid" in done.stdout and not resumed(done), seen))
        with running_as(box, "a-worker"):  # one session resumed twice
            done, seen = restore(box, "a-worker")
        results.append(("unsure a-worker: " in done.stdout and done.stdout.count("runs as pid") == 2 and not resumed(done), seen))
        set_state(box, manager, {**worker, "name": None})
        done, seen = restore(box, "a-worker")
        results.append(("bare a-worker: named again in pane w1:p2; it runs without" in done.stdout and [each["name"] for each in box.herdr_state()["agents"]] == ["b-manager", "a-worker"]
                        and not done.starts, seen))
    kept(box, "c-worker", kickoff=False)
    with running_as(box, "c-worker"):
        set_state(box, manager, row(box, "c-worker", 3))
        done, seen = restore(box, "c-worker")
        results.append(("bare c-worker: " in done.stdout and done.returncode == 1 and "names no model and effort; it still runs without" in done.stdout and not typed(box) and not resumed(done), seen))
    with running_as(box, "a-worker", own_id=OTHER):  # herdr lists one session of the name, and another runs
        set_state(box, manager, worker)
        done, seen = restore(box, "a-worker")
    results.append(("unsure a-worker: " in done.stdout and "in no pane herdr lists" in done.stdout and not resumed(done), seen))
    with running_as(box, "a-worker") as running:  # herdr gives no session id, so the process tells which one runs, and which one the call resumes
        set_state(box, manager, agent("a-worker", 2))
        end_with_row(box, running)
        done, seen = restore(box, "a-worker")
        results.append((done.stdout.startswith("bare a-worker: resumed at ") and whole(resumed(done), "a-worker", *WORKER), seen))
        (box.config / "teamwork" / "session-names" / f"{ID['a-worker']}.json").unlink()  # its name was not kept, but its words resume a session of the name
    with running_as(box, "a-worker", "--name", "a-worker"):
        set_state(box, manager)
        done, seen = restore(box, "a-worker")
        results.append(("unsure a-worker: a `claude` of it runs as pid" in done.stdout and not resumed(done), seen))
    kept(box, "a-worker")
    cleared = str(uuid.uuid4())
    write(box.config / "teamwork" / "session-names", f"{cleared}.json", json.dumps({"name": "a-worker"}))
    set_state(box, manager, {**row(box, "a-worker", 2, own_id=cleared), "name": None})
    done, seen = restore(box, "a-worker")
    results.append(("unsure a-worker: herdr lists it in pane w1:p2 with no name" in done.stdout and not resumed(done), seen))
    write(box.config / "teamwork" / "session-names", f"{OTHER}.json", json.dumps({"name": "scratch"}))
    kept(box, "a-worker", ago=60)
    after = str(uuid.uuid4())
    kept(box, "a-worker", own_id=after, kickoff=False)
    for listed in (row(box, "a-worker", 2, own_id=after), agent("a-worker", 2)):
        with running_as(box, "a-worker", own_id=after) as running:  # it was cleared, so only the session before it tells its manager and model
            set_state(box, manager, listed)
            end_with_row(box, running)
            done, seen = restore(box, "a-worker")
            results.append((whole(resumed(done), "a-worker", *WORKER, own_id=after), seen))
    (box.config / "projects" / "a-worker" / f"{after}.jsonl").unlink()
    set_state(box, manager, {**row(box, "a-worker", 2, own_id=cleared), "name": None, "cwd": str(box.work)})  # cleared just now in another repository
    done, seen = restore(box, "a-worker")
    results.append(("missing a-worker: " in done.stdout, seen))
    for rows in ({**worker, "name": None}, {**worker, "name": "scratch"}, row(box, "a-worker", 2, own_id=OTHER)):  # herdr lists its session though no process shows, or one kept as another's
        set_state(box, manager, rows)
        done, seen = restore(box, "a-worker")
        results.append(("unsure a-worker: herdr lists " in done.stdout and not resumed(done), seen))
    with running_as(box, "b-manager", resumed=False):
        set_state(box, manager)
        done, seen = restore(box, "b-manager")
        results.append((done.stdout == "back b-manager: it is live\n", seen))
    return all(ok for ok, _ in results), results


def starting(box):
    kept(box, "a-worker")
    kept(box, "b-manager")
    held_task(box, "a-worker")
    set_state(box, row(box, "b-manager", 1))
    results = []
    for own_id, words in ((OTHER, ["--name", "a-worker"]), (None, ["--resume", ID["a-worker"]])):
        with replay_probe.ClaudeProcess(box, own_id, *words):
            done, seen = restore(box, "a-worker")
        results.append(("unsure a-worker: a `claude` of it runs as pid" in done.stdout and not resumed(done), seen))
    return all(ok for ok, _ in results), results


def elsewhere(box):
    kept(box, "a-worker", folder=box.work / "elsewhere")
    kept(box, "b-manager", folder=box.work / "elsewhere", own_id=OTHER)
    held_task(box, "a-worker", "b-manager")
    set_state(box, row(box, "b-manager", 1, own_id=OTHER))
    other, seen = restore(box)
    kept(box, "b-manager-next", ago=-60)
    beside, seen_beside = restore(box)
    box.git("worktree", "add", "-q", str(box.work / "aside"), "-b", "aside")
    kept(box, "a-worker", folder=box.work / "aside")
    set_state(box, row(box, "a-worker", 2))
    aside, seen_aside = restore(box, "a-worker")
    loose = [box.work / name for name in ("loose", "other")]
    for folder in loose:
        folder.mkdir()
    box.git("init", "-q", str(box.repository / "vendor" / "inner"))
    kept(box, "a-worker", folder=box.repository / "vendor" / "inner")
    set_state(box)
    nested, seen_nested = restore(box, "a-worker")
    (box.config / "projects" / "b-manager-next" / f"{ID['b-manager-next']}.jsonl").unlink()
    kept(box, "b-manager")
    kept(box, "b-manager-next", folder=box.work / "elsewhere", own_id=OTHER)
    set_state(box, row(box, "b-manager-next", 1, own_id=OTHER))
    next_taken, seen_next = restore(box, "b-manager")
    kept(box, "b-manager")
    kept(box, "b-manager-next", ago=-60)
    set_state(box, row(box, "b-manager-next", 1, own_id=OTHER))
    stale, seen_stale = restore(box, "b-manager")
    taken = "unsure b-manager: herdr lists a session of another repository, in "
    return "awaited a-worker: no session of this name was kept" in other.stdout and taken in other.stdout and taken in beside.stdout and "back a-worker: it is live" in aside.stdout \
        and "awaited a-worker: " in nested.stdout and "missing b-manager: " in next_taken.stdout and resumed(next_taken) and ", and b-manager-next ended later" in stale.stdout and not resumed(stale) \
        and not inside(*map(str, loose)), (seen, seen_beside, seen_aside, seen_nested, seen_next, seen_stale)


def two_managers(box):
    results = []
    for older, later in (("b-manager", "b-manager-next"), ("b-manager-next", "b-manager")):
        kept(box, older, ago=60)
        kept(box, later)
        kept(box, "a-worker")
        set_state(box, row(box, "a-worker", 2))  # a worker that expects the manager, whichever of the two it is
        done, seen = restore(box)
        results.append((f"unsure {older}: its session ended 20" in done.stdout and f", and {later} ended later" in done.stdout and "no task" not in done.stdout and f"missing {later}: " in done.stdout, seen))
    kept(box, "b-manager", ago=60)
    kept(box, "b-manager-next")
    set_state(box, row(box, "b-manager", 1))
    done, seen = restore(box)
    results.append(("unsure b-manager-next: " in done.stdout and ", and b-manager lives" in done.stdout and "back b-manager: " in done.stdout, seen))
    with running_as(box, "b-manager-next"):
        for rows in ([], [{**row(box, "b-manager-next", 1), "name": None}], [{**row(box, "b-manager-next", 1), "name": "scratch"}]):  # however herdr lists the one that runs
            set_state(box, *rows)
            done, seen = restore(box, "b-manager")
            results.append(("unsure b-manager: " in done.stdout and ", and b-manager-next lives" in done.stdout and not resumed(done), seen))
    (box.config / "projects" / "a-worker" / f"{ID['a-worker']}.jsonl").unlink()
    kept(box, "b-manager-next", folder=box.repository / "gone")
    set_state(box)
    done, seen = restore(box)
    results.append(("missing b-manager: " in done.stdout and "no task or live session expects it" in done.stdout and "ended b-manager-next: " in done.stdout, seen))
    for name in ("b-manager", "b-manager-next"):
        (box.config / "projects" / name / f"{ID[name]}.jsonl").unlink()
    kept(box, "a-worker")
    set_state(box, row(box, "a-worker", 2))
    done, seen = restore(box)
    results.append(("awaited b-manager: no session of this name was kept" in done.stdout, seen))
    return all(ok for ok, _ in results), results


def gone_folder(box):
    kept(box, "d-worker", ago=3600)
    task = held_task(box, "a-worker", "c-worker", "d-worker", "e-worker")
    kept(box, "e-worker")
    time.sleep(3)  # past the second `kept` dates a session ahead, as the board's times are whole seconds
    box.python(SCRIPTS / "use-board.py", "hold", task, "--holders", "a-worker c-worker d-worker e-worker f-worker")  # held on, e-worker's hold is as old as before
    kept(box, "a-worker", folder=box.repository / "removed")
    set_state(box, agent("b-manager", 1))
    (done, seen), (named, seen_named) = restore(box), restore(box, "a-worker")
    return f"since its folder {box.repository / 'removed'} is gone; route its work anew" in done.stdout and "awaited c-worker: no session of this name was kept" in done.stdout \
        and ", before it was given this work and holds" in done.stdout and "awaited d-worker: " in done.stdout and not resumed(named) \
        and "missing e-worker: " in done.stdout, (seen, seen_named)


def bare(box):
    held_task(box, "a-worker")
    kept(box, "a-worker")
    kept(box, "b-manager")
    manager, worker, results = row(box, "b-manager", 1), row(box, "a-worker", 2), []
    with running_as(box, "a-worker"):
        for argv, agents, words in ((["--all"], [manager, worker], "to restart it with them once it is idle"), (["--all"], [manager, {**worker, "name": None}], "named again in pane w1:p2; it runs without"),
                                    (["a-worker"], [worker], "its manager b-manager is not live")):
            set_state(box, *agents)
            done, seen = restore(box, *argv)
            results.append((not done.starts and not typed(box) and "bare a-worker: " in done.stdout and words in done.stdout, seen))
    with running_as(box, "a-worker"), subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE, env={**os.environ, "CLAUDE_CODE_SESSION_ID": ID["a-worker"]}) as work:
        set_state(box, manager, worker)
        done, seen = restore(box, "a-worker")
        work.kill()
        results.append((not done.starts and not typed(box) and "its background command `" in done.stdout and "still runs" in done.stdout, seen))
    kept(box, "b-manager-next", ago=-60)
    set_state(box, row(box, "b-manager-next", 1))  # its manager lives as the successor alone
    done, seen = restore(box, "a-worker")
    results.append((whole(resumed(done), "a-worker", *WORKER) and done.starts[0][1].startswith("w1:"), seen))
    (box.config / "projects" / "b-manager-next" / f"{ID['b-manager-next']}.jsonl").unlink()
    for listed in (worker, {**worker, "name": None}):
        with running_as(box, "a-worker") as running:
            set_state(box, manager, listed)
            end_with_row(box, running)
            done, seen = restore(box, "a-worker")
            results.append((done.returncode == 0 and whole(resumed(done), "a-worker", *WORKER) and done.starts[0][1].startswith("w1:"), seen))
    kept(box, "b-manager-next")
    with running_as(box, "b-manager") as running, running_as(box, "b-manager-next"):
        set_state(box, manager, row(box, "b-manager-next", 2))
        end_with_row(box, running, "b-manager")
        done, seen = restore(box, "b-manager")
        results.append((done.returncode == 0 and whole(resumed(done), "b-manager", *MANAGER), seen))
    return all(ok for ok, _ in results), results


def idle_manager(box):
    kept(box, "b-manager", ago=40 * 24 * 3600)
    set_state(box)
    done, seen = restore(box, "--all")
    return done.returncode == 0 and not done.starts and "no task or live session expects it" in done.stdout, seen


def unnamed(box):
    held_task(box, "a-worker")
    kept(box, "a-worker")
    kept(box, "b-manager", ago=60)
    results = []
    kept(box, "b-manager", folder=box.work / "elsewhere", own_id=OTHER)
    foreign = row(box, "b-manager", 1, own_id=OTHER)
    set_state(box, foreign)
    done, seen = restore(box, "a-worker")
    results.append((done.returncode == 1 and not done.starts and "b-manager is not live in this repository" in done.stdout, seen))
    with running_as(box, "a-worker"):
        set_state(box, foreign, row(box, "a-worker", 2))
        done, seen = restore(box, "a-worker")
        results.append((done.returncode == 1 and not done.starts and not typed(box), seen))
    with running_as(box, "a-worker", "--disallowedTools", "x"):
        set_state(box, row(box, "b-manager", 1, own_id=ID["b-manager"]), {**row(box, "a-worker", 2), "name": None})
        done, seen = restore(box, "--all")
        names = [each["name"] for each in box.herdr_state()["agents"]]
        results.append((done.returncode == 0 and not done.starts and names == ["b-manager", "a-worker"] and "unnamed a-worker: named again" in done.stdout, seen))
    return all(ok for ok, _ in results), results


def unheld(box):
    task = held_task(box, "a-worker")
    kept(box, "a-worker")
    box.board("hold", task, "--holders", "")
    kept(box, "b-manager")
    set_state(box, row(box, "b-manager", 1))
    refused, seen_refused = restore(box, "a-worker")
    asked = re.search(r"an open task it was the last to hold by `use-board\.py (decide <task> [^`]+)`", refused.stdout)
    if not asked:
        return False, seen_refused
    box.board(*(task if word == "<task>" else word for word in shlex.split(asked[1])), claude=["--name", "b-manager"])
    done, seen = restore(box, "a-worker")
    set_state(box, row(box, "b-manager", 1))
    (box.repository / ".git" / "teamwork" / "store.git" / "HEAD").unlink()  # git takes the folder for no repository
    unread, seen_unread = restore(box, "a-worker")
    if unread.returncode == 0 or unread.starts or "holds no open task" in unread.stdout + unread.stderr or not unread.stderr.strip():
        return False, seen_unread
    return refused.returncode == 1 and not refused.starts and "missing a-worker: not brought back: it holds no open task" in refused.stdout \
        and done.returncode == 0 and whole(resumed(done), "a-worker", *WORKER), (seen_refused, seen)


def other_pane(box):
    held_task(box, "a-worker")
    kept(box, "a-worker")
    kept(box, "b-manager")
    results = []
    for pane in ({**shell_pane(box, "a-worker", 2), "cwd": str(box.work)}, shell_pane(box, "a-worker", 2, "w5")):
        set_state(box, agent("b-manager", 1), shells=[pane])
        done, seen = restore(box, "a-worker")
        results.append((done.returncode == 0 and len(done.starts) == 1 and done.starts[0][1] != pane["pane_id"] and done.starts[0][1].startswith("w1:"), seen))
    return all(ok for ok, _ in results), results


def begin(box, name, *flags, words=None, cwd=None, settle=0):
    """(the finished `start` of NAME, how many sessions it had herdr start, what a failure shows)"""
    worker = name.endswith("-worker")
    box.calls.unlink(missing_ok=True)
    done = box.run([SCRIPTS / "use-session.py", "start", name, box.worktree(name) if worker else box.repository,
                    words or (f"worker {name} manager b-manager git+file:///r/.git/refs/teamwork-blackboard/1" if worker else "route the work"), "--model", "opus", "--effort", "low", *flags],
                   cwd=cwd, TEAMWORK_START_SESSION_TIMEOUT="60", TEAMWORK_RESTORE_SESSION_SETTLE=str(settle))
    starts = sum(call[:2] == ["agent", "start"] for call in box.herdr_calls())
    return done, starts, (done.returncode, done.stdout, done.stderr, starts)


def start(box):
    box.route_task("deep")
    team(box)
    manager, results = row(box, "b-manager", 1), []

    def expect(says, name, *flags, rows=(), **more):
        set_state(box, *rows)
        done, starts, seen = begin(box, name, *flags, **more)
        results.append((done.returncode == 1 and not starts and all(word in done.stderr for word in says) if says else done.returncode == 0 and starts == 1, seen))
    expect(["ended while it held", "restore a-worker`, or pass --fresh"], "a-worker", rows=[manager])
    with running_as(box, "a-worker"):
        expect(["runs as pid"], "a-worker", "--fresh", rows=[manager])
        expect(["herdr lost its name"], "a-worker", "--fresh", rows=[manager, {**row(box, "a-worker", 2), "name": None}])
    expect(["a-worker is already live"], "a-worker", "--fresh", rows=[manager, row(box, "a-worker", 2)])
    expect(None, "a-worker", "--fresh", rows=[manager])
    kept(box, "c-worker")
    with running_as(box, "b-manager"):
        expect(["b-manager is not live"], "c-worker", rows=[{**manager, "name": None}])
    expect(None, "c-worker", rows=[manager])  # it held nothing
    kept(box, "b-manager", ago=60)
    kept(box, "b-manager-next")
    expect(["b-manager-next runs in the place of b-manager"], "b-manager", "--fresh", rows=[row(box, "b-manager-next", 1)])
    expect(None, "b-manager", "--fresh")
    succeed = {"words": "succeed b-manager"}
    with running_as(box, "b-manager-next"):
        for name in (None, "scratch"):
            expect(["b-manager-next: "], "b-manager-next", rows=[manager, {**row(box, "b-manager-next", 2), "name": name}], **succeed)
    expect(None, "b-manager-next", rows=[manager], **succeed)
    return all(ok for ok, _ in results), results


def record(kind, minute=0, **more):
    return {"type": kind, "isSidechain": False, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - 3600 + minute)), **more}


def message(kind, content, **more):
    return record(kind, message={"role": kind, "content": content}, **more)


CLOSED = record("system", subtype="turn_duration")  # a turn that ended
LIMIT = message("assistant", [{"type": "text", "text": "You've hit your weekly limit"}], isApiErrorMessage=True)


def ended(box, *rows, compacted=0, days=0.0, name="b-manager", opened=0, **more):
    """The manager NAME as it ended DAYS ago, compacted that many times, its first stamp OPENED seconds after an hour ago, its transcript closing with ROWS."""
    transcript = kept(box, name, **more)
    squeezed = [each for left in reversed(range(compacted)) for each in (record("system", subtype="compact_boundary"), message("user", f"A summary, {left} before the last.", isCompactSummary=True))]
    with transcript.open("a") as file:
        file.writelines(json.dumps(row, separators=(",", ":")) + "\n" for row in ({**CLOSED, "timestamp": record("system", opened)["timestamp"]}, *squeezed, *rows))
    os.utime(transcript, (time.time() - days * 86400,) * 2)
    return transcript


def returned(box, *flags, name="b-manager", **more):
    """(the id a `start` of the ended manager resumed, None when it began anew, "" when it started none or several; its output; the prompts typed; what a failure shows)"""
    done, starts, seen = begin(box, name, *flags, **more)
    words = next((call for call in box.herdr_calls() if call[:2] == ["agent", "start"]), [])
    resumed_id = words[words.index("--resume") + 1] if "--resume" in words else None
    return resumed_id if done.returncode == 0 and starts == 1 else "", done.stdout, [call[2:] for call in typed(box)], seen


def told_start(task_id, notice_first):
    """The rows of a background command TASK_ID that started, its end told before its result with NOTICE_FIRST, else never."""
    notice = record("queue-operation", operation="enqueue", content=f"<task-notification>\n<task-id>{task_id}</task-id>\n<status>completed</status>\n<summary>x</summary>\n</task-notification>")
    return [message("assistant", [{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {"command": "sleep 9"}}]), *([notice] if notice_first else []),
            message("user", [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "started"}], toolUseResult={"backgroundTaskId": task_id}), CLOSED]


def return_row(box):
    set_state(box)
    mine, results = ID["b-manager"], []
    never, error, ran, other = "its last turn never ended", "cut its last turn off", "its background work still ran", "it had finished its work and ended no more than 7 days ago"
    old = "it ended more than 7 days ago"
    heartbeat = json.loads(json.dumps(work("b1")).replace("sleep 9", "python3 /x/monitors/print-team-gaps.py me"))  # it runs as long as its session, so it is no work left
    local = [message("user", "<command-name>/exit</command-name>"), message("user", "<local-command-stdout>Bye</local-command-stdout>")]
    for rows, days, expected, why in (
            ([message("user", "go on")], 8, mine, never), ([message("user", "go on"), message("assistant", [])], 8, mine, never), ([message("user", "go on"), LIMIT], 8, mine, error), ([message("user", "go on"), LIMIT, CLOSED], 8, mine, error), ([LIMIT, message("user", "go on"), CLOSED], 8, None, old),
            (told_start("b1", False), 8, mine, ran), ([*work("b1"), CLOSED, work("b1", ends="killed")[-1]], 8, mine, ran), ([*heartbeat, CLOSED], 8, None, old), ([*heartbeat, CLOSED, work("b1", ends="killed")[-1]], 8, None, old), (told_start("b1", True), 8, None, old),
            ([*work("a1", tool="Agent"), waiting("a1", 8 * 86400 + 100), CLOSED], 8, mine, ran), ([*work("a1", tool="Agent"), waiting("a1", 8 * 86400 + 4000), CLOSED], 8, None, old), (local, 8, None, old),
            ([message("user", "[Request interrupted by user]")], 8, None, old), ([LIMIT, message("user", "[Request interrupted by user]")], 8, None, old), ([message("user", "sub", isSidechain=True)], 8, None, old),
            ([], 7.1, None, old), ([], 6.9, mine, other), ([], 0, mine, other)):
        written = ended(box, *rows, compacted=30, days=days).stat().st_mtime
        set_state(box)
        got, out, prompts, seen = returned(box)
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(written))
        told = [prompt for prompt in prompts if prompt[0] == "b-manager" and "kick-off skill with these arguments: route the work" in prompt[1]]
        results.append((got == expected and f"session {mine} last wrote {when}; by the rule" in out and why in out and len(told) == len(prompts) == 1, (rows, seen)))
    task = box.task("Probe an open question")
    ended(box, days=8)
    ask = box.python(SCRIPTS / "use-board.py", "comment", task, "--blocked", "may it ship", "--asks", "owner", "--option", "yes", "--option", "no", claude=["--name", "b-manager-next"])
    for opened, rows, waits in ((0, [record("system", 7200, subtype="turn_duration")], True), (7200, [], False)):  # it wrote on after it asked; an earlier session asked
        ended(box, *rows, days=8, opened=opened)
        set_state(box)
        got, out, _, seen = returned(box)
        results.append((got == (mine if waits else None) and (f"its question on #{task} waits" if waits else old) in out, (opened, seen)))
    ended(box, days=8)
    for answered in (False, True):
        if answered:
            who, how = box.decider("owner", "yes, ship it", manager="b-manager")
            box.board("decide", task, "--decision", "It may ship", *how, "--answers", ask.stdout.split()[0], **who)
        set_state(box)
        got, out, _, seen = returned(box)
        results.append((got == (None if answered else mine) and (old if answered else f"its question on #{task} waits for an answer") in out, seen))
    ended(box, days=9)
    ended(box, name="b-manager-next", days=8)
    set_state(box)
    got, out, _, seen = returned(box)
    results.append((got is None and f"b-manager-next: session {ID['b-manager-next']}" in out, seen))
    ended(box, name="b-manager-next")
    set_state(box)
    got, out, prompts, seen = returned(box)
    results.append((got == ID["b-manager-next"] and prompts[0][0] == "b-manager-next", seen))
    set_state(box, live := row(box, "b-manager-next", 1))
    done, starts, seen = begin(box, "b-manager")
    results.append((done.returncode == 1 and not starts and "hand it the work" in done.stderr, seen))
    set_state(box, {**live, "name": "b-manager", "agent_session": {"value": mine}})
    done, starts, seen = begin(box, "b-manager")
    results.append((done.returncode == 1 and not starts and "already live: hand it the work" in done.stderr, seen))
    ended(box, days=8)
    set_state(box, then=[1, state(row(box, "b-manager", 1))])  # herdr, just started, resumes it a moment later
    done, starts, seen = begin(box, "b-manager")
    results.append((done.returncode == 1 and not starts and "already live: hand it the work" in done.stderr, seen))
    ended(box, days=8)
    set_state(box)
    box.calls.unlink(missing_ok=True)

    def resume_late():
        while not box.calls.exists():
            time.sleep(0.05)
        time.sleep(1)
        set_state(box, row(box, "b-manager", 1))
    threading.Thread(target=resume_late, daemon=True).start()
    done, starts, seen = begin(box, "b-manager", settle=6)
    results.append((done.returncode == 1 and not starts and "already live: hand it the work" in done.stderr, seen))
    return all(ok for ok, _ in results), [detail for ok, detail in results if not ok]


def return_word(box):
    held_task(box, "a-worker")
    kept(box, "a-worker")
    ended(box, days=8)
    set_state(box)
    results = []
    got, out, _, seen = returned(box, "--fresh")
    results.append((got is None, seen))
    ended(box)
    set_state(box)
    got, _, _, seen = returned(box, "--allow", "Workflow")
    words = next(call for call in box.herdr_calls() if call[:2] == ["agent", "start"])
    results.append((got == ID["b-manager"] and words[words.index("--disallowedTools") + 1] == "Artifact,ReportFindings", seen))
    ended(box, message("user", "go on"))
    set_state(box)
    got, out, _, seen = returned(box, "--fresh")
    results.append((got is None and "`--fresh` starts it anew" in out and "hand-off" not in out, seen))
    ended(box, days=8)
    set_state(box)
    done, seen = restore(box)
    results.append(("by the rule it starts anew, since it ended more than 7 days ago" in done.stdout and "run `use-session.py start b-manager`, which does so" in done.stdout, seen))
    done, seen = restore(box, "b-manager")
    results.append((whole(resumed(done), "b-manager", *MANAGER) and "by the rule it starts anew" in done.stdout, seen))
    set_state(box)
    done, seen = restore(box, "--all")
    names = [(start[0], "--resume" in start[2]) for start in done.starts]
    places = {each["name"]: each["workspace_id"] for each in box.herdr_state()["agents"]}
    results.append((done.returncode == 0 and names == [("b-manager", False), ("a-worker", True)] and places["b-manager"] == places["a-worker"]
                    and any(call[3].endswith("be b-manager again and go on with its open tasks") for call in typed(box)), seen))
    ended(box)
    set_state(box)
    done, seen = restore(box)
    results.append(("by the rule it is resumed" in done.stdout and "restore b-manager`" not in done.stdout and "run `use-session.py start b-manager`, which does so" in done.stdout, seen))
    done, seen = restore(box, "--all")
    results.append((whole(done.starts[0][2] if done.starts else [], "b-manager", *MANAGER), seen))
    return all(ok for ok, _ in results), [detail for ok, detail in results if not ok]


def return_words_alone(box):
    box.task("Probe the hand-off task")
    results, left = [], box.repository / ".git" / "teamwork" / "succession" / "b-manager-next.md"
    write(left.parent, left.name, "## Transcripts\n- `/no/such.jsonl`\n")
    ended(box, CLOSED)
    set_state(box)
    got, _, _, seen = returned(box)
    results.append((got == ID["b-manager"] and left.exists(), seen))
    for refused in ("start", "prompt"):  # herdr refuses the launch, or the kick-off, so the ended one may still be resumed
        set_state(box, silent=["agent", refused, 1])
        done, _, seen = begin(box, "b-manager", "--fresh")
        results.append((done.returncode == 1 and left.exists(), seen))
    ended(box, CLOSED, compacted=2, days=8)
    set_state(box)
    aside = box.init(box.work / "aside")  # the caller stands in another repository
    done, starts, seen = begin(box, "b-manager", cwd=aside)
    prompts = [call[3] for call in typed(box)]
    results.append((done.returncode == 0 and starts == 1 and len(prompts) == 1 and prompts[0].endswith("route the work") and "hand-off" not in done.stdout and not left.exists(), seen))
    set_state(box)
    done, starts, seen = begin(box, "trust-manager", cwd=aside)  # the caller's repository, not the started one, says whose folder may be trusted
    results.append((done.returncode == 1 and "the owner must accept it" in done.stderr and not any(call[:2] == ["agent", "send-keys"] for call in box.herdr_calls()), seen))
    kept(box, "b-manager", folder=box.repository / "gone")
    set_state(box)
    got, out, _, seen = returned(box)
    results.append((got is None and "cannot be resumed, as its folder " in out and "hand-off" not in out and not left.exists(), seen))
    return all(ok for ok, _ in results), [detail for ok, detail in results if not ok]


def work(task_id, description=None, tool="Bash", ends=None):
    """The rows of background work TASK_ID that TOOL started, called DESCRIPTION, and the notice of its status ENDS, if any, as the session's own queue keeps it."""
    call, result = f"toolu_{task_id}", {"backgroundTaskId": task_id} if tool == "Bash" else {"status": "async_launched", "agentId": task_id}
    notice = record("queue-operation", operation="enqueue", content=f"<task-notification>\n<task-id>{task_id}</task-id>\n<status>{ends}</status>\n<summary>x</summary>\n</task-notification>")
    return [message("assistant", [{"type": "tool_use", "id": call, "name": tool, "input": {"command": "sleep 9", **({"description": description} if description else {})}}]),
            message("user", [{"type": "tool_result", "tool_use_id": call, "content": f"agentId: {task_id} (internal)"}], toolUseResult=result), *([notice] if ends else [])]


def waiting(task_id, ago):
    """The notice, told AGO seconds before now, that the agent TASK_ID stopped while its own background work runs."""
    return record("queue-operation", 3600 - ago, operation="enqueue", content=f"<task-notification>\n<task-id>{task_id}</task-id>\n<status>completed</status>\n<summary>Agent \"x\" is waiting on its own background work</summary>\n</task-notification>")


def return_told(box):
    asked = "tell the owner in one report"
    names = ("a-worker", "c-worker", "f-worker", "g-worker")
    first, second, parked, failed, quiet, more = (held_task(box, name) for name in ("a-worker", "c-worker", "d-worker", "f-worker", "g-worker", "a-worker"))
    box.python(SCRIPTS / "use-board.py", "hold", parked, "--holders", "owner")
    by_its_end = [*work("b3", "Run the sweep of every criterion of the task", ends="killed"), *work("b4", ends="killed")]  # a session that is closed tells each work it ran as killed, after all it said
    resumed = [message("assistant", [{"type": "tool_use", "id": "toolu_again", "name": "SendMessage", "input": {"to": "a1"}}]),
               message("user", [{"type": "tool_result", "tool_use_id": "toolu_again", "content": '{"success": true, "resumedAgentId": "a1"}'}])]
    busy = [*work("b0", "Build the page", ends="completed"), *work("b1", "Stop me", ends="killed"), *work("a2", "Look long ago", "Agent"), waiting("a2", 30 * 86400),
            *work("a1", "Judge the change that brings a worker back", "Agent"), *resumed, *[row for row in by_its_end if row["type"] != "queue-operation"], *work("b5", "End by itself", ends="completed")[:2],
            *work("b6", "Told as killed", ends="killed")[:2], message("user", work("b6", ends="killed")[-1]["content"]), CLOSED, work("b5", ends="completed")[-1], *[row for row in by_its_end if row["type"] == "queue-operation"]]
    for name, rows in zip(names, ([CLOSED, message("user", "go on")], busy, [message("user", "go on"), LIMIT, CLOSED], [CLOSED])):
        with kept(box, name).open("a") as file:
            file.writelines(json.dumps(row) + "\n" for row in rows)
    for name in ("d-worker", "e-worker"):
        kept(box, name)
    results = []
    set_state(box, row(box, "b-manager", 1))
    listed, seen = restore(box)
    results.append((asked not in listed.stdout, seen))
    done, seen = restore(box, "--all")
    lines = [line for line in done.stdout.splitlines() if line.startswith("- ")]
    told = {line.split()[1]: line for line in lines}
    died = {"a-worker": '"its last turn"', "c-worker": '"Judge the change that brings a worker back", "Run the sweep of every criterion of the task", "Bash"', "f-worker": '"its last turn"', "g-worker": "nothing"}
    held = {"a-worker": f"#{more} #{first}", "c-worker": f"#{second}", "f-worker": f"#{failed}", "g-worker": f"#{quiet}"}
    results.append((done.returncode == 0 and {start[0] for start in done.starts} == set(names) and done.stdout.count(asked) == 1 and len(lines) == len(told) == len(names)
                    and all(told[name].startswith(f"- {name} is back with {held[name]}, its session ended 20") and told[name].endswith(f" died: {died[name]}") and "stop-work.py pause <task>" in told[name] for name in names), seen))
    again, seen = restore(box, "--all")
    results.append((asked not in again.stdout and not again.starts, seen))
    done, seen = restore(box, "e-worker")
    results.append((not done.starts and asked not in done.stdout, seen))
    set_state(box)
    done, seen = restore(box, "a-worker")
    results.append((done.returncode == 1 and asked not in done.stdout, seen))
    with running_as(box, "a-worker", "--disallowedTools", "x"):
        set_state(box, row(box, "b-manager", 1), {**row(box, "a-worker", 2), "name": None})
        done, seen = restore(box, "a-worker")
    results.append((done.returncode == 0 and "unnamed a-worker: " in done.stdout and not done.starts and asked not in done.stdout, seen))
    return all(ok for ok, _ in results), [detail for ok, detail in results if not ok]


def start_elsewhere(box):
    box.route_task("deep")
    results = []
    for mine in (False, True):
        if mine:
            kept(box, "b-manager")
        kept(box, "b-manager", folder=box.work / "elsewhere", own_id=OTHER)
        foreign = row(box, "b-manager", 1, own_id=OTHER)
        for act, says in ((lambda: begin(box, "a-worker")[0], "b-manager is not live"), (lambda: begin(box, "b-manager", "--fresh")[0], "of another repository"),
                          (lambda: box.run([SCRIPTS / "use-session.py", "close", "b-manager"], TEAMWORK_CLOSE_SESSION_TIMEOUT="60"), "of another repository")):
            set_state(box, foreign)
            done = act()
            results.append((done.returncode == 1 and says in done.stderr and len(box.herdr_state()["agents"]) == 1, (done.returncode, done.stdout, done.stderr)))
    kept(box, "b-manager-next", folder=box.work / "elsewhere", own_id=OTHER)
    set_state(box, row(box, "b-manager", 1), row(box, "b-manager-next", 2, own_id=OTHER))
    done, starts, seen = begin(box, "b-manager-next", words="succeed b-manager")
    results.append((done.returncode == 1 and not starts and "of another repository" in done.stderr, seen))
    return all(ok for ok, _ in results), results


def close_unsure(box):
    task, results = team(box), []
    manager, hidden = row(box, "b-manager", 1), lambda name: {**row(box, "a-worker", 2), "name": name}
    with running_as(box, "a-worker"):
        for agents, more in (([hidden(None)], {}), ([hidden("scratch")], {}), ([row(box, "a-worker", 2, "working")], {"then": [4, state(manager, hidden(None))]})):
            done, _, seen = close(box, manager, *agents, **more)
            results.append((done.returncode == 1 and "nothing closed" in done.stderr and not typed(box), seen))
    read = box.python(SCRIPTS / "use-board.py", "read", task).stdout
    results.append(("holds this no more" not in read, read))
    box.git("worktree", "add", "-q", str(box.work / "aside"), "-b", "aside")
    kept(box, "a-worker", folder=box.work / "aside")
    done, left, seen = close(box, manager, row(box, "a-worker", 2))
    results.append((done.returncode == 0 and left == ["b-manager"], seen))
    return all(ok for ok, _ in results), results


def renamed(box):
    names = lambda own_id: box.config / "teamwork" / "session-names" / f"{own_id}.json"
    begin = lambda own_id, source: shlex.join([sys.executable, str(replay_probe.ROUTER)]) + " <<'EOF'\n" + json.dumps({"hook_event_name": "SessionStart", "source": source, "session_id": own_id}) + "\nEOF"
    rename = f"PYTHONPATH={shlex.quote(str(ROOT / 'lib'))} " + shlex.join([sys.executable, "-c", "import agent; agent.record_name('b-manager')"])
    done = box.run(["/bin/sh", "-c", "\n".join([begin(ID["b-manager-next"], "startup"), rename, begin(OTHER, "clear"), "true"])], claude=["--name", "b-manager-next"],
                   CLAUDE_CODE_SESSION_ID=ID["b-manager-next"])
    found = {own_id: json.loads(names(own_id).read_text())["name"] for own_id in (ID["b-manager-next"], OTHER) if names(own_id).exists()}
    return found == {ID["b-manager-next"]: "b-manager", OTHER: "b-manager"}, (found, done.stdout, done.stderr)


def heartbeat_alone(box):
    set_state(box, agent("b-manager", 1))
    lines = lambda: box.run([ROOT / "monitors" / "print-team-gaps.py", "--polls", "2"], "w1:p1", TEAMWORK_MONITOR_POLL="0.2").stdout.splitlines()
    idle = lines()
    kept(box, "a-worker", ago=3600)
    task = held_task(box, "a-worker")
    set_state(box, agent("b-manager", 1), tabs=[{"tab_id": "w1:t2", "workspace_id": "w1", "label": "a-worker"}])
    awaited = lines()
    with running_as(box, "a-worker", "--name", "a-worker", own_id=OTHER, resumed=False):
        starting = lines()
        kept(box, "c-worker", folder=box.work / "elsewhere")
        set_state(box, agent("b-manager", 1), row(box, "a-worker", 2, own_id=ID["c-worker"]))
        beside = lines()  # beside another repository's session of its name
        set_state(box, agent("b-manager", 1), tabs=[{"tab_id": "w1:t2", "workspace_id": "w1", "label": "a-worker"}])
    kept(box, "a-worker")
    missing = lines()
    kept(box, "a-worker", folder=box.repository / "gone")
    ended = lines()
    (box.config / "projects" / "a-worker" / f"{ID['a-worker']}.jsonl").unlink()
    box.python(SCRIPTS / "use-board.py", "hold", task, "--holders", "b-manager-next")
    unstarted = lines()  # given to a successor yet to start
    kept(box, "b-manager-next")
    kept(box, "b-manager", ago=60)
    set_state(box, row(box, "b-manager", 1))  # a task held by the manager's ended successor: the live one has its place, as `restore` says
    succeeded, listed = lines(), restore(box)[0].stdout
    return len(succeeded) == 1 and succeeded[0].startswith("unsure b-manager-next: ") and ", and b-manager lives" in succeeded[0] and f"holds #{task}" in succeeded[0] and succeeded[0] in listed \
        and len(unstarted) == 1 and beside[0].startswith("unsure a-worker: herdr lists a session of another repository") and unstarted[0].startswith(f"route #{task} ") and not idle and not starting and len(awaited) == len(missing) == len(ended) == 1 and awaited[0].startswith(f"route #{task} is held by no live worker") \
        and missing[0].startswith("missing a-worker: ") and ended[0].startswith("ended a-worker: its session ended 20") and f"holds #{task}, and cannot be resumed" in ended[0], \
        (idle, awaited, starting, beside, missing, ended, unstarted, succeeded, listed)


def heartbeat_wakes(box):
    set_state(box, agent("b-manager", 1))
    with box.monitor("w1:p1", 2000, box.work / "alone.log") as live:
        live.polls(2)
        kept(box, "a-worker", ago=-60)
        held_task(box, "a-worker")
        told = live.until(lambda: "missing a-worker: " in live.text() or live.lists() > 300) and live.text()
    return "missing a-worker: " in str(told), told


def heartbeat(box):
    task = team(box)
    leftover = [{"tab_id": "w1:t2", "workspace_id": "w1", "label": "a-worker"}]
    manager, other = agent("b-manager", 1), agent("c-worker", 3, "working")  # a manager watches while a worker lives

    def lines():
        return box.run([ROOT / "monitors" / "print-team-gaps.py", "--polls", "2"], "w1:p1", TEAMWORK_MONITOR_POLL="0.2").stdout.splitlines()
    set_state(box, manager, other, tabs=leftover)
    ended, begun = lines(), box.route({"hook_event_name": "SessionStart", "source": "resume"})
    with running_as(box, "a-worker"):
        set_state(box, manager, other, {**agent("a-worker", 2, agent_session={"value": ID["a-worker"]}), "name": None})
        nameless = lines()
    about = lambda found: [line for line in found if line.startswith(("route ", "missing ", "error "))]
    return len(about(ended)) == 1 and ended[0].startswith("missing a-worker: its session ended ") and f"holds #{task}; run `use-session.py restore a-worker`" in ended[0] and "missing a-worker: its session ended" in json.dumps(begun) \
        and not about(nameless) and len(nameless) == 1 and "herdr lost its name" in nameless[0], (ended, begun, nameless)


def unanswered(box):
    team(box)
    set_state(box, down=99)
    done, seen = restore(box)
    (box.repository / ".git" / "config").write_text("[core\n")
    unread, seen_unread = restore(box)
    return done.returncode == 1 and "herdr gives no list" in done.stderr and unread.returncode == 1 and "git cannot read this repository" in unread.stderr and "bad config" in unread.stderr, \
        (seen, seen_unread)


CASES = {"close-own": both(close_own, both(close_moved, close_leaving)), "close-relabelled": close_relabelled, "close-down": both(close_down, close_no_panes),
         "close-unanswered": both(close_unanswered, close_missed_list),
         "reboot": reboot, "state-lost": state_lost, "resuming": resuming, "idle-manager": idle_manager, "unnamed": unnamed, "unheld": unheld, "missing": cleared,
         "live": both(live, both(starting, renamed)), "bare": both(bare, other_pane), "start": both(start, start_elsewhere), "return-row": return_row, "return-word": return_word, "return-words-alone": return_words_alone, "return-told": return_told,
         "close-unsure": close_unsure, "elsewhere": elsewhere, "two-managers": two_managers, "gone-folder": gone_folder,
         "heartbeat": both(heartbeat, both(heartbeat_alone, heartbeat_wakes)), "unanswered": unanswered}


def main(args):
    parser = shell.parser(__doc__)
    parser.add_argument("--only", default="")
    options = parser.parse_args(args)
    if not options.only:
        return replay_probe.run_every(__file__, "--only", list(CASES))
    cases = replay_probe.Cases("team restart", only=[name for name in options.only.split(",") if name])
    with replay_probe.scratch("team-restart-") as work:
        for name, case in CASES.items():
            if cases.wanted(name):
                cases.step(name, *case(replay_probe.Sandbox(work / name)))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
