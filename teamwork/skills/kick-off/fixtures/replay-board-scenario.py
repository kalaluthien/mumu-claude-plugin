#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""File a root and a task, make the task the root's part by a body edit and the root wait on it by `depend`, set holders, ask by BLOCKED, answer by DECIDED, edit the
body and resolve the task, which closes the root and then refuses a `hold` naming a holder, then retitle and reopen the root, add a follow-up part to it and resolve that, which closes the root again, file one more task and stop it,
writing only through use-board.py, and print after each step a `step <name>` line, the head of `use-board.py read` for each task it filed and the board `route-event.py rows` draws, numbers and urls replaced
by names, then each task's stored `state`, one of open, completed and stopped, so a change that moves the protocol shows in the text.
The board is a scratch repository whose holder is a live session of the fake herdr.
Then it runs the parked cases on a board of their own, printing `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS` or `FAIL`; exit 1 on any fail.
- parked-task-owner: a task the owner parked, by `decide --by owner --holders owner`, reads as held by the owner and waiting on their word, in `use-board.py read`
  and the pane's rows, with no summary line naming `owner` as a worker; the owner's word to start leaves it with no holder. `hold` and a `decide` by another
  refuse to unpark it or to name `owner` beside a worker. While a question to the owner is open it reads as that question; the answer that keeps it parked
  prints no `start` line for its closed asker, one that frees it does, a live asker gets none
- parked-task-orange: the pane draws that row's `parked` label in orange, which it draws on no other task's text

usage: replay-board-scenario.py [parked-task-owner | parked-task-orange]
With a case name, only that case runs."""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
USE = HERE.parent / "scripts" / "use-board.py"
LIST = HERE.parents[2] / "hooks" / "route-event.py"
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402

names = {}  # the number each task got, by the name the output uses


def use(*argv, **options):
    done = box.python(USE, *map(str, argv), **options)
    if done.returncode:
        sys.exit(f"replay-board-scenario: use-board.py {' '.join(map(str, argv))}: {done.stderr.strip()}")
    return done.stdout.strip()


def wrote(verb, name, *argv):
    """Runs a write verb on task NAME and exits when it does not print that task's url, as every write does."""
    out = use(verb, number(name), *argv)
    if not out.endswith(f"/{number(name)}"):
        sys.exit(f"replay-board-scenario: use-board.py {verb} printed {out!r}, not the url of #{number(name)}")


def text(name, body):
    return replay_probe.write_text(box.work, name, body)


def filed(name, title, body):
    names[int(use("file", "--title", title, "--body", text(name, body)).rsplit("/", 1)[1])] = name


def number(name):
    return next(task_number for task_number, known in names.items() if known == name)


def plain(out):
    """OUT with each url one word and each task number its name."""
    return re.sub(r"(#|parent: )(\d+)", lambda match: match.group(1) + names.get(int(match.group(2)), match.group(2)), re.sub(r"(?:https|(?:git\+)?file)://\S+", "<url>", out))


def show(step):
    print(f"step {step}")
    for task_number, name in sorted(names.items(), key=lambda item: item[1]):
        print(plain(use("read", task_number).split("\n\n", 1)[0]))
    print(plain(box.python(LIST, "rows", "").stdout.rstrip()))


def sha_of(name):
    return re.search(r"body sha: (\w+)", use("read", number(name))).group(1)


def body_of(name):
    return use("read", number(name), "--body") + "\n"


def link(name, added, why):
    """Appends ADDED to NAME's body through `use-board.py edit`, the one way a part is linked."""
    use("edit", number(name), "--body", text(f"{name}-link.md", body_of(name).rstrip("\n") + "\n" + added), "--reason", why, "--base", sha_of(name))


PANE = HERE.parents[2] / "hooks" / "fixtures" / "replay-task-pane.ts"
PARKED_CASES = ("parked-task-owner", "parked-task-orange")
ORANGE = "color:#ff8700 "


def board_rows(*options):
    done = box.python(LIST, "rows", "probe", "--json", *options)
    if done.returncode:
        sys.exit(f"replay-board-scenario: route-event.py rows: {done.stderr.strip()}")
    return json.loads(done.stdout)


def parked_cases(cases):
    global box
    with replay_probe.scratch("board-parked-") as work:
        team = ("probe-worker", "d-worker", "b-worker", "c-worker", "a-worker")
        box = replay_probe.Sandbox(work, [replay_probe.agent(name, tab) for tab, name in enumerate(team, 4)])
        filed("parked", "Probe the parked task", replay_probe.BODY)
        filed("held", "Probe the held task", replay_probe.BODY)
        use("hold", number("held"), "--holders", " ".join((*team, "gone-worker")))
        filed("asked", "Probe the asking task", replay_probe.BODY)
        use("comment", number("asked"), "--blocked", "which sample proves the probe", "--asks", "owner", "--option", "ok: the first", "--option", "no: the second")
        filed("waits", "Probe the waiting task", replay_probe.BODY)
        use("depend", number("waits"), "--depends", number("held"))

        def decide(holders, said):
            owner, words = box.decider("owner", said)
            use("decide", number("parked"), "--decision", "set who holds this task", "--holders", holders, *words, **owner)

        seen = {}

        def row():
            listed = board_rows("--pane")
            found = next(task for task in listed["rows"] if task["number"] == number("parked"))
            others = {name: next(task for task in listed["rows"] if task["number"] == number(name)) for name in ("held", "asked", "waits")}
            seen.update({name: (task["state"], " ".join(task["lines"]["status"])) for name, task in others.items()})
            return found, [line["line"] for line in listed["summary"]], use("read", number("parked"))

        decide("owner", "hold this, do not start")
        if cases.wanted("parked-task-owner"):
            parked, summary, read = row()
            status = " ".join(parked["lines"]["status"])
            decide("", "start it now")
            started, unparked, _ = row()
            decide("owner", "hold it again")
            target = str(number("parked"))
            refused = [box.python(USE, "hold", target, "--holders", "probe-worker"), box.python(USE, "hold", target, "--holders", "owner probe-worker"), box.python(USE, "hold", str(number("held")), "--holders", "owner probe-worker"),
                       box.python(USE, "decide", target, "--decision", "start it", "--holders", "", claude=["--name", "probe-manager"])]
            answered = []
            for kept, asker in (("owner", "gone-worker"), ("", "gone-worker"), ("", "probe-worker")):
                asked = box.python(USE, "comment", target, "--blocked", "start now", "--asks", "owner", "--option", "ok: yes", "--option", "no: later",
                                   claude=["--name", asker]).stdout.strip()
                open_state = row()[0]["state"]
                owner, words = box.decider("owner", "my answer")
                printed = use("decide", target, "--decision", "set who holds this task", "--holders", kept, "--answers", asked, *words, **owner)
                answered.append((open_state, "start #" in printed, row()[0]["state"]))
            asked = box.python(USE, "comment", target, "--blocked", "start now", "--asks", "owner", "--option", "ok: yes", "--option", "no: later",
                               claude=["--name", "gone-worker"]).stdout.strip()
            herdr = replay_probe.write_text(box.bin, "herdr", "#!/bin/sh\nexit 1\n")
            herdr.chmod(0o755)  # a host that gives no session list
            owner, words = box.decider("owner", "my answer")
            unlisted = use("decide", target, "--decision", "set who holds this task", "--holders", "", "--answers", asked, *words, **owner)
            herdr.unlink()
            decide("owner", "hold it once more")
            kinds = [kind for spans in parked["lines"]["status_parts"] for _, _, kind in spans]
            ok = (parked["state"] == "parked" and parked["holder"] == "owner" and status == "parked held by the owner, waits on their word"
                  and "state: open, held by the owner, waits on their word\nholders: owner\n" in read
                  and not any(" owner " in line.replace("\xa0", " ") and f"#{number('parked')}" in line for line in summary if "parked" not in line)
                  and "start #" not in unlisted and kinds == ["parked", "word"] and summary[0] == "4 open · 1 wait on the owner · 1 blocked"
                  and all(done.returncode for done in refused) and answered == [("owner", False, "parked"), ("owner", True, "ready"), ("owner", False, "ready")] and any(line.endswith(f"parked: #{number('parked')}") for line in summary)
                  and started["state"] == "ready" and not started["holder"] and not started["wait"] and not any("parked:" in line for line in unparked)
                  and [line.split()[1].split("\xa0")[0] for line in summary if line.startswith("● ")] == sorted(team)
                  and seen == {"held": ("held", " ".join(team)), "asked": ("owner", "waits on the owner"), "waits": ("blocked", f"blocked by #{number('held')}")})
            cases.step("parked-task-owner", ok, f"{parked['state']} {parked['holder']!r} {status!r} {summary} {read[:200]!r} started {started['state']} {unparked} {seen} {[done.returncode for done in refused]} {answered} {kinds}")
        if cases.wanted("parked-task-orange"):
            nodes = box.run([sys.executable, "-c", f"import json, sys; sys.path.insert(0, {str(HERE.parents[2] / 'lib')!r}); import board; print(json.dumps(board.tree(None)))"])
            if nodes.returncode:
                sys.exit(f"replay-board-scenario: the board read: {nodes.stderr.strip()}")
            file = replay_probe.write_text(work, "nodes.json", nodes.stdout)
            drawn = box.run(["bun", str(PANE), str(file), "--styled"])
            orange = [line.removeprefix(ORANGE) for line in drawn.stdout.splitlines() if line.startswith(ORANGE)]
            own = f"#{number('parked')}"
            ok = (not drawn.returncode and "parked" in orange and own in orange
                  and not any(f"#{number(name)}" in " ".join(orange) for name in ("held", "asked", "waits")))
            cases.step("parked-task-orange", ok, f"orange {orange} exit {drawn.returncode} {drawn.stderr[-200:]}")


def main(args):
    global box
    if len(args) > 1 or args and args[0] not in PARKED_CASES:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    cases = replay_probe.Cases(only=tuple(args))
    if not args:
        scenario()
    parked_cases(cases)
    return cases.finish()


def scenario():
    global box
    with replay_probe.scratch("board-scenario-") as work:
        box = replay_probe.Sandbox(work, [replay_probe.agent("probe-worker", 4)])
        filed("root", "Probe the board root", "Probe the board by a root.\n")
        filed("task", "Probe the board task", replay_probe.BODY)
        show("file")
        link("root", f"\n## Definition of done\n\n1. [task] #{number('task')} Probe the board task\n", "the task is the root's part")
        show("part")
        use("depend", number("root"), "--depends", number("task"))
        show("order")
        use("hold", number("task"), "--holders", "probe-worker")
        show("hold")
        asked = use("comment", number("task"), "--blocked", "which sample proves the probe", "--asks", "owner", "--option", "ok: the first", "--option", "no: the second")
        show("ask")
        owner, said = box.decider("owner", "use the first")
        use("decide", number("task"), "--decision", "use the first sample", *said, "--answers", asked, **owner)
        show("answer")
        use("edit", number("task"), "--body", text("edit.md", body_of("task").replace("Do it.", "Do it twice.")), "--reason", "probe the body edit", "--base", sha_of("task"))
        show("edit")
        lock = box.repository / ".git" / "teamwork" / "store.git" / "refs" / "teamwork-blackboard.lock"
        lock.write_text("")
        locked = box.python(USE, "resolve", str(number("task")), "--summary", "probe landed")
        lock.unlink()
        if not locked.returncode or locked.stdout.strip():
            sys.exit(f"replay-board-scenario: a refused resolve exited {locked.returncode} and printed {locked.stdout.strip()!r}")
        wrote("resolve", "task", "--summary", "probe landed")
        show("resolve-task")
        late = box.python(USE, "hold", str(number("task")), "--holders", "late-worker")
        if late.returncode != 2 or "is closed, so no one holds it" not in late.stderr:
            sys.exit(f"replay-board-scenario: a hold on a closed task exited {late.returncode}: {late.stderr.strip()!r}")
        wrote("title", "root", "--title", "Probe the board again")
        show("retitle")
        wrote("reopen", "root")
        show("reopen")
        filed("follow-up", "Probe the board follow-up", replay_probe.BODY)
        link("root", f"2. [task] #{number('follow-up')} Probe the board follow-up\n", "a follow-up part")
        show("part-again")
        use("resolve", number("follow-up"), "--summary", "follow-up landed")
        show("resolve-again")
        filed("stopped", "Probe the board stop", replay_probe.BODY)
        use("resolve", number("stopped"), "--summary", "not needed", "--not-planned")
        show("stop")
        stored = {name: json.loads(box.store("show", f"refs/teamwork-blackboard:{task_number}/task.json"))["state"] for task_number, name in names.items()}
        print("stored states: " + ", ".join(f"{name} {state}" for name, state in sorted(stored.items())))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
