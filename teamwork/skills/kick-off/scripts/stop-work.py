#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Stop a task before it lands, in the one way named, leaving nothing running or in doubt and everything its worker made kept.

usage: stop-work.py pause <task> [--until <task>] [--owner-said <file>]
usage: stop-work.py drop <task> [--owner-said <file>]
usage: stop-work.py fold <task> --into <task> [--owner-said <file>]
usage: stop-work.py hand <task> --to <name> [--from <branch>] [--answers <url>] [--owner-said <file>]

A manager runs it, on a task with its open parts. `pause` parks the task until the owner's word, or with `--until` lets it wait on that open task; `drop` stops it;
`fold` stops it, its work and those that wait on it going to the open task `--into`; `hand` gives it to the worker `--to`, on a new branch of that name from the
work of the one before, `--from` naming the branch when several hold some, and `--answers` the worker's question it settles.
Each first looks at all it needs and, when something is in the way, says what and changes nothing, exit 2: a worker of it at work, a program, a subagent or a merge that
one started and that still runs, which you `tell` it to end, or a task, a name or a branch that does not fit. Then it keeps what stands in each worktree of those workers but for
ignored files, by a commit on a new branch, leaving the worktree as it is; writes on the task who had it, the branches and commits, the open
changes, each worker's last report and how the work goes on; closes each worker that holds no other work; and, but for a pause, abandons the open changes that cite
these tasks alone. It removes no branch and no worktree with unlanded work: that takes the owner's word.
It prints each task that waits on a dropped one, for you to free by `depend` or stop. A call that stopped half way can be made again, and ends the same."""
import dataclasses
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import landing  # noqa: E402
import model  # noqa: E402
import rules  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402
import stopping  # noqa: E402

CLOSE_SECONDS = 300  # past the waits of a `close`, each of which it ends itself


# --- the look, which writes nothing


@dataclasses.dataclass
class Plan:
    """What a stop of `tasks`, the root first, finds: `had`, the tasks each worker had by name; `others`, the open tasks each holds beside them; `gone`, the names that let these
    go for others, so are left alone; `places`, where work stands; `changes` to abandon or keep open, `shared` ones, which cite another task too, and `stashes`."""
    tasks: list
    had: dict
    others: dict
    gone: set
    places: list
    changes: list
    shared: list
    stashes: list

    @property
    def inside(self):
        return {task["number"] for task in self.tasks}


def tree_of(number):
    """The open task NUMBER and its open parts at any depth."""
    found, pending = [], [number]
    while pending:
        task = board.fresh(pending.pop(0))
        if task and task["state"] == "open":
            found.append(task)
            pending += model.parts(task["body"])
    if not found or found[0]["number"] != number:
        raise model.Refused(f"#{number} is no open task")
    return found


def stopped_parts(task):
    """The parts of TASK, at any depth, that were stopped, not completed."""
    found, pending = [], model.parts(task["body"])
    while pending:
        if (part := board.fresh(pending.pop(0))):
            found += [part] if part["state"] != "open" and not model.completed(part) else []
            pending += model.parts(part["body"])
    return found


def busy(names):
    """Why the workers NAMES cannot be stopped now, a line each."""
    listed = session.sessions()[0]
    if session.live_names() is None:
        raise model.Refused("herdr gives no list, so who is at work is unknown; nothing stopped")
    lines = []
    for one in (one for one in listed if one.get("name") in names):
        name, session_id = one["name"], (one.get("agent_session") or {}).get("value")
        if one.get("agent_status") == "working":
            lines.append(f"{name} is at work")
        runs = agent.runs([session_id])[session_id] if session_id else []
        lines += [f"{name} still runs `{command}`, pid {pid}" for pid, command, *_ in runs]
        if not runs and session_id and agent.background(session_id):
            lines.append(f"{name} waits on a subagent or a background command")
    return lines + [f"{one['by']}'s merge of change {one['change']} is in the landing queue" for one in landing.tickets() if one["by"] in names]


def look(number, reason, to=None):
    """The `Plan` of a stop of task NUMBER whose changes close for REASON; a refusal while a worker of it, other than TO, is busy."""
    if agent.writer().role != model.Role.MANAGER:
        raise model.Refused("a manager stops work: a worker asks its manager by `BLOCKED:`")
    tasks, had, now = tree_of(number), {}, set()
    inside = {task["number"] for task in tasks}
    for task in tasks:
        named = [[name for name in held if name not in (model.PARK_HOLDER, to)] for held in model.holder_values(task)]
        now |= set(named[-1] if named else ())
        for name in next((held for held in reversed(named) if held), ()):  # the last ones where nobody holds it, since a close takes the name off
            had.setdefault(name, []).append(task["number"])
    for task in [] if had else stopped_parts(tasks[0]):  # reopened alone, after a stop that found only its parts held
        for name in next((held for held in reversed(model.holder_values(task)) if held and held != [model.PARK_HOLDER]), ()):
            had.setdefault(name, []).append(task["number"])
    everything = board.tasks("open") or []
    others = {name: [task["number"] for task in everything if rules.holds(task, name) and task["number"] not in inside] for name in had}
    gone = {name for name in had if others[name] and name not in now}
    if lines := busy(set(had) - gone):
        raise model.Refused("; ".join(lines) + ". `tell` each to end what it started and to `comment` its next step, then run this again; nothing stopped")
    cites = [entry for entry in landing.records() or [] if rules.cited(entry) & inside]
    changes = [entry for entry in cites if rules.cited(entry) <= inside and (entry["state"] == "OPEN" or entry.get("reason") == reason)]
    other = {entry["headRefName"]: entry for entry in landing.records() or [] if entry["state"] == "OPEN" and not rules.cited(entry) & inside}
    is_landed = stopping.landed()
    every = [place for name in had for place in stopping.places(name, number)]
    places = [place for place in every if place.dirty or place.unfinished or not is_landed(place.head)]
    for place in places:
        place.apart = (f"{place.name} goes on with other work" if place.name in gone
                       else f"its open change {landing.url(other[place.branch])} is for {numbers(sorted(rules.cited(other[place.branch]))) or 'no task'}" if place.branch in other else place.apart)
    return Plan(tasks, had, others, gone, places, changes, [entry for entry in cites if entry["state"] == "OPEN" and not rules.cited(entry) <= inside], stopping.stashes(every))


def taken(plan):
    """The places whose work a stop hands on: those it keeps, else all that earlier stops of this task kept of a worker that went on with other work since."""
    return ([place for place in plan.places if not place.apart]
            or [place for place in plan.places if place.name in plan.gone and (place.kept or place.snapshot)])


def successor(plan, to, chosen):
    """The place whose work the worker TO starts from, None for the base alone; a refusal when several fit and CHOSEN names none, or when TO's branch holds other work."""
    found, root = taken(plan), shell.main_checkout()
    if chosen:
        found = [place for place in plan.places if chosen in (place.branch, place.kept)]
        if not found and landing.tip(chosen, root) != landing.tip("HEAD", root):
            raise model.Refused(f"`--from {chosen}` names no branch of this work; nothing stopped")
    elif not found and plan.places:
        raise model.Refused("work that may be of it was left alone: " + "; ".join(f"`{place.branch or place.head}`, since {place.apart}" for place in plan.places)
                            + "; name by `--from` the one to start from, or the base for none; nothing stopped")
    if len(found) > 1:
        proposed = {entry["headRefName"] for entry in plan.changes}
        found = [place for place in found if place.branch in proposed] if len([place for place in found if place.branch in proposed]) == 1 else found
    if len(found) > 1:
        raise model.Refused("several branches hold work of it: " + ", ".join(f"`{place.branch or place.head}`" + (f" in {place.tree}" if place.tree else "") for place in found)
                            + "; name by `--from` the one to start from, the others being named on the task; nothing stopped")
    old, start = landing.tip(f"refs/heads/{to}", root), found[0].head if found else landing.tip("HEAD", root)
    if old and not landing.holds(old, start, root) and not shell.worktree(to).exists():
        raise model.Refused(f"branch `{to}` holds other work: give `--to` another name; nothing stopped")
    if shell.worktree(to).exists() and not recorded(plan.tasks[0], f"handed to {to}", to=to):  # made by an earlier call of this hand, or else without this work
        raise model.Refused(f"{to} has the worktree {shell.worktree(to)} already, which lacks this work: give `--to` a new name; nothing stopped")
    return found[0] if found else None


def open_task(number, plan):
    task = board.fresh(number)
    if not task or task["state"] != "open":
        raise model.Refused(f"#{number} is no open task; nothing stopped")
    if number in plan.inside:
        raise model.Refused(f"#{number} is #{plan.tasks[0]['number']} or a part of it; nothing stopped")
    return task


def check_waits(task, depends):
    try:
        board.check_links(task["number"], task["body"], depends)
    except LookupError as e:
        raise model.Refused(f"{e}; nothing stopped") from e


# --- the record


def last_report(tasks, name):
    """The url of the newest record NAME wrote on TASKS that says where the work stands; None without one."""
    written = [comment for task in tasks for comment in task["comments"] if comment["author"] == name and model.shown(comment).startswith((model.INFORM, model.ASK))]
    return max(written, key=lambda comment: comment["created"])["url"] if written else None


def numbers(found):
    return ", ".join(f"#{number}" for number in found)


def place_lines(place):
    where = f"the worktree {place.tree}"
    if place.apart:
        yield f"- Left alone, since {place.apart}: " + (f"{where}, on " if place.tree else "") + f"branch `{place.branch}` at {place.head}" + (", with edits uncommitted there, which may be of this task" if place.dirty else "") + (
            f"; branch `{place.kept}` holds the same, kept by an earlier stop." if place.kept else ".")
        return
    yield f"- Kept: branch `{place.kept}` at {place.commit} holds " + (f"all that stands in {where}" if place.tree else f"work of {place.name} that is in no worktree") + (
        ", edits never committed included." if place.dirty else ".")
    if place.unfinished:
        yield f"- An unfinished {place.unfinished} stands in {where}, so that branch is no whole work: " + (
            f"the commits still to replay are on `{place.branch or place.head}`, which goes on from before the rebase." if place.unfinished == "rebase"
            else f"a file may hold conflict marks, and `{place.branch or place.head}` is the work before it.") + " Finish or abort it there, or start from that one."
    for branch in place.lone:
        yield f"- Kept: branch `{branch}` holds a commit only that unfinished {place.unfinished or 'work'} named."
    if place.tree:
        yield f"- {where[0].upper()}{where[1:]} stays as it was, on " + (f"the branch `{place.branch}`" if place.branch else "no branch") + f" at {place.head}" + (", its edits uncommitted there too" if place.dirty else "") + "; nothing removes it or a kept branch without the owner's word."


def record(plan, way, fate, onward, waits):
    """What a session that remembers nothing needs to go on, each thing as this stop leaves it: FATE says what becomes of an open change."""
    lines = [f"- Had it: {name}, {numbers(tasks)}; the session {name} " + (f"stays live, since it holds {numbers(plan.others[name])} too." if plan.others[name] else "is closed.")
             for name, tasks in plan.had.items()] or ["- Had it: no one."]
    lines += [line for place in plan.places for line in place_lines(place)] or ["- Kept: nothing, since no work of it stands in a worktree or on a branch."]
    lines += [f"- Stashed: `git stash apply {commit}` brings back \"{title}\", which is on no branch." for commit, title in plan.stashes]
    lines += [f"- Its change {landing.url(entry)} {fate}." for entry in plan.changes]
    lines += [f"- The change {landing.url(entry)} stays open, since it also carries {numbers(sorted(rules.cited(entry) - plan.inside))}." for entry in plan.shared]
    lines += [] if plan.changes or plan.shared else ["- It has no open change."]
    for name in plan.had:
        said = last_report(plan.tasks, name)
        lines.append(f"- Where {name} stood, with its next step: {said}" if said else f"- {name} wrote no report, so what it had not written down is lost; read the kept branch.")
    lines += [f"- Still asked: {question['ask']['url']}" for task in plan.tasks for question in model.open_questions(task)]
    lines += [f"- Waits on it: #{task['number']} {task['title']}; {waits.format(freeing=board.freeing(task, plan.inside))}." for task in board.waiters(plan.inside)] or ["- No open task waits on it."]
    return f"{model.INFORM}: work stopped: {way}\n\n" + "\n".join(lines) + f"\n- To go on: {onward}\n"


def recorded(task, way, plan=None, to=None):
    """Whether a call that stopped half way wrote the record of this very stop: nobody but TO took the task since, and with PLAN it names each commit kept now."""
    for comment in reversed(task["comments"]):
        if (text := model.shown(comment)).startswith(f"{model.INFORM}: work stopped: "):  # a stop of another form since makes this one new
            return text.startswith(f"{model.INFORM}: work stopped: {way}\n") and (plan is None or all(place.commit in text for place in plan.places if not place.apart))
        if set((comment.get("fields") or {}).get("holders") or ()) - {model.PARK_HOLDER, to}:
            return False
    return False


# --- the acts, each of which may run again


def carry_out(plan, way, fate, onward, waits, to=None):
    """Keep, record and close, as every way does; the record's text."""
    number, count = plan.tasks[0]["number"], {}
    for place in plan.places:
        if not place.apart:
            stopping.keep(place, f"{place.name}-kept-{number}")
    text = record(plan, way, fate, onward(), waits)
    if not recorded(plan.tasks[0], way, plan, to):
        print(board.comment(number, text))
    for name in plan.had:
        if plan.others[name]:
            print(f"{name} stays live, since it holds {numbers(plan.others[name])} too" + ("" if name in plan.gone else f"; `tell` it that #{number} stopped"))
            continue
        # `--force` passes only its open question, which the record names and leaves open
        done = subprocess.run([sys.executable, HERE / "use-session.py", "--repository", str(shell.main_checkout()), "close", name, "--force"], capture_output=True, text=True, timeout=CLOSE_SECONDS)
        print((done.stdout + done.stderr).strip())
        if done.returncode:
            raise LookupError(f"{name} was not closed, so #{number} is not stopped yet: its work is kept and recorded; mend that, then run this again")
    return text


def owner_words(options):
    """(text below the keyword line, fields) of a decision that quotes the owner, or of the manager's own."""
    if not options.owner_said:
        return "", {"by": agent.writer().name}
    return "\n\n" + rules.quoted(pathlib.Path(options.owner_said).read_text()), {"by": "owner"}


def decide(task, sentence, options, **fields):
    said, by = owner_words(options)
    print(board.comment(task["number"], f"{model.ANSWER}: {sentence}{said}", {"decision": sentence, **by, **fields}))


def put_down(plan):
    """The holders of a stopped task: none, since a worker that stays live for other work holds this no more; a park stays, being the owner's to end."""
    return {} if model.status(plan.tasks[0]).parked else {"holders": []}


def check_words(options, plan, holders=None, **fields):
    """A refusal, before any write, of a decision the board would refuse after it, or of HOLDERS that take a task the owner parked without their word."""
    said, by = owner_words(options)
    task = plan.tasks[0]
    found = rules.write_refusals("comment", task["number"], {"text": f"{model.ANSWER}: stop{said}", "decision": "stop", **by, **fields}, agent.writer())
    found += [line for one in plan.tasks if holders is not None and (model.holder_values(one) or [None])[-1] != holders for line in board.park_refusals(one["number"], holders, by["by"])]
    if found := found + model.decision_refusals(task["number"], {"decision": "stop", **by, **fields}, model.read_tree(task["number"], board.fresh)):
        raise model.Refused("; ".join(found) + "; nothing stopped")


def abandon(plan, reason):
    for entry in plan.changes:
        if entry["state"] == "OPEN":
            print(landing.abandon(entry["number"], reason, agent.writer()))


def pause(options):
    plan, number = look(options.task, None), options.task
    holders = [] if options.until else [model.PARK_HOLDER]
    check_words(options, plan, holders)
    depends = {}
    if options.until:
        open_task(options.until, plan)
        depends = {task["number"]: [*dict.fromkeys([*task["depends"], options.until])] for task in plan.tasks}  # a part too, or it would look free to start
        for task in plan.tasks:
            check_waits(task, depends[task["number"]])
    names = [name for name in plan.had if name not in plan.gone]
    waits = sorted({*board.blockers(number), *([options.until] if options.until else [])} - plan.inside)
    when = " and ".join([f"once {numbers(waits)} is completed"] * bool(waits) + ["at the owner's word"] * (not options.until))
    back = lambda: f"{when}, " + ("; ".join(
        f"`use-board.py decide {one} --decision \"Go on with this work\" --holders {name}`" + ("" if options.until else " with `--by owner --owner-said <file>`") for name in names for one in plan.had[name]) + (
        "; then " + " and ".join(f"`use-session.py restore {name}`" for name in names)) if names else "give it a holder and `start` that worker") + (
        f"; if a session cannot come back, `stop-work.py hand {number} --to <name>{'' if options.until else ' --owner-said <file>'}` gives the task to a new worker."
        + ("" if options.until else " `<file>` holds the owner's words, without which the task stays paused."))
    way = f"paused until #{options.until} is completed" if options.until else "paused until the owner's word"
    carry_out(plan, way, "stays open and out of the landing queue, where `merge` refuses it until a worker holds the task again", back, "it keeps waiting")
    for task in reversed(plan.tasks):  # before the holder goes, so no task looks free to start
        if depends and depends[task["number"]] != task["depends"]:
            print(board.depend(task["number"], depends[task["number"]]))
    for task in plan.tasks:
        decide(task, model.PAUSED if options.until else "Pause this until the owner says to go on", options, holders=holders)
    for task in board.waiters(plan.inside):
        print(f"#{task['number']} {task['title']}: waits on the paused work and keeps waiting")
    if not options.until:
        print(f'tell the owner: 멈췄습니다: "{plan.tasks[0]["title"]}". 작업물은 모두 보관했고, "재개"라고 하시면 이어서 합니다.')


def drop(options):
    reason = f"task {options.task} was dropped"
    plan = look(options.task, reason)
    check_words(options, plan)
    parked = " --owner-said <file with the owner's words>" if model.status(plan.tasks[0]).parked else ""
    carry_out(plan, "dropped", "is abandoned by this stop",
              lambda: f"nothing goes on; to take it up again, `use-board.py reopen {options.task}`, then `stop-work.py hand {options.task} --to <name>{parked}`, whose branch starts from the kept one, and start that worker by the call it prints.",
              "it cannot start until the manager frees it by `{freeing}`, or stops it too")
    abandon(plan, reason)
    stranded = board.waiters(plan.inside)
    decide(plan.tasks[0], "Drop this work and keep what was made", options, **put_down(plan))
    board.resolve(options.task, f"{model.INFORM}: Dropped; what was made is kept until the owner says to remove it", False)
    for task in stranded:
        print(f"#{task['number']} {task['title']}: waits on the dropped work for good: free it by `{board.freeing(task, plan.inside)}`, or stop it")
    waited = ", ".join(task["title"] for task in stranded) or "없음"
    print(f'tell the owner: 그만두었습니다: "{plan.tasks[0]["title"]}". 만들던 것은 지우지 않고 보관했습니다. 이 작업을 기다리던 일: {waited}.')


def fold(options):
    reason = f"its work goes on in task {options.into}"
    plan = look(options.task, reason)
    check_words(options, plan)
    into = open_task(options.into, plan)
    moved = {task["number"]: (task, [*dict.fromkeys([*(one for one in task["depends"] if one not in plan.inside), *([options.into] if task["number"] != options.into else [])])])
             for task in board.waiters(plan.inside)}  # the target itself waits on the stopped one no more
    for task, depends in moved.values():
        check_waits(task, depends)
    holder = " and ".join(name for name in (model.holder_values(into) or [()])[-1] if name != model.PARK_HOLDER)

    def onward():
        # of each worktree what stands there, else the last state kept of it, since an earlier one would bring back what the worker took out
        last = {stopping.snapshot_title(place.tree) if place.tree else place.snapshot or place.branch: place for place in sorted(taken(plan), key=lambda place: bool(place.tree))}
        merges = [f"`git merge {place.start()}`" for place in last.values()]
        found = holder or "that worker"
        return (("once the owner lets that task go on, " if model.status(into).parked else "")
                + ("" if holder else f"the manager gives {into['url']} a worker by `use-board.py decide {options.into} --decision <why> --holders <name> --tier \"<tier>: <reason>\"`, then starts it by `use-session.py start` with the arguments"
                                     f" `worker <name> manager {agent.writer().name} {into['url']}`; then ")
                + (f"{found} runs {' and '.join(merges)} in its own worktree, which brings the kept work there, and " if merges else f"{found} ") + f"does that next step as part of {into['url']}.")
    way = "folded into another task"
    text = carry_out(plan, way, "is abandoned by this stop", onward, f"it waits on #{options.into} from now on")
    head = f"{model.INFORM}: this takes over the work of another task\n\n- From: {plan.tasks[0]['url']}\n"
    if not any(model.shown(comment).startswith(head) for comment in into["comments"]):
        print(board.comment(options.into, head + text.split("\n\n", 1)[1]))
    abandon(plan, reason)
    for number, (_, depends) in moved.items():
        print(board.depend(number, depends))
    decide(plan.tasks[0], "Go on with this work in another task", options, **put_down(plan))
    board.resolve(options.task, f"{model.INFORM}: Its work goes on in another task\n\n{into['url']}", False)


def hand(options):
    if model.role_of(options.to) != model.Role.WORKER:
        raise model.Refused(f"{options.to} is no worker's name: end it in `-worker`")
    reason = f"{options.to} takes task {options.task} over and files its own change"
    plan = look(options.task, reason, options.to)
    answers = {"answers": [options.answers]} if options.answers else {}
    check_words(options, plan, [options.to], **answers)
    if all((model.holder_values(task) or [None])[-1] == [options.to] for task in plan.tasks):
        raise model.Refused(f"{options.to} holds #{options.task} already; nothing stopped")
    place = successor(plan, options.to, options.from_)
    base = landing.git("symbolic-ref", "--short", "HEAD", cwd=shell.main_checkout()).stdout.strip() or "HEAD"
    call = f"worker {options.to} manager {agent.writer().name} {plan.tasks[0]['url']}"
    onward = lambda: (f"this stop gives the task to {options.to}, with the worktree {shell.worktree(options.to)} on a new branch `{options.to}` from `{place.start() if place else base}`; the manager starts"
                      f" that worker by `use-session.py start` with the arguments `{call}`, and it does the next step there. Until it is live, the task's head shows it as `was {options.to}`.")
    carry_out(plan, f"handed to {options.to}", "is abandoned by this stop, and the new worker files its own", onward, "it keeps waiting", options.to)
    abandon(plan, reason)
    start = place.start() if place else base
    if not shell.worktree(options.to).exists():
        print(landing.add(options.to, start, options.to))
    elif not landing.holds(start, f"refs/heads/{options.to}", shell.main_checkout()):
        raise LookupError(f"the work changed since the call that made {shell.worktree(options.to)}, which lacks `{start}`: `git merge` it there, then run this again")
    for task in reversed(plan.tasks):  # the root last, so a call made again still finds it to do
        if (model.holder_values(task) or [None])[-1] != [options.to]:
            decide(task, f"{options.to} takes this over", options, holders=[options.to], **(answers if task is plan.tasks[0] else {}))
    print(f"start {options.to} with `{call}`")


task = "<task> --owner-said="
shell.command(__doc__, {"pause": (pause, f"{task} --until="), "drop": (drop, task), "fold": (fold, f"{task} --into=!"), "hand": (hand, f"{task} --to=! --from= --answers=")},
              types={name: board.task_number for name in ("task", "until", "into")})
