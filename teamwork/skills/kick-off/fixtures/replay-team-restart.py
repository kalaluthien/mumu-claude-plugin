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
  gets a session at work or at a dialog typed into or closed, and the close of an idle one shuts its own pane, or none and names herdr's silence.

usage: replay-team-restart.py [--only <case>,...]"""
import concurrent.futures
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
agent = replay_probe.agent


def state(*agents, **more):
    """A herdr's whole state with AGENTS live."""
    return {"n": 20, "agents": list(agents), "tabs": [], **more}


def close(box, *agents, limit="60", **more):
    """Closes a-worker beside AGENTS. What ends the close is a call herdr answers, never a clock a loaded machine outruns, so LIMIT is short only where the wait itself must run out."""
    box.state.write_text(json.dumps(state(*agents, **more)))
    done = box.run([SCRIPTS / "use-session.py", "close", "a-worker"], TEAMWORK_CLOSE_SESSION_TIMEOUT=limit, TEAMWORK_RENAME_SESSION_DRAFT_WAIT="60")
    left = box.herdr_state()
    return done, sorted(each.get("name") or each.get("label") for each in [*left["agents"], *left.get("shells", [])]), (done.returncode, done.stdout, done.stderr)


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
        seen = first(box), second(box)
        return all(ok for ok, _ in seen), [detail for ok, detail in seen if not ok]
    return case


CASES = {"close-own": both(close_own, both(close_moved, close_leaving)), "close-relabelled": close_relabelled, "close-down": both(close_down, close_no_panes),
         "close-unanswered": both(close_unanswered, close_missed_list)}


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
