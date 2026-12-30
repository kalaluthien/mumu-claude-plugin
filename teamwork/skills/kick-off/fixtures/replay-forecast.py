#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check what a goal still takes, on scratch boards whose past tasks have known hours and dollars, with transcripts of known price.

usage: replay-forecast.py [--case <name>]

- `range`: with too little past no end is told (`range-few`); a goal's hours and share follow the stage its task reached: held, filed, approved (`range-stage`); a goal's parts overlap, whoever
  holds them, and a waiting task starts after what it waits on, which is named (`range-order`); what a goal waits on holds its parts too, and a waiting task has spent no time yet, nor has one its worker let go, from the stage it reached, or one just reopened (`range-above`); the owner's word or a stopped task, not a completed one, ends the hours and is named, also where
  another goal waits on it (`range-owner`), one asked of the goal above and a stopped task that goal waits on too (`range-owner-above`); the output says how often such ranges held and names no
  promise (`range-rate`); an unread week leaves the shares out (`range-unread`); the pane's rows carry the same, a wait on another folder's task and a part of another folder's goal too (`range-rows-folder`), and a forecast that fails says so and leaves the board drawn (`range-rows`, `range-rows-failed`).
  Then, on made past tasks: those of the last 7 days that took longer than the task has (`draw-like`), the latest of two waits (`draw-waits`), 8 with dollars before a share is told (`draw-dollars`), the newest rate (`draw-rate`), and the
  words of a far end, of a full week and of one past its reset (`draw-words`).
- `kept`: a close keeps the hours and the dollars from each stage on, a reply repeated in a second transcript once, one before the hold and one after the close never (`kept-close`); the forecast reads
  the same once the transcripts are gone (`kept-gone`); a close also keeps what an earlier one left out, with its `updatedAt` as it was (`kept-older`); a stopped task keeps nothing (`kept-stopped`); a
  transcript that cannot be read costs no close (`kept-broken`); a goal with parts keeps nothing (`kept-parts`), and a task closed again keeps what its first close kept, which the forecast leaves out while it is open (`kept-again`); one that kept nothing before keeps its hours from the reopen
  (`kept-late`). A stage is the newest change's, filed
  before the close, from the first worker's hold (`kept-stages`); an abandoned one tells nothing, nor does a landed one while its task is open (`kept-going-on`), nor what came before a reopen (`kept-reopened`), and a week hardly begun gives no rate (`kept-rate`).

Each case prints `ok` or `fail`, then `PASS forecast` or `FAIL forecast`."""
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
# writes PAST completed tasks, the k-th closed 12 hours after the one before it, the last now, having taken 10 + k hours when held, 4 + k / 10 filed and 1 approved, and 20, 8 and 2 dollars
WRITE_PAST = f"""
import json, time, board, model
def change():
    for k in range({PAST}):
        number = board.next_number()
        closed = model.stamp(time.time() - 60 - ({PAST} - 1 - k) * 43200)
        board.STORE.stage(f"w/{{number}}/body.md", "Past.")
        board.save(number, title="Past", labels=[], state="completed", createdAt=closed, closedAt=closed, depends=[])
        took = {{"hours": {{"held": 10 + k, "filed": 4 + k / 10, "approved": 1.0}}, "dollars": {{"held": 20, "filed": 8, "approved": 2}}, "percentDollars": 10}}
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


def hours(line):
    found = re.search(r"(\d+\.\d) to (\d+\.\d) hours from now, finishes ", line)
    return found and (float(found[1]), float(found[2]))


def close_to(found, low, high):
    """Whether the hours FOUND are (LOW, HIGH), give or take what passes while the case runs."""
    return bool(found) and abs(found[0] - low) <= 0.15 and abs(found[1] - high) <= 0.15


def draws(cases):
    """The steps on past tasks made here, each with one stage."""
    now, day = time.time(), 86400
    past = lambda count, hours, ago=1, dollars=5, percent=None: [forecast.Past(now - ago * day - k, {"held": hours}, {"held": dollars} if dollars else {}, percent) for k in range(count)]
    task = lambda number, gone=0.0: forecast.Task(number, ("a-worker",), "held", now - gone * 3600, (), ())
    draw = lambda before, *tasks: forecast.ranges(before, {one.number: one for one in tasks}, {0: [one.number for one in tasks]}, now)[0]
    recent = [*past(8, 2), *past(8, 6), *past(20, 50, ago=8)]
    found = {gone: draw(recent, task(1, gone)).hours for gone in (0, 1, 4, 9)}
    one, two = task(1), forecast.Task(2, ("a-worker",), "filed", now, (), ())
    both = [*recent, *(forecast.Past(past_one.closed, {"filed": 1.0}, {}, None) for past_one in recent)]
    after = forecast.Task(3, ("a-worker",), "filed", now, (1, 2), ())
    waited = forecast.ranges(both, {1: one, 2: two, 3: after}, {0: [3]}, now)[0]
    cases.step("draw-waits", close_to(waited.hours, 3, 7), waited)
    cases.step("draw-like", close_to(found[0], 2, 6) and close_to(found[1], 1, 5) and close_to(found[4], 2, 2) and close_to(found[9], 2, 6), found)
    filed = forecast.Task(2, ("a-worker",), "filed", now, (), ())
    unpriced = [forecast.Past(one.closed, {"filed": 1.0}, {}, None) for one in past(8, 1)]
    told = {"few": draw([*past(7, 2), *past(5, 2, dollars=None)], task(1)), "enough": draw([*past(8, 2), *past(5, 2, dollars=None)], task(1)), "part": draw([*past(8, 2), *unpriced], task(1), filed)}
    cases.step("draw-dollars", told["few"].hours and told["few"].dollars is None and told["enough"].dollars == (5, 5) and told["part"].hours and told["part"].dollars is None, told)
    rates = forecast.rate([*past(1, 1, ago=3, percent=30), *past(1, 1, percent=10), *past(1, 1, ago=0)])
    cases.step("draw-rate", rates == 10, rates)
    words = {name: forecast.week_words(forecast.Week(percent, now + resets, now - 60), now, "3.0–4.0%") for name, percent, resets in (("open", 98.9, day), ("full", 99, day), ("past", 99, -30))}
    ends = [forecast.finish_words((1, hours), now) for hours in (19, 21)]
    cases.step("draw-words", words["open"].endswith("take 3.0–4.0%") and words["full"].endswith("take 3.0–4.0% · nothing new starts") and words["full"].startswith("Week 99.0% used · resets ")
               and re.fullmatch(r"A new week began \w{3} \d\d:\d\d, its usage not read yet · open goals take 3\.0–4\.0%", words["past"])
               and re.fullmatch(r"finishes \d\d:\d\d–\d\d:\d\d", ends[0]) and re.fullmatch(r"finishes \d\d:\d\d–\w{3} \d\d:\d\d", ends[1]), (words, ends))


def range_case(work, cases):
    draws(cases)
    box = project(work)
    held = file(box, "Build one", holders="a-worker")
    said = estimate(box)
    cases.step("range-few", "no end told; no cost told; too little past tells its end" in goal(said, held) and "from its build on: too few past tasks to tell" in said, said)
    box.evaluate(WRITE_PAST)
    filed, approved = file(box, "Judge one", holders="b-worker"), file(box, "Merge one", holders="c-worker")
    time.sleep(1.1)  # so each change is filed after its hold, in whole seconds
    put_change(box, 1, filed, "approve", "fix")
    put_change(box, 2, approved, "fix", "approve")
    said = estimate(box)
    lines = [goal(said, number) for number in (held, filed, approved)]
    cases.step("range-stage", close_to(hours(lines[0]), 10.9, 18.1) and close_to(hours(lines[1]), 4.1, 4.8) and close_to(hours(lines[2]), 1.0, 1.0)
               and all(f"; {share}–{share}% of the week; held by the {stage} of #{number} by {name}-worker" in line for line, share, stage, number, name in
                       zip(lines, ("2.0", "0.8", "0.2"), ("build", "judge", "merge"), (held, filed, approved), "abc"))
               and re.match(r"Week 2\.0% used · resets \w{3} \d\d:\d\d · open goals take 3\.0–3\.0%\n", said), said)

    def pair(title, one, two, *options):
        """A goal of two parts, held by ONE and TWO, each at its merge."""
        root = file(box, title)
        parts = [box.board("file", "--title", f"{title} {k}", "--body", box.work / "task.md", "--parent", root, *(options if k == 2 else ()), **MANAGER).splitlines()[0].rsplit("/", 1)[-1] for k in (1, 2)]
        for part, name in zip(parts, (one, two)):
            box.board("hold", part, "--holders", name, **MANAGER)
        time.sleep(1.1)
        for part in parts:
            put_change(box, 10 + int(part), part, "approve")
        return root, parts
    (alone, _), (apart, _) = pair("Same hands", "d-worker", "d-worker"), pair("Two hands", "e-worker", "f-worker")
    waiting = file(box, "After the build", "--depends", held)
    said = estimate(box, alone, apart, waiting)
    late = goal(said, waiting)
    cases.step("range-order", close_to(hours(goal(said, alone)), 1.0, 1.0) and close_to(hours(goal(said, apart)), 1.0, 1.0) and "0.4–0.4% of the week" in goal(said, alone)
               and hours(late) and hours(late)[0] > 20 and hours(late)[1] < 37 and late.endswith(f"held by the build of #{waiting}, which waits on #{held}") and not goal(said, filed), said)
    # a goal that waits, with a part of its own held long ago: read five hours on, the held task has spent five and the waiting ones none
    (above, _), late = pair("Wait above", "h-worker", "i-worker"), file(box, "Held and waiting", "--depends", held, holders="j-worker")
    box.board("depend", above, "--depends", held, **MANAGER)
    said = estimate(box, above)
    let_go, again = file(box, "Let go", holders="p-worker"), file(box, "Open again", holders="q-worker")
    let_filed, let_approved = file(box, "Let go filed", holders="p-worker"), file(box, "Let go approved", holders="p-worker")
    time.sleep(1.1)
    put_change(box, 3, let_filed)
    put_change(box, 4, let_approved, "approve")
    for number in (let_go, let_filed, let_approved):
        box.board("hold", number, "--holders", "", **MANAGER)
    box.evaluate(f"import json, time, board, model; board.STORE.view(); board.STORE.write(lambda: board.save({again}, reopenedAt=model.stamp(time.time() + 18000))); print('null')")
    later = box.evaluate(f"import json, time, board; found = board.forecasts(board.tree(None), time.time() + 18000)[0]; print(json.dumps([found[n].hours for n in ({held}, {late}, {let_filed}, {let_approved}, {let_go}, {again})]))")
    for number in (let_go, let_filed, let_approved, again):
        box.board("resolve", number, "--summary", "It is not needed.", "--not-planned", **MANAGER)
    cases.step("range-above", close_to(hours(goal(said, above)), 12.0, 20.0) and later[0][0] < 7 and later[1][0] > 17 and all(9.9 < found[0] < 11.1 and 17.9 < found[1] < 19.1 for found in later[4:]) and close_to(later[2], 4.1, 4.8) and close_to(later[3], 1.0, 1.0), (said, later))
    asking = file(box, "Ask first", holders="g-worker")
    box.board("comment", asking, "--blocked", "Which one do you want?", "--asks", "owner", "--option", "The first one", "--option", "The second one", **MANAGER)
    behind = file(box, "Behind the word", "--depends", asking)
    ended = file(box, "Stopped")
    waiting = file(box, "Wait on the stopped", "--depends", ended)
    box.board("resolve", ended, "--summary", "It is not needed.", "--not-planned", **MANAGER)
    done = file(box, "Done first")
    after = file(box, "After the done", "--depends", done)
    box.board("resolve", done, "--summary", "It landed as asked.", **MANAGER)
    said = estimate(box, asking, behind, waiting, after)
    cases.step("range-owner", goal(said, asking).endswith(f"no end told; 2.0–2.0% of the week; held by the owner's word on #{asking}") and "no end told" in goal(said, behind)
               and goal(said, behind).endswith(f"held by the owner's word on #{asking}") and "no end told" in goal(said, waiting) and goal(said, waiting).endswith(f"held by the wait on the stopped #{ended}")
               and hours(goal(said, after)), said)
    (root, parts), (alone, _) = pair("Park below", "k-worker", "l-worker"), pair("Ask above", "m-worker", "n-worker")
    free = estimate(box, root, alone)
    box.board("hold", parts[1], "--holders", "owner", **MANAGER)
    box.board("depend", alone, "--depends", ended, **MANAGER)
    box.board("comment", alone, "--blocked", "Which one do you want?", "--asks", "owner", "--option", "The first one", "--option", "The second one", **MANAGER)
    said = estimate(box, parts[0], alone)
    parked, asked = goal(said, root), goal(said, alone)
    cases.step("range-owner-above", parked.endswith(f"held by the owner's word on #{parts[1]}") and "no end told" in parked and hours(goal(free, root)) and hours(goal(free, alone)) and "no end told" in asked
               and asked.endswith(f"held by the owner's word on #{alone} and held by the wait on the stopped #{ended}"), (parked, free, asked))
    cases.step("range-rate", all(line in said.splitlines() for line in ("from its build on: 0 of 1 past ranges held the true hours", "from its judge on: 0 of 2 past ranges held the true hours",
                                                                         "from its merge on: 2 of 2 past ranges held the true hours")) and "never a promise" in said, said)
    rows = lambda: json.loads(box.python(replay_probe.ROUTER, "rows", "w", "--json", **MANAGER).stdout)
    shown = rows()
    drawn = shown["likely"]
    cases.step("range-rows", shown["week"].startswith("Week 2.0% used · resets ") and re.fullmatch(r"finishes (\w{3} )?\d\d:\d\d–(\w{3} )?\d\d:\d\d · 0\.2–0\.2% of the week", drawn[approved])
               and drawn[asking] == "2.0–2.0% of the week" and "None" not in drawn and "null" not in drawn, shown)
    (box.repository / "v").mkdir()
    there = [box.task(title, "--scope", "v", holders="o-worker", **MANAGER) for title in ("Build there", "Ask there")]
    box.board("comment", there[1], "--blocked", "Which one do you want?", "--asks", "owner", "--option", "The first one", "--option", "The second one", **MANAGER)
    here = [file(box, title, "--depends", wait) for title, wait in zip(("Wait on there", "Wait on its word"), there)]
    top, part = box.task("Goal there", "--scope", "v", **MANAGER), file(box, "Part here", holders="r-worker")
    sha = box.evaluate(f"import json, board; board.STORE.view(); print(json.dumps(board.body_sha(board.body({top}))))")
    body = replay_probe.write_text(box.work, "top.md", replay_probe.BODY.rstrip("\n") + f"\n2. [task] #{part} Part here\n")
    box.board("edit", top, "--body", body, "--reason", "It gains a part.", "--base", sha, **MANAGER)
    drawn, said = rows()["likely"], estimate(box, here[0])
    cases.step("range-rows-folder", re.match(r"finishes \w{3} \d\d:\d\d–\w{3} ", drawn[here[0]]) and hours(goal(said, here[0]))[0] > 20 and "finishes" not in drawn[here[1]] and not {*there, top} & set(drawn) and drawn[part].startswith("finishes "), (drawn, said))
    week(box, name="other")
    said, shown = estimate(box, held), rows()
    cases.step("range-unread", said.startswith("The week's usage cannot be read, so no share of it is shown.\n") and "; its share of the week is unknown; " in goal(said, held) and hours(goal(said, held))
               and "%" not in json.dumps(shown["likely"]) and shown["likely"][held].startswith("finishes "), (said, shown))
    box.evaluate("import json, board; board.STORE.view(); board.STORE.write(lambda: board.STORE.stage(f'{board.home(4)}/task.json', json.dumps({**board.meta(4), 'took': {'hours': 5}}))); print('null')")
    shown = rows()
    cases.step("range-rows-failed", shown["week"].startswith("No forecast is shown: ") and shown["likely"] == {} and len(shown["tasks"]) > 5, shown)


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
    box.evaluate(f"import json, board; board.STORE.view(); held = board.meta({older}); held.pop('took'); board.STORE.write(lambda: board.STORE.stage(board.home({older}) + '/task.json', json.dumps(held))); print('null')")
    before = read(older)
    done = resolve(number)
    took = read(number).get("took", {})
    cases.step("kept-close", done.returncode == 0 and set(took["hours"]) == {"held", "filed", "approved"} and 0 < took["hours"]["filed"] < took["hours"]["held"] < 0.1
               and took["dollars"] == {"held": 43.0, "filed": 39.0, "approved": 39.0} and took["percentDollars"] == 100, (took, done.stderr))
    after = read(older)
    cases.step("kept-older", "took" not in before and after.pop("took", {}).get("dollars") == {"held": 4.0} and after == before, (before, after))
    past = lambda: box.evaluate("import dataclasses, json, board; print(json.dumps([dataclasses.asdict(one) for one in board.past()]))")
    held = past()
    shutil.rmtree(box.config / "projects")
    cases.step("kept-gone", len(held) == 2 and past() == held and held[0]["dollars"]["held"] == 43.0, (held, past()))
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


CASES = {"range": range_case, "kept": kept_case}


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
