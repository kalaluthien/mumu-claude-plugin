#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Park a task by the owner's word beside a held, an asking and a waiting one, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-parked-task.py [owner | orange]

- owner: a task the owner parked waits on their word alone, and only that word unparks it
- orange: the pane draws that row's mark, number and count in orange, and no other text"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
USE = HERE.parent / "scripts" / "use-board.py"
LIST = HERE.parents[2] / "hooks" / "route-event.py"
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402

names = {}


def use(*argv, **options):
    done = box.python(USE, *map(str, argv), **options)
    if done.returncode:
        sys.exit(f"replay-parked-task: use-board.py {' '.join(map(str, argv))}: {done.stderr.strip()}")
    return done.stdout.strip()


def text(name, body):
    return replay_probe.write_text(box.work, name, body)


def filed(name, title, body):
    names[int(use("file", "--title", title, "--body", text(name, body)).rsplit("/", 1)[1])] = name


def number(name):
    return next(task_number for task_number, known in names.items() if known == name)


PANE = HERE.parents[2] / "hooks" / "fixtures" / "replay-task-pane.ts"
CASES = ("owner", "orange")
ORANGE = "color:#ff8700 "


def board_rows(*options):
    done = box.python(LIST, "rows", "probe", "--json", *options)
    if done.returncode:
        sys.exit(f"replay-parked-task: route-event.py rows: {done.stderr.strip()}")
    return json.loads(done.stdout)


def parked_cases(cases):
    global box
    with replay_probe.scratch("parked-task-") as work:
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
            said = lambda lines: " ".join(text.strip() for line in lines for text, kind in line if kind not in ("guide", "gap", "title") and "#" not in text.split("←")[0])
            seen.update({name: (task["state"], said(task["lines"])) for name, task in others.items()})
            return {"state": found["state"], "said": said(found["lines"])}, said(listed["counts"]), use("read", number("parked"))

        decide("owner", "hold this, do not start")
        if cases.wanted("owner"):
            parked, summary, read = row()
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
            ok = (parked["state"] == "parked" and parked["said"] == "owner"
                  and "state: open, held by the owner, waits on their word\nholders: owner\n" in read
                  and "start #" not in unlisted and summary == "! 1 asks you ● 1 held ⊘ 1 waits ‖ 1 parked"
                  and all(done.returncode for done in refused) and answered == [("owner", False, "parked"), ("owner", True, "ready"), ("owner", False, "ready")]
                  and started == {"state": "ready", "said": "unassigned"} and "parked" not in unparked
                  and seen == {"held": ("held", " ".join([*(f"{name} idle" for name in team), "gone-worker gone"])), "asked": ("owner", "unassigned"), "waits": ("blocked", f"unassigned ← #{number('held')}")})
            cases.step("owner", ok, f"{parked} {summary} {read[:200]!r} started {started} {unparked} {seen} {[done.returncode for done in refused]} {answered}")
        if cases.wanted("orange"):
            nodes = box.run([sys.executable, "-c", f"import json, sys; sys.path.insert(0, {str(HERE.parents[2] / 'lib')!r}); import board; print(json.dumps(board.tree(None)))"])
            if nodes.returncode:
                sys.exit(f"replay-parked-task: the board read: {nodes.stderr.strip()}")
            file = replay_probe.write_text(work, "nodes.json", nodes.stdout)
            drawn = box.run(["bun", str(PANE), str(file), "--styled"])
            orange = [line.removeprefix(ORANGE) for line in drawn.stdout.splitlines() if line.startswith(ORANGE)]
            own = f"#{number('parked')}"
            ok = (not drawn.returncode and orange == ["‖ 1 parked", f"‖ {own}"])
            cases.step("orange", ok, f"orange {orange} exit {drawn.returncode} {drawn.stderr[-200:]}")


def main(args):
    global box
    if len(args) > 1 or args and args[0] not in CASES:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    cases = replay_probe.Cases(only=tuple(args))
    parked_cases(cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
