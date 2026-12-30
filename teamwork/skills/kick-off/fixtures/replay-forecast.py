#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check what a goal still takes, on scratch boards whose past tasks have known hours and dollars, with transcripts of known price.

usage: replay-forecast.py [--case <name>]

- `stage`: with too little past a goal's line tells its stage and no time (`stage-few`); the time follows the stage its task reached: held, filed, approved, and nothing else is told but the week's line with the share of all open goals (`stage-each`);
  of several open parts the one that usually still takes the longest is named, and one that waits only for another part is passed over (`stage-parts`); a goal behind another says only what it waits for, one whose parent waits too, never a completed task nor a part of its own, and a wait spends no time (`stage-waits`);
  the owner's word, their hold or a stopped task parks it, but not a goal with a part that goes on (`stage-parked`); a task just reopened, or let go before its change, has spent no time, and one let go in review has (`stage-let-go`); the pane's rows say the same,
  for a held goal that waits too (`stage-rows`); an unread week leaves the times (`stage-unread`), and a forecast that fails says so and leaves the board drawn (`stage-rows-failed`).
  Then, on made past tasks: the median of those of the last 7 days, less the time the task has spent, and `longer than usual` past it (`draw-usual`), how a time is rounded (`draw-round`), which of several parts is told (`draw-part`), 8 with dollars before a share is told, from
  those that took longer than the task has (`draw-dollars`), the newest rate (`draw-rate`), and the words of a full week and of one past its reset (`draw-words`).
- `kept`: a close keeps the hours and the dollars from each stage on, a reply repeated in a second transcript once, one before the hold and one after the close never (`kept-close`); the forecast reads
  the same once the transcripts are gone (`kept-gone`); a close also keeps what an earlier one of the last 7 days left out, with its `updatedAt` as it was (`kept-older`); a stopped task keeps nothing (`kept-stopped`); a
  transcript that cannot be read costs no close (`kept-broken`); a goal with parts keeps nothing (`kept-parts`), and a task closed again keeps what its first close kept, which the forecast leaves out while it is open (`kept-again`); one that kept nothing before keeps its hours from the reopen
  (`kept-late`). A stage is the newest change's, filed
  before the close, from the first worker's hold (`kept-stages`); an abandoned one tells nothing, nor does a landed one while its task is open (`kept-going-on`), nor what came before a reopen (`kept-reopened`), and a week hardly begun gives no rate (`kept-rate`).

Each case prints `ok` or `fail`, then `PASS forecast` or `FAIL forecast`."""
import dataclasses
import datetime
import json
import pathlib
import re
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import forecast  # noqa: E402
import model  # noqa: E402
import replay_probe  # noqa: E402

MANAGER = {"claude": ["--name", "w-manager"]}
PAST = 10
# writes PAST completed tasks, the k-th closed 12 hours after the one before it, the last now, having taken 9.7 + k hours when held, 4 + k / 10 filed and 1 approved, and 20, 8 and 2 dollars
WRITE_PAST = f"""
import json, time, board, model
def change():
    for k in range({PAST}):
        number = board.next_number()
        closed = model.stamp(time.time() - 60 - ({PAST} - 1 - k) * 43200)
        board.STORE.stage(f"w/{{number}}/body.md", "Past.")
        board.save(number, title="Past", labels=[], state="completed", createdAt=closed, closedAt=closed, depends=[])
        took = {{"hours": {{"held": 9.7 + k, "filed": 4 + k / 10, "approved": 1.0}}, "dollars": {{"held": 20, "filed": 8, "approved": 2}}, "percentDollars": 10}}
        board.STORE.stage(f"w/{{number}}/task.json", json.dumps({{**board.meta(number), "took": took}}))
board.STORE.write(change)
print("null")
"""


def week(box, percent=2.0, name="seven_day"):
    """Claude Code's state file with the week at PERCENT, read now, under the key NAME."""
    resets = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=3)).isoformat()
    replay_probe.write_text(box.config, ".claude.json", json.dumps({"cachedUsageUtilization": {"fetchedAtMs": round(time.time() * 1000), "utilization": {
        name: {"utilization": round(percent), "utilization_precise": percent, "resets_at": resets}}}}))


def project(work):
    box = replay_probe.Sandbox(work, [replay_probe.agent("w-manager", 1, "working")])
    (box.repository / "w").mkdir()
    week(box)
    return box


def file(box, title, *options, **more):
    return box.task(title, "--scope", "w", *options, **more, **MANAGER)


def put_change(box, number, task, *verdicts):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    box.put_change(number, {"number": number, "title": f"Change it (task {task})", "body": "x", "state": "OPEN", "createdAt": now, "updatedAt": now, "base": "main", "headRefName": f"probe-{number}", "filedOid": "0" * 40, "verdicts": [{"verdict": verdict, "at": now, "sha": "0" * 40} for verdict in verdicts]})


def estimate(box, *tasks):
    return box.board("estimate", *tasks, **MANAGER)


def goal(said, number):
    return next((line for line in said.splitlines() if line.startswith(f"#{number} ")), "")


def draws(cases):
    """The steps on past tasks made here, each with one stage."""
    now, day = time.time(), 86400
    past = lambda count, hours, ago=1, dollars=5, percent=None: [forecast.Past(now - ago * day - k, {"held": hours}, {"held": dollars} if dollars else {}, percent) for k in range(count)]
    task = lambda number, gone=0.0, stage="held": forecast.Task(number, ("a-worker",), stage, now - gone * 3600, (), False)
    recent = [*past(5, 2), *past(4, 6), *past(3, 40), *past(20, 50, ago=8)]
    found = {gone: forecast.goal_words([task(1, gone)], recent, now) for gone in (0, 2, 5.5, 6, 9)}
    cases.step("draw-usual", found == {0: "being built · usually 6 h left", 2: "being built · usually 4 h left", 5.5: "being built · usually 30 min left",
                                       6: "being built · longer than usual", 9: "being built · longer than usual"} and forecast.goal_words([task(1)], past(7, 2), now) == "being built", found)
    rounded = {hours: forecast.time_words(hours).removeprefix(" · usually ") for hours in (0.01, 0.4, 0.95, 1.4, 1.6, 30)}
    cases.step("draw-round", list(rounded.values()) == ["10 min left", "20 min left", "1 h left", "1 h left", "2 h left", "30 h left"], rounded)
    both = [forecast.Past(now - 86400, {"held": 6, "filed": 2}, {}, None)] * 8
    parts = lambda *tasks, before=both: forecast.goal_words([*tasks], before, now)
    odd = forecast.Task(3, (), "held", now, (4,), False)  # waits for a part of its own goal
    parked = forecast.Task(5, (), "held", now, (8,), True, (8,))
    chosen = [parts(task(1, 5.5), task(2, stage="filed")), parts(task(1, 7), task(2, stage="filed")), parts(task(1, 3), task(2, 1)), parts(task(1, 1), task(2, 3)), parts(task(1, 9), task(2, 7)), parts(task(2), task(1)),
              parts(task(1, stage="filed"), task(2), before=[forecast.Past(now - 86400, {"filed": 2}, {}, None)] * 8), parts(odd, parked), parts(odd, dataclasses.replace(odd, number=6, outside=(9,)), parked)]
    cases.step("draw-part", chosen == ["#2 in review · usually 2 h left", "#2 in review · usually 2 h left", "#2 being built · usually 5 h left", "#1 being built · usually 5 h left", "#2 being built · longer than usual", "#1 being built · usually 6 h left",
                                       "#2 being built", "parked", "after #9"], chosen)
    unpriced = [forecast.Past(one.closed, {"filed": 1.0}, {}, None) for one in past(8, 1)]
    dear = [*past(8, 2), *past(8, 6, dollars=9)]
    told = [forecast.share(before, tasks, now) for before, tasks in (([*past(7, 2), *past(5, 2, dollars=None)], [task(1)]), ([*past(8, 2), *past(5, 2, dollars=None)], [task(1), task(2)]),
                                                                    ([*past(8, 2), *unpriced], [task(1), task(2, stage="filed")]), (dear, [task(1, 4)]), (dear, [task(1, 7)]), (dear, []))]
    cases.step("draw-dollars", told == [None, (10, 10), None, (9, 9), (5, 9), None], told)
    rates = forecast.rate([*past(1, 1, ago=3, percent=30), *past(1, 1, percent=10), *past(1, 1, ago=0)])
    cases.step("draw-rate", rates == 10, rates)
    words = {name: forecast.week_words(forecast.Week(percent, now + resets, now - 60), now, "3.0–4.0%") for name, percent, resets in (("open", 98.9, day), ("full", 99, day), ("past", 99, -30))}
    cases.step("draw-words", words["open"].endswith("take 3.0–4.0%") and words["full"].endswith("take 3.0–4.0% · nothing new starts") and words["full"].startswith("Week 99.0% used · resets ")
               and re.fullmatch(r"A new week began \w{3} \d\d:\d\d, its usage not read yet · open goals take 3\.0–4\.0%", words["past"]), words)


def stage_case(work, cases):
    draws(cases)
    box = project(work)
    held = file(box, "Build one", holders="a-worker")
    said = estimate(box)
    cases.step("stage-few", goal(said, held) == f"#{held} Build one: being built", said)
    box.evaluate(WRITE_PAST)
    filed, approved, free = file(box, "Judge one", holders="b-worker"), file(box, "Merge one", holders="c-worker"), file(box, "Start one")
    time.sleep(1.1)  # so each change is filed after its hold, in whole seconds
    put_change(box, 1, filed, "approve", "fix")
    put_change(box, 2, approved, "fix", "approve")
    said = estimate(box)
    cases.step("stage-each", re.fullmatch(r"Week 2\.0% used · resets \w{3} \d\d:\d\d · open goals take 5\.0–5\.0%", said.splitlines()[0]) and said.splitlines()[1:-1] == [
        f"#{held} Build one: being built · usually 14 h left", f"#{filed} Judge one: in review · usually 4 h left",
        f"#{approved} Merge one: being merged · usually 1 h left", f"#{free} Start one: not started · usually 14 h left"] and "never a promise" in said, said)

    def parted(title, *parts):
        """A goal and its parts, a (holder or "", options of its filing) each."""
        root, numbers = file(box, title), []
        for holder, *options in parts:
            numbers.append(box.board("file", "--title", f"{title} part", "--body", box.work / "task.md", "--parent", root, *(each if each != "FIRST" else numbers[0] for each in options), **MANAGER).splitlines()[0].rsplit("/", 1)[-1])
            if holder:
                box.board("hold", numbers[-1], "--holders", holder, **MANAGER)
        return root, numbers

    def ask(number):
        box.board("comment", number, "--blocked", "Which one do you want?", "--asks", "owner", "--option", "The first one", "--option", "The second one", **MANAGER)

    (both, two), (chain, (first, _)) = parted("Two parts", ("d-worker",), ("e-worker",)), parted("One by one", ("f-worker",), ("", "--depends", "FIRST"))
    time.sleep(1.1)
    put_change(box, 3, two[0], "approve")
    put_change(box, 4, two[1])
    put_change(box, 5, first)
    said = estimate(box, both, two[0], chain)
    cases.step("stage-parts", goal(said, both).endswith(f": #{two[1]} in review · usually 4 h left") and goal(said, chain).endswith(f": #{first} in review · usually 4 h left") and len(said.splitlines()) == 4, said)
    done, behind, (above, _) = file(box, "Done first"), file(box, "Behind", "--depends", f"{held} {filed}", holders="j-worker"), parted("Wait above", ("h-worker",))
    after = file(box, "After the done", "--depends", done)
    box.board("depend", above, "--depends", held, **MANAGER)
    box.board("resolve", done, "--summary", "It landed as asked.", **MANAGER)
    nested, (upper, _) = parted("Nested", ("",), ("", "--depends", "FIRST"))
    leaf = box.board("file", "--title", "Nested leaf", "--body", box.work / "task.md", "--parent", upper, **MANAGER).splitlines()[0].rsplit("/", 1)[-1]
    ask(leaf)
    said = estimate(box, behind, above, after, nested)
    cases.step("stage-waits", goal(said, behind) == f"#{behind} Behind: after #{held} #{filed}" and goal(said, above) == f"#{above} Wait above: after #{held}" and goal(said, after).endswith(": not started · usually 14 h left") and goal(said, nested) == f"#{nested} Nested: parked", said)
    asking, stopped, kept, (some, parts) = file(box, "Ask first", holders="g-worker"), file(box, "Stopped"), file(box, "Kept", holders="owner"), parted("Park below", ("k-worker",), ("",))
    ended = file(box, "Wait on the stopped", "--depends", stopped)
    ask(asking)
    ask(parts[1])
    box.board("resolve", stopped, "--summary", "It is not needed.", "--not-planned", **MANAGER)
    said = estimate(box, asking, kept, some, ended)
    cases.step("stage-parked", all(goal(said, number).endswith(": parked") for number in (asking, kept, ended)) and goal(said, some).endswith(f": #{parts[0]} being built · usually 14 h left"), said)
    let_go, unbuilt, again = file(box, "Let go", holders="p-worker"), file(box, "Let go unbuilt", holders="p-worker"), file(box, "Open again", holders="q-worker")
    time.sleep(1.1)
    put_change(box, 6, let_go)
    for number in (let_go, unbuilt):
        box.board("hold", number, "--holders", "", **MANAGER)
    later = box.evaluate(f"""import json, time, board, model
board.STORE.view(); board.STORE.write(lambda: board.save({again}, reopenedAt=model.stamp(time.time() + 18000)))
real = time.time; time.time = lambda: real() + 18000
import forecast
found = board.standing(board.tree(None))
print(json.dumps([forecast.goal_words(found[number], board.past(), time.time()) for number in ({held}, {let_go}, {unbuilt}, {again}, {filed})] + [time.time() - found[{behind}][0].since < 600]))""")
    cases.step("stage-let-go", later == ["being built · usually 9 h left", "in review · longer than usual", "not started · usually 14 h left", "being built · usually 14 h left", "in review · longer than usual", True], later)
    rows = lambda: json.loads(box.python(replay_probe.ROUTER, "rows", "w", "--json", **MANAGER).stdout)
    (box.repository / "v").mkdir()
    there = box.task("Build there", "--scope", "v", holders="o-worker", **MANAGER)
    (far, _), top = parted("Wait on there", ("",)), box.task("Goal there", "--scope", "v", **MANAGER)
    box.board("depend", far, "--depends", there, **MANAGER)
    shown = rows()
    drawn = shown["likely"]
    cases.step("stage-rows", shown["week"].startswith("Week 2.0% used · resets ") and drawn[approved] == "being merged · usually 1 h left" and drawn[both] == f"#{two[1]} in review · usually 4 h left" and drawn[above] == f"after #{held}"
               and drawn[far] == f"after #{there}" and drawn[behind] == f"after #{held} #{filed}" and drawn[asking] == "parked" and not {there, top, "None", "null"} & set(drawn), shown)
    week(box, name="other")
    said, shown = estimate(box, held), rows()
    cases.step("stage-unread", said.startswith("The week's usage cannot be read, so no share of it is shown.\n") and goal(said, held).endswith("being built · usually 14 h left") and shown["likely"] == drawn, (said, shown))
    box.evaluate("import json, board; board.STORE.view(); board.STORE.write(lambda: board.STORE.stage(f'{board.home(4)}/task.json', json.dumps({**board.meta(4), 'took': {'hours': 5}}))); print('null')")
    shown = rows()
    cases.step("stage-rows-failed", shown["week"].startswith("No forecast is shown: ") and shown["likely"] == {} and len(shown["tasks"]) > 5, shown)


def reply(key, at, fresh=0, model="claude-opus-5-6", **usage):
    """An assistant's record of the reply KEY at AT, in seconds, with FRESH million input tokens."""
    stamped = datetime.datetime.fromtimestamp(at, datetime.UTC).isoformat().replace("+00:00", "Z")
    return json.dumps({"type": "assistant", "timestamp": stamped, "message": {"id": key, "model": model, "usage": {"input_tokens": fresh * 10**6, "output_tokens": 0, **usage}}}, separators=(",", ":")) + "\n"


def stages(cases):
    """The steps on one made task and its changes."""
    now = time.time()
    at = lambda hour: model.stamp(now + hour * 3600)
    hold = lambda name, hour: {"created": at(hour), "fields": {"holders": [name]}}
    change = lambda number, hour, *verdicts, state="OPEN", **more: {"number": number, "state": state, **more, "createdAt": at(hour), "verdicts": [{"verdict": verdict, "at": at(when)} for verdict, when in verdicts]}
    comments = [hold(model.PARK_HOLDER, 0), hold("a-worker", 1), hold("b-worker", 2)]
    landed = change(2, 5, ("approve", 6), state="CLOSED", mergedAt=at(7))
    reached = lambda closed, *changes, reopened=None: {stage: round((since - now) / 3600) for stage, since in forecast.reached({"comments": comments, "closedAt": closed}, changes, reopened).items()}
    found = reached(at(9), change(1, 3, ("approve", 4)), landed, change(3, 7, ("approve", 8), state="CLOSED"), change(4, 10))
    cases.step("kept-stages", found == {"held": 1, "filed": 5, "approved": 6}, found)
    going = [reached(None, landed), reached(None, landed, change(3, 8)), reached(None, change(3, 8, ("approve", 9), state="CLOSED"))]
    cases.step("kept-going-on", going == [{"held": 1}, {"held": 1, "filed": 8}, {"held": 1}], going)
    again = [reached(None, change(3, 5), change(4, 8), reopened=at(6)), reached(at(9), landed, reopened=at(6)), reached(None, reopened=at(0))]
    cases.step("kept-reopened", again == [{"held": 6, "filed": 8}, {"held": 6}, {"held": 1}], again)
    rate = forecast.percent_dollars(forecast.Week(0.9, now + 86400, now), now)
    cases.step("kept-rate", rate is None, rate)


def kept_case(work, cases):
    stages(cases)
    box = project(work)
    number, older, stopped, broken = (file(box, title, holders=holder) for title, holder in (("Carry one", "a-worker"), ("Carry two", "b-worker"), ("Carry none", "c-worker"), ("Carry three", "d-worker")))
    folder = lambda name: box.config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(box.repository / ".claude" / "worktrees" / name))
    start = time.time()
    time.sleep(2.1)
    put_change(box, 1, number, "approve")
    time.sleep(1.1)
    now = time.time()
    cached = {"cache_read_input_tokens": 10**7, "cache_creation_input_tokens": 2 * 10**6, "cache_creation": {"ephemeral_1h_input_tokens": 10**6}, "output_tokens": 10**6}
    (folder("a-worker") / "s" / "subagents").mkdir(parents=True)
    # 4 dollars while it built, then 4 + 2 + 5 + 8 + 20 on one reply, repeated in a second file; what came before the hold, or from an unknown model, costs nothing;
    # two percent of the week were read before all but that one
    first = reply("m1", start + 0.1, 1) + reply("m0", start - 3600, 50) + reply("old", start - 5 * 86400, 70) + reply("m3", now, 50, model="<synthetic>") + reply("late", now + 3600, 90) + '{"type":"assistant","message":{"usage":1}}\n'
    replay_probe.write_text(folder("a-worker"), "s.jsonl", first)
    replay_probe.write_text(folder("a-worker") / "s" / "subagents", "t.jsonl", reply("m2", now, 1, **cached) + reply("m1", start + 0.1, 1))
    folder("b-worker").mkdir()
    replay_probe.write_text(folder("b-worker"), "s.jsonl", reply("n1", start + 0.1, 1))
    read = lambda task: json.loads(box.store("show", f"refs/teamwork-blackboard:w/{task}/task.json"))
    resolve = lambda task, *options: box.python(ROOT / "skills" / "kick-off" / "scripts" / "use-board.py", "resolve", task, "--summary", "It landed as asked.", *options, **MANAGER)
    time.sleep(1.1)
    resolve(older)
    aged = [file(box, title, holders="b-worker") for title in ("Close 6 days ago", "Close 8 days ago")]
    for one in aged:
        resolve(one)
    for one, days in zip(aged, (6, 8)):
        box.evaluate(f"import json, time, board, model; board.STORE.view(); at = model.stamp(time.time() - {days} * 86400); held = {{**board.meta({one}), 'closedAt': at, 'updatedAt': at}}; held.pop('took', None); board.STORE.write(lambda: board.STORE.stage(board.home({one}) + '/task.json', json.dumps(held))); print('null')")
    box.evaluate(f"import json, board; board.STORE.view(); held = board.meta({older}); held.pop('took'); board.STORE.write(lambda: board.STORE.stage(board.home({older}) + '/task.json', json.dumps(held))); print('null')")
    before = read(older)
    done = resolve(number)
    took = read(number).get("took", {})
    cases.step("kept-close", done.returncode == 0 and set(took["hours"]) == {"held", "filed", "approved"} and 0 < took["hours"]["filed"] < took["hours"]["held"] < 0.1
               and took["dollars"] == {"held": 43.0, "filed": 39.0, "approved": 39.0} and took["percentDollars"] == 100, (took, done.stderr))
    after = read(older)
    cases.step("kept-older", "took" not in before and after.pop("took", {}).get("dollars") == {"held": 4.0} and after == before and ["took" in read(one) for one in aged] == [True, False], (before, after, [read(one) for one in aged]))
    past = lambda: box.evaluate("import dataclasses, json, board; print(json.dumps([dataclasses.asdict(one) for one in board.past()]))")
    held = past()
    shutil.rmtree(box.config / "projects")
    cases.step("kept-gone", len(held) == 3 and past() == held and held[0]["dollars"]["held"] == 43.0, (held, past()))
    resolve(stopped, "--not-planned")
    cases.step("kept-stopped", read(stopped)["state"] == "stopped" and "took" not in read(stopped), read(stopped))
    root = file(box, "Carry parts", holders="e-worker")
    part = box.board("file", "--title", "Carry a part", "--body", box.work / "task.md", "--parent", root, **MANAGER).splitlines()[0].rsplit("/", 1)[-1]
    box.board("hold", part, "--holders", "f-worker", **MANAGER)
    ended = [resolve(part), resolve(root)]
    # each close looks at all closed before it, so the stopped one was looked at twice more
    cases.step("kept-parts", read(root)["state"] == "completed" and "took" not in read(root) and "took" in read(part) and "took" not in read(stopped), (read(root), read(part), [one.stderr for one in ended]))
    count = len(past())
    box.board("reopen", number, **MANAGER)
    open_again = len(past())
    resolve(number)
    cases.step("kept-again", count - open_again == 1 and len(past()) == count and read(number)["state"] == "completed" and read(number)["took"] == took and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", read(number)["reopenedAt"]), (read(number), took))
    late = file(box, "Carry again", holders="g-worker")  # held 40 hours ago, stopped, reopened now and closed
    box.evaluate(f"""import json, time, board, model
board.STORE.view()
path = board.comment_paths({late})[0]
held = {{**json.loads(board.STORE.read(path)), "created": model.stamp(time.time() - 144000)}}
board.STORE.write(lambda: board.STORE.stage(path, json.dumps(held)))
print("null")""")
    resolve(late, "--not-planned")
    box.board("reopen", late, **MANAGER)
    resolve(late)
    cases.step("kept-late", 0 <= read(late).get("took", {}).get("hours", {}).get("held", 40) < 1, read(late))
    folder("d-worker").mkdir(parents=True)
    replay_probe.write_text(folder("d-worker"), "s.jsonl", '{"type":"assistant","timestamp":"soon","message":{"usage":{"input_tokens":1}}}\n')
    done = resolve(broken)
    cases.step("kept-broken", done.returncode == 0 and read(broken)["state"] == "completed" and "took" not in read(broken) and f"board: what #{broken} took is not kept yet: " in done.stderr, (done.stderr, read(broken)))


CASES = {"stage": stage_case, "kept": kept_case}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in CASES):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    cases = replay_probe.Cases("forecast")
    with replay_probe.scratch("forecast-") as work:
        CASES[args[1]](work, cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
