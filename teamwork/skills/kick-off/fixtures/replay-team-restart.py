#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a team whose herdr stops, restarts or loses its state, on a scratch repository with a git board and the fake herdr, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS team restart` or `FAIL team restart`; exit 1 on any failure:
- `close-own`: a closed worker's own tab shuts, moved at any moment of its close or not, or left by the session itself meanwhile, and its neighbours' stay;
- `close-relabelled`: a worker whose herdr restarted while it exits has another session in a pane of its old id and label, which stays;
- `close-down`: a herdr that stops while a worker exits, and is back with another session in the old pane id, loses no pane; one that lists no panes, or none with a terminal id, has
  none closed, and the close says that the worker's stays open;
- `close-unanswered`: a close while herdr gives no list closes nothing, says so, and the worker's task keeps its holder; one list or prompt herdr does not take, whichever it is, never
  gets a session at work or at a dialog typed into or closed, and the close of an idle one shuts its own pane, or none and names herdr's silence;
- `reboot`: sessions that ended come back with their roles' options, the manager first, in the panes herdr kept, and a second call starts nothing;
- `state-lost`: a herdr that kept nothing gets the manager in a workspace of its own and the worker in a tab of it, and a worker alone waits for its manager;
- `resuming`: a session herdr resumes meanwhile is started by no one else;
- `idle-manager`: a manager no task expects stays ended;
- `missing`: a worker that was cleared keeps the manager, model and effort of its session before, and one whose transcript names none is called one that cannot be resumed;
- `live`: a session herdr resumed without its options is named with its lost limits first, and one with no name, another name or no pane in herdr, or that starts just now, is not called ended,
  its signs told where they disagree; a renamed manager keeps its new name over a `/clear`;
- `bare`: a session herdr resumed without its options is left alone by `--all` and restarted by its name once idle and with no background command, never ended when it could not come back; a labelled shell in
  another folder or workspace is not taken for the worker's pane;
- `unnamed`: a live session herdr lists with no name gets it back, with nothing started;
- `start`: a start of a name that runs, or that ended holding its task, or of a manager that can come back, is refused naming `restore`, and `--fresh` passes all but the first;
- `close-unsure`: a close of a worker that runs without its name in herdr closes nothing and keeps its task;
- `elsewhere`: a session of the same name in another repository, one nested in this checkout too, is not taken for the team's;
- `two-managers`: of a manager and its successor the live one, else the one that wrote last, is right;
- `gone-folder`: a holder whose folder is gone, that kept no session, or whose last session ended before the hold, is named as such;
- `heartbeat`: the manager's heartbeat, and its session start, names a holder whose session ended though its tab's label stays, and prints no `route` line for it or for a live nameless one;
  a manager with no other worker is told too, also of one that cannot be resumed;
- `unanswered`: a `restore` while herdr gives no list, or git cannot read the repository, says so.

usage: replay-team-restart.py [--only <case>,...]"""
import concurrent.futures
import json
import os
import pathlib
import shlex
import subprocess
import sys
import threading
import time
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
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
    """A herdr's whole state with AGENTS live."""
    return {"n": 20, "agents": list(agents), "tabs": [], **more}


def close(box, *agents, limit="60", **more):
    """Closes a-worker beside AGENTS. What ends the close is a call herdr answers, never a clock a loaded machine outruns, so LIMIT is short only where the wait itself must run out."""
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
    """A session that leaves by itself while the close waits for its prompt box, at the second look, so that a close which looks once is caught."""
    done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2, screen="starting up", leave_after=2))
    return done.returncode == 0 and left == ["b-manager"], (left, seen)


def close_no_panes(box):
    done, left, seen = close(box, agent("b-manager", 1), agent("a-worker", 2), silent=["pane", "list", 1])
    unknown = {**agent("a-worker", 2), "terminal_id": None}  # herdr gives neither pane a terminal id
    bare, all_left, seen_bare = close(box, unknown, shells=[{**agent("c-worker", 3), "label": "c-worker", "name": None, "terminal_id": None}])
    return done.returncode == bare.returncode == 0 and left == ["a-worker", "b-manager"] and "its own stays open" in done.stdout and all_left == ["a-worker", "c-worker"], (left, seen, all_left, seen_bare)


def close_unanswered(box):
    body = replay_probe.write_text(box.work, "task.md", replay_probe.BODY)
    task = box.python(SCRIPTS / "use-board.py", "file", "--title", "Probe a held task", "--body", body).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
    box.python(SCRIPTS / "use-board.py", "hold", task, "--holders", "a-worker")
    box.herdr([agent("a-worker", 2)])
    box.state.write_text(json.dumps(state(agent("a-worker", 2), down=99)))
    done = box.run([SCRIPTS / "use-session.py", "close", "a-worker"], TEAMWORK_CLOSE_SESSION_TIMEOUT="2")
    held = "\nholders: a-worker\n" in box.python(SCRIPTS / "use-board.py", "read", task).stdout
    return done.returncode == 1 and "herdr gives no list" in done.stderr and held, (held, done.returncode, done.stdout, done.stderr)


def both(first, second):
    """A case that holds when FIRST and SECOND do."""
    def case(box):
        seen = first(replay_probe.Sandbox(box.work / "one")), second(replay_probe.Sandbox(box.work / "two"))
        return all(ok for ok, _ in seen), [detail for ok, detail in seen if not ok]
    return case


ID = {name: str(uuid.uuid4()) for name in ("a-worker", "b-manager", "b-manager-next", "c-worker", "d-worker", "e-worker")}
OTHER = str(uuid.uuid4())  # new ids each run, since a process list shows the stand-ins of a run beside this one too


def kept(box, name, folder=None, ago=0, own_id=None, kickoff=True):
    """The session NAME as Claude Code and teamwork leave it on disk, its last line written AGO seconds before now, under OWN_ID in place of its usual id; without
    KICKOFF its transcript is one a `/clear` opened, which holds neither a kick-off nor a reply."""
    folder, own_id = folder or (box.worktree(name) if name.endswith("-worker") else box.repository), own_id or ID[name]
    first = f"Run the teamwork:kick-off skill with these arguments: worker {name} manager b-manager git+file:///x/1" if name.endswith("-worker") and kickoff else "route the work"
    replies = [{"type": "assistant", "effort": "medium", "message": {"model": "claude-sonnet-5-6", "content": []}}, {"type": "assistant", "effort": "low", "message": {"model": "<synthetic>", "content": []}}]
    rows = [{"type": "user", "cwd": str(folder), "message": {"role": "user", "content": first}}, *(replies if kickoff else [])]
    transcript = write(box.config / "projects" / name, f"{own_id}.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    os.utime(transcript, (time.time() + 1 - ago,) * 2)
    write(box.config / "teamwork" / "session-names", f"{own_id}.json", json.dumps({"name": name}))
    return transcript


def running_as(box, name, *words, own_id=None, resumed=True):
    """The process of the session NAME, or of OWN_ID, resumed by its id unless RESUMED is false."""
    own_id = own_id or ID[name]
    return replay_probe.ClaudeProcess(box, own_id, *(["--resume", own_id] if resumed else []), *words)


def row(box, name, number, status="idle", own_id=None, **more):
    """herdr's row of the live session NAME, with its session id."""
    return agent(name, number, status, **{"agent_session": {"value": own_id or ID[name]}, "cwd": str(box.worktree(name) if name.endswith("-worker") else box.repository), **more})


def held_task(box, *names):
    body = replay_probe.write_text(box.work, "task.md", replay_probe.BODY)
    task = box.python(SCRIPTS / "use-board.py", "file", "--title", "Probe a held task", "--body", body).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")
    box.python(SCRIPTS / "use-board.py", "hold", task, "--holders", " ".join(names))
    return task


def restore(box, *argv):
    """(the finished `restore`, its `starts` the words of each `claude` it had herdr start by name and pane; what a failure shows); one that only lists never acts."""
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
    """Whether WORDS resume NAME with the options of its role."""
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
    """A manager and a worker that holds a task, both ended."""
    task = held_task(box, "a-worker")
    kept(box, "a-worker")
    kept(box, "b-manager")
    return task


def reboot(box):
    """Sessions whose labelled panes herdr left as shells come back in them, the manager first, once."""
    task = team(box)
    set_state(box, shells=[shell_pane(box, "a-worker", 2), shell_pane(box, "b-manager", 1)])
    (listed, seen), (first, seen_first), (second, seen_second) = restore(box), restore(box, "--all"), restore(box, "--all")
    heads = lambda done: [line.split(":")[0] for line in done.stdout.splitlines()]
    return listed.returncode == first.returncode == second.returncode == 0 and f"holds #{task}" in listed.stdout and heads(listed) == ["missing b-manager", "missing a-worker"] \
        and [start[:2] for start in first.starts] == [("b-manager", "w1:p1"), ("a-worker", "w1:p2")] and whole(first.starts[0][2], "b-manager", *MANAGER) \
        and whole(first.starts[1][2], "a-worker", *WORKER) and not second.starts and heads(second) == ["back b-manager", "back a-worker"], (seen, seen_first, seen_second)


def state_lost(box):
    """A herdr that kept nothing gets the manager in a workspace of its own and the worker in a tab of it, and a worker alone waits for its manager."""
    team(box)
    set_state(box)
    (alone, seen_alone), (lost, seen) = restore(box, "a-worker"), restore(box, "--all")
    places = {each["name"]: each["workspace_id"] for each in box.herdr_state()["agents"]}
    return alone.returncode == 1 and not alone.starts and "restore that one first" in alone.stdout and [start[0] for start in lost.starts] == ["b-manager", "a-worker"] \
        and places["b-manager"] == places["a-worker"], (seen_alone, seen, places)


def resuming(box):
    """A session herdr resumes after the first look, or after the second, is started by no one else, nor one that comes back in doubt."""
    team(box)
    manager, worker, results = row(box, "b-manager", 1), row(box, "a-worker", 2), []
    for lists, back, says in ((1, worker, "back a-worker: "), (2, worker, "a-worker: it is live by now"), (2, {**worker, "name": "scratch"}, "not brought back: herdr lists it in pane w1:p2 as scratch")):
        set_state(box, manager, then=[lists, state(manager, back)])
        done, seen = restore(box, "--all")
        results.append((not done.starts and says in done.stdout and done.returncode == ("not brought back" in says), seen))
    return all(ok for ok, _ in results), results


def cleared(box):
    """A worker that was cleared keeps its manager, model and effort from the session before; one whose sessions name none is not called resumable."""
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
    """A live session is `back`, or `bare` with its lost limits first, and `unsure` when herdr lists it under another name or in no pane, or another `claude` runs as it, never ended, also
    with no task and beside an ended one of its name that wrote later; one a person started is not bare."""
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
    """A `claude` started by the name, or to resume its session, that has said nothing yet is told of, and no call that would start a second one is printed."""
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
    """Another repository's session of a name is not this one's, live or ended, whatever stands beside it here; one in a worktree of this repository outside its checkout is."""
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
    """Of a manager and its successor, both ended, the one that wrote last is missing and the other `unsure`, unless that last one cannot be resumed; a live one stays though the
    other wrote later, and a third name's worker brings in a manager that was never kept."""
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
    """A bare session is left alone by `--all`, and restarted by its name once idle, in its own tab, also when herdr lost its name or its successor runs beside it; with its manager
    not live it is not ended."""
    kept(box, "a-worker")
    kept(box, "b-manager")
    manager, worker, results = row(box, "b-manager", 1), row(box, "a-worker", 2), []
    with running_as(box, "a-worker"):
        for argv, agents, words in ((["--all"], [manager, worker], "to restart it with them once it is idle"), (["--all"], [manager, {**worker, "name": None}], "named again in pane w1:p2; it runs without"),
                                    (["a-worker"], [worker], "its manager b-manager is not live")):
            set_state(box, *agents)
            done, seen = restore(box, *argv)
            results.append((not done.starts and not typed(box) and "bare a-worker: " in done.stdout and words in done.stdout, seen))
    with running_as(box, "a-worker"), subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], env={**os.environ, "CLAUDE_CODE_SESSION_ID": ID["a-worker"]}) as work:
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
    """A manager no task expects stays ended under `--all`."""
    kept(box, "b-manager", ago=40 * 24 * 3600)
    set_state(box)
    done, seen = restore(box, "--all")
    return done.returncode == 0 and not done.starts and "no task or live session expects it" in done.stdout, seen


def unnamed(box):
    """A live session with only a lost name is named again; a manager of another repository stands for no worker's, whether the worker lives or ended."""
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


def other_pane(box):
    kept(box, "a-worker")
    kept(box, "b-manager")
    results = []
    for pane in ({**shell_pane(box, "a-worker", 2), "cwd": str(box.work)}, shell_pane(box, "a-worker", 2, "w5")):
        set_state(box, agent("b-manager", 1), shells=[pane])
        done, seen = restore(box, "a-worker")
        results.append((done.returncode == 0 and len(done.starts) == 1 and done.starts[0][1] != pane["pane_id"] and done.starts[0][1].startswith("w1:"), seen))
    return all(ok for ok, _ in results), results


def begin(box, name, *flags, words=None):
    """(the finished `start` of NAME, how many sessions it had herdr start, what a failure shows)"""
    worker = name.endswith("-worker")
    box.calls.unlink(missing_ok=True)
    done = box.run([SCRIPTS / "use-session.py", "start", name, box.worktree(name) if worker else box.repository,
                    words or (f"worker {name} manager b-manager git+file:///r/.git/refs/teamwork-blackboard/1" if worker else "route the work"), "--model", "opus", "--effort", "low", *flags],
                   TEAMWORK_START_SESSION_TIMEOUT="60")
    starts = sum(call[:2] == ["agent", "start"] for call in box.herdr_calls())
    return done, starts, (done.returncode, done.stdout, done.stderr, starts)


def start(box):
    """Each start says why it is refused, or starts one session."""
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
    expect(["restore b-manager`, or pass --fresh"], "b-manager")
    kept(box, "b-manager", ago=60)
    kept(box, "b-manager-next")
    expect(["restore b-manager-next`, or pass --fresh"], "b-manager")
    expect(["b-manager-next runs in the place of b-manager"], "b-manager", "--fresh", rows=[row(box, "b-manager-next", 1)])
    expect(None, "b-manager", "--fresh")
    succeed = {"words": "succeed b-manager"}
    with running_as(box, "b-manager-next"):
        for name in (None, "scratch"):
            expect(["b-manager-next: "], "b-manager-next", rows=[manager, {**row(box, "b-manager-next", 2), "name": name}], **succeed)
    expect(None, "b-manager-next", rows=[manager], **succeed)
    return all(ok for ok, _ in results), results


def start_elsewhere(box):
    """A session of another repository is no manager to start a worker beside, bars its name here, and is shut by no close, with this repository's own of that name on disk or not."""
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
    """A worker that runs with no name in herdr, or with another, or that loses its name while the close waits for its turn to end, is not called gone and keeps its task; one in a
    worktree outside the checkout closes."""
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
    """A manager started as a successor and renamed keeps the new name over a `/clear`, each done in one process as Claude Code does."""
    names = lambda own_id: box.config / "teamwork" / "session-names" / f"{own_id}.json"
    begin = lambda own_id, source: shlex.join([sys.executable, str(replay_probe.ROUTER)]) + " <<'EOF'\n" + json.dumps({"hook_event_name": "SessionStart", "source": source, "session_id": own_id}) + "\nEOF"
    rename = f"PYTHONPATH={shlex.quote(str(ROOT / 'lib'))} " + shlex.join([sys.executable, "-c", "import agent; agent.record_name('b-manager')"])
    done = box.run(["/bin/sh", "-c", "\n".join([begin(ID["b-manager-next"], "startup"), rename, begin(OTHER, "clear"), "true"])], claude=["--name", "b-manager-next"],
                   CLAUDE_CODE_SESSION_ID=ID["b-manager-next"])
    found = {own_id: json.loads(names(own_id).read_text())["name"] for own_id in (ID["b-manager-next"], OTHER) if names(own_id).exists()}
    return found == {ID["b-manager-next"]: "b-manager", OTHER: "b-manager"}, (found, done.stdout, done.stderr)


def heartbeat_alone(box):
    """A manager left alone is told of a worker that is gone, also one that cannot be resumed, or whose last session ended before the hold, though its tab's label stays;
    one whose `claude` starts now wakes no one, and neither does a team with no holder."""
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
    """A manager alone from its start is told of a worker once a task names it, without a new start of the monitor."""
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
         "reboot": reboot, "state-lost": state_lost, "resuming": resuming, "idle-manager": idle_manager, "unnamed": unnamed, "missing": cleared,
         "live": both(live, both(starting, renamed)), "bare": both(bare, other_pane), "start": both(start, start_elsewhere),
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
