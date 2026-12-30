"""The team's pure control, each rule a function of `model` values and of what a caller read, never reading anything itself:
- the task board: `tree(nodes, live)` the open tasks in reading order, `layout` its lines as text, `grouped` the tasks the pane draws, by what each needs from the owner
- the heartbeat: `manager_gaps` and `worker_gaps`, each gap a line naming the act that closes it, `goals`, `change_line`, `parent_lines`, `midway_line`, `rebalance_lines`, `fold_lines`, `uneven_line`, `order_lines`
- the write gate `write_refusals`, by the one table `MAY` of which role may write which kind of record
- the approval carry of a change: `approved`, `sent_back_after`, `cited`
- the time estimate: `group`, `bounds`, `total_range`, `restart_hours`, `durations`
- the worker prompt's steering lines: `steering`, from the table assets/handoff-worker-prompt.md holds
- the criteria form: `command_of`, `check_verdict`, `slot`, `live_stage`, `lint` and `body_refusals`, which run-criteria.py and every body write read a criterion by"""
import dataclasses
import datetime
import random
import re
import shlex
import statistics
import unicodedata

import model
import policy

# --- display cells


def cells(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


# --- the task board

SHOWN_WAITS = 3  # the tasks a row names among those it waits on, the rest counted
MARKS = {"owner": "!", "held": "●", "blocked": "⊘", "ready": "○", "parked": "‖"}
GROUPS = ("owner", "working", "ready", "waiting", "parked")  # what a task needs from the owner, in the pane's order; `parked` follows model.Wait and goes before `waiting` there


def entry(node, live=None):
    """One task as the board shows it: its state, each assigned session with what it does now by LIVE, each live session's status by name, and the open tasks it waits on."""
    waits = [blocker["number"] for blocker in node["blockedBy"]["nodes"] if not model.completed(blocker)]
    state = model.status(node, waits, live, [any(not model.completed(wait) for wait in part["blockedBy"]["nodes"]) for part in node["parts"]["nodes"] if part["state"] == "open"])
    # herdr calls a session that ended its turn `done`, which on a task's row would read as the task done
    doing = lambda name: "" if live is None or name == model.PARK_HOLDER else {"done": "idle"}.get(now := live.get(name, "gone"), now)
    return {"number": node["number"], "title": node["title"], "state": state.wait.value, "workers": [(name, doing(name)) for name in state.recorded or ()], "waits": waits,
            "latest": max((comment["created"] for comment in model.as_task(node)["comments"]), default=""), "tasks": []}


def tree(nodes, live=None):
    """The open tasks as a tree, parts under their parent by number, roots by need: waiting on the owner first, then held, then the rest, latest comment first in each."""
    items = {node["number"]: entry(node, live) for node in nodes}
    top = []
    for node in nodes:
        (items[parent]["tasks"] if (parent := (node["parent"] or {}).get("number")) in items else top).append(items[node["number"]])

    def need(task):
        task["tasks"].sort(key=lambda part: part["number"])
        parts = [need(part) for part in task["tasks"]]
        return min([{"owner": 0, "held": 1}.get(task["state"], 2)] + [part[0] for part in parts]), max([task["latest"]] + [part[1] for part in parts])
    needs = {task["number"]: need(task) for task in top}
    return sorted(sorted(top, key=lambda task: (needs[task["number"]][1], -task["number"]), reverse=True), key=lambda task: needs[task["number"]][0])


def assigned(task):
    """TASK's pieces after its title: each worker by its whole name with what it does now, then the open tasks it waits on."""
    more = len(task["waits"]) - SHOWN_WAITS
    waits = " ".join(["←", *(f"#{number}" for number in task["waits"][:SHOWN_WAITS]), *([f"+{more}"] if more > 0 else [])])
    return [f"{name} {doing}".strip() for name, doing in task["workers"] or [("unassigned", "")]] + ([waits] if task["waits"] else [])


def layout(tasks):
    """A line for each task in reading order, its parts under it, the workers in one column beside the titles."""
    placed = []

    def place(task, depth):
        placed.append((task, depth))
        for part in task["tasks"]:
            place(part, depth + 1)
    for task in tasks:
        place(task, 0)

    def more_at(index, depth):
        return next((later == depth for _, later in placed[index + 1:] if later <= depth), False)
    out = []
    for index, (task, depth) in enumerate(placed):
        guide = "".join("│ " if more_at(index, level) else "  " for level in range(1, depth)) + ("" if not depth else "├ " if more_at(index, depth) else "└ ")
        out.append((f"{guide}{MARKS[task['state']]} #{task['number']} {task['title']}", "  ".join(assigned(task))))
    column = max((cells(label) for label, _ in out), default=0) + 2
    return [label + " " * (column - cells(label)) + rest for label, rest in out]


def grouped(nodes, live=None):
    """The open tasks as the pane draws them, each once, by group and in an order that only a task's own change moves: by number, the running ones by their worker's name first.
    `waits` pairs each task waited on with `stopped` when no work will complete it, `root` is the goal the task counts under and `done` the completed parts it adds to that goal."""
    items = {node["number"]: entry(node, live) for node in nodes}
    parents = {node["number"]: above for node in nodes if (above := (node["parent"] or {}).get("number")) in items}

    def group(node, item):
        state = item["state"]
        if state == "owner" or any(doing == "blocked" for _, doing in item["workers"]):  # herdr's `blocked`: a session stopped on a prompt
            return "owner"
        if state == "parked":
            return "parked"
        if any(doing != "gone" for _, doing in item["workers"]):
            return "working"
        return "waiting" if item["waits"] or any(part["state"] == "open" for part in node["parts"]["nodes"]) else "ready"

    def root(number):
        chain = [number]
        while (above := parents.get(chain[-1])) is not None:
            if above in chain:
                return min(chain[chain.index(above):])
            chain.append(above)
        return chain[-1]
    out = []
    for node in nodes:
        item = items[node["number"]]
        asked = [question["ask"] for question in model.open_questions(node) if question["fields"].get("asks") == "owner"]
        out.append({"number": node["number"], "title": node["title"], "group": group(node, item), "asks": [model.first_line(ask) for ask in asked], "workers": item["workers"],
                    "parent": parents.get(node["number"]), "root": root(node["number"]), "done": node["done"],
                    "waits": [(blocker["number"], "stopped" if blocker["state"] == "stopped" else "") for blocker in node["blockedBy"]["nodes"] if not model.completed(blocker)]})
    leads = lambda task: next((name for name, doing in task["workers"] if doing != "gone"), "") if task["group"] == "working" else ""
    return sorted(out, key=lambda task: (GROUPS.index(task["group"]), leads(task), task["number"]))


LOOKED = {"keep": "kept", "correct": "to correct", "report": "reported", "early": "too early"}  # a judge's look at a choice, as its row says it


def choice_rows(choices, now):
    """The rows of the `model.lone_choices` CHOICES the pane shows at NOW, in seconds. One goes at once when a later decision superseded it, but a while later where the team's own mended
    what a judge found wrong, and as long after a judge kept it."""
    rows = []
    for choice in choices:
        look = choice["look"]
        result = look["fields"]["result"] if look else None
        if choice["replaced"] and (result != "correct" or choice["replaced"]["fields"].get("by") == "owner"):
            continue
        settled = choice["replaced"]["created"] if choice["replaced"] else look["created"] if result == "keep" else None
        if settled is None or now - model.seconds(settled) < policy.KEPT_SECONDS:
            rows.append({"ref": choice["ref"], "number": choice["task"], "decision": choice["decision"], "undo": choice["undo"], "wrongIf": choice["wrong_if"],
                         "result": "corrected" if choice["replaced"] else LOOKED.get(result, ""), "found": look["fields"]["found"] if look else ""})
    return rows


# --- the heartbeat

GOAL_STATES = {"asks": "waits on your manager", "waits": "waits on a task", "open": "is open"}
CHECK = "then fix any mismatch between its decisions, its `holders` and your progress"
COVERED = re.compile(r"covers:\s*`([^`]*)`")


def holds(task, name):
    return bool(values := model.holder_values(task)) and name in values[-1]


def waiting(task, open_tasks, blockers):
    """`model.waiting` of an open task, by BLOCKERS of it and of its parts OPEN_TASKS holds."""
    return model.waiting(blockers.get(task["number"]), [bool(blockers.get(number)) for number in model.parts(task["body"]) if number in open_tasks])


def members(me, listed):
    return [agent["name"] for agent in listed if agent.get("workspace_id") == me.get("workspace_id") and agent is not me
            and model.role_of(agent.get("name")) == model.Role.WORKER]


def watching(me, listed):
    """A worker always watches, a manager while a worker lives in its workspace."""
    kind = model.role_of(me.get("name"))
    return kind == model.Role.WORKER or kind == model.Role.MANAGER and any(model.role_of(name) == model.Role.WORKER for name in members(me, listed))


def crowding(me, listed):
    return [agent["name"] for agent in listed if agent.get("workspace_id") == me.get("workspace_id") and model.role_of(agent.get("name")) == model.Role.MANAGER
            and model.project(agent["name"]) != model.project(me.get("name", ""))]


def manager_gone(me, listed):
    """Whether a worker has no live manager, or its `-next` successor, in its workspace."""
    return model.role_of(me.get("name")) == model.Role.WORKER and not any(
        model.role_of((agent.get("name") or "").removesuffix("-next")) == model.Role.MANAGER and agent.get("workspace_id") == me.get("workspace_id") for agent in listed)


def prompt_text(screen):
    """A blocked pane's prompt on one line, from the line above its first choice to its hint row's first phrase; None when the screen shows no choice."""
    lines = [line.strip() for line in screen.splitlines() if line.strip() and not set(line.strip()) <= set("─╌━ ")]
    choices = [at for at, line in enumerate(lines) if re.match(r"^\W*1\. ", line)]
    if not choices:
        return None
    hints = [at for at in range(choices[-1], min(len(lines), choices[-1] + 14)) if re.match(r"^(Esc|Enter)\b", lines[at])]
    shown = lines[max(0, choices[-1] - 2):hints[0] if hints else choices[-1] + 7] + ([re.split(r"\s·\s", lines[hints[0]])[0]] if hints else [])
    # a countdown changes at every poll, so it is no part of the line
    return re.sub(r"(?<=\bin )\d{1,2}:\d\d\b", "…", " | ".join(shown))


def goal_line(task, state):
    return model.line(f"#{task['number']} {GOAL_STATES[state]} ({task['url']}):", title=task["title"])


def newest_decisions(groups, limit):
    """A line for each of the LIMIT newest decisions that bind the tasks of GROUPS, each a {number: its root's tree}: first those on a task of the first group, then of
    the second, then what binds each group from its parents, since newer decisions elsewhere would crowd the answer out."""
    bound = [{found["ref"]: found for number, tasks in trees.items() for found in model.binding(number, tasks)} for trees in groups]
    rank = lambda found: next(at for at, holds in enumerate([*(found["task"] in trees for trees in groups[:2]), *(found["ref"] in refs for refs in bound)]) if holds)
    live = {ref: found for refs in bound for ref, found in refs.items()}.values()
    return [f"- #{found['task']} {found['decider'] or 'its holder'}: {model.quote(found['decision'], 300)} ({found['url']})"
            for found in sorted(live, key=lambda found: (-rank(found), found["created"], found["index"]), reverse=True)[:limit]]


def goals(held, open_tasks, blockers):
    return [(task, "asks" if model.status(task).asking else "waits" if waiting(task, open_tasks, blockers) else "open") for task in held]


def change_line(seen, task, me, now, batch_seconds):
    """The `changed` line for TASK's new records by others than ME, at once unless all are of policy's BATCHED kinds and the first waited under BATCH_SECONDS; a first sight shows nothing."""
    found = task["comments"]
    last = model.comment_number(found[-1]["url"])
    kept = seen.setdefault(task["number"], {"cursor": last, "since": None})
    new = [record for record in found if model.comment_number(record["url"]) > kept["cursor"] and not model.same_name(record["author"], me)]
    if not new:
        kept["cursor"] = last
        return None
    kept["since"] = now if kept["since"] is None else kept["since"]
    if all(record["kind"] in policy.BATCHED for record in new) and now - kept["since"] < batch_seconds:
        return None
    cursor = kept["cursor"]
    kept.update(cursor=last, since=None)
    named = ", ".join(f"comment-{model.comment_number(record['url'])}" for record in new)
    said = [f"comment-{model.comment_number(record['url'])} {record['kind']} by {model.quote(record['author'], 40)}: {model.quote(record['line'])}" for record in new]
    return "; ".join([f"changed #{task['number']} ({named}): read only these by `use-board.py read {task['number']} --since {cursor}`, {CHECK}", *said])


def parent_lines(seen, held, open_tasks, me):
    """A `changed` line per open ancestor of the tasks HELD that ME does not hold, naming its new decisions by others, which bind HELD; SEEN keeps the last record read of
    each, also while ME holds no part of it, so only the very first sight shows nothing. Its other records bind no part, so they stay quiet."""
    below = {}
    for task in held:
        for number in model.chain(task["number"], open_tasks)[1:]:
            if not holds(open_tasks[number], me):
                below.setdefault(number, []).append(f"#{task['number']}")
    lines = []
    for number, parts in below.items():
        found = open_tasks[number]["comments"]
        last = model.comment_number(found[-1]["url"]) if found else 0
        cursor, seen[number] = seen.get(number, last), last
        new = [record for record in found if model.comment_number(record["url"]) > cursor and record["kind"] == "decision" and not model.same_name(record["author"], me)]
        if new:
            said = [f"comment-{model.comment_number(record['url'])} by {model.quote(record['author'], 40)}: {model.quote(record['line'])}"
                    + (f", supersedes {'comment-{1} of #{0}'.format(*model.stored(old))}" if (old := record["fields"].get("supersedes")) else "") for record in new]
            lines.append("; ".join([f"changed #{number} ({', '.join(f'comment-{model.comment_number(record["url"])}' for record in new)}), a parent of your {' '.join(parts)}: "
                                    f"a decision there binds you too: read it by `use-board.py read {number} --since {cursor}`, then go on, change course or stop as it says", *said]))
    return lines


def covered_files(task):
    return {name.strip() for text in COVERED.findall(task["body"]) for name in text.split(",") if name.strip()}


def rebalance_lines(team, found, open_tasks, blockers, led):
    """`rebalance` lines for the manager's tasks FOUND: a worker with a queue of waiting tasks, and the task most others wait on, once each, kept in LED."""
    parked = {number for number, task in open_tasks.items() if model.status(task).parked}
    # a parked task joins no queue, and a wait on it is none a rebalance can move
    waits = {task["number"]: [blocker for blocker in blockers.get(task["number"], []) if blocker not in parked] for task in found if task["number"] not in parked}
    lines = []
    for name in team:
        queue = [number for number, task in open_tasks.items() if holds(task, name) and waits.get(number)]
        if len(queue) >= policy.QUEUE:
            # the cap and not how many live, since a line comes again when its words change
            lines.append(f"rebalance {name} holds {' '.join(f'#{number}' for number in queue)}, each waiting on a task; the cap is {policy.LIVE_WORKERS} live workers: act as upkeep.md says")
    behind = {}
    for number, those in waits.items():
        for blocker in those:
            behind.setdefault(blocker, []).append(number)
    most = max(behind, key=lambda blocker: (len(behind[blocker]), blocker in led, -blocker), default=None)
    if most and most not in led and len(behind[most]) > policy.QUEUE:
        led.add(most)
        lines.append(f"rebalance #{most} holds back {' '.join(f'#{number}' for number in sorted(behind[most]))}, the most of any task: ask whether each needs all of it, or a part that can land first, as upkeep.md says")
    return lines


def code_files(names):
    """The code files among NAMES, paths or parts of a `covers:`, but for fixtures, which follow the code they replay."""
    return {path for name in names if CODE_FILE.search(path := name.partition("#")[0]) and "fixtures" not in path.split("/")}


def task_files(task):
    """The code files the criteria of TASK cover."""
    return code_files(part for detail in COVERS.finditer(task["body"]) for part in covered_parts(detail[0]))


def works_on(entry, open_tasks):
    """The tasks the change ENTRY is for: those it cites, without one that holds another of them among its parts at any depth."""
    def below(number):
        found, left = set(), [number]
        while left:
            parts = set(model.parts(open_tasks[at]["body"])) - found if (at := left.pop()) in open_tasks else set()
            found |= parts
            left += parts
        return found
    named = cited(entry)
    return {number for number in named if not below(number) & named - {number}}


def fold_lines(team, found, open_tasks, unlanded, changed, folded):
    """A `rebalance` line per set of changes no judge gave a verdict on, of UNLANDED, and tasks not begun that one worker of TEAM has on the same code file, the tasks of the manager's FOUND alone. A task begun shows its files by its
    change. FOLDED keeps the pairs named, a change under the task it is for, so a set prints again only with a new pair."""
    lines, works = [], {f"change {entry['number']}": {f"#{number}" for number in works_on(entry, open_tasks)} for entry in unlanded}

    def ways(one, other):  # the names a pair is kept by: each task of the one with each of the other, else their own
        tasks = [works.get(item) or {item} for item in (one, other)]
        return {frozenset((this, that)) for this in tasks[0] for that in tasks[1] if this != that} if tasks[0] != tasks[1] else {frozenset((one, other))}
    for name in team:
        files = {f"change {entry['number']}": entry["files"] for entry in unlanded if not entry["verdicts"] and model.owns(name, entry["headRefName"])}
        files |= {f"#{task['number']}": task_files(task) for task in found if holds(task, name) and not begun(task, changed) and not model.status(task).parked
                  and not any(part in open_tasks for part in model.parts(task["body"]))}
        sets = {}
        for file in sorted(set().union(*files.values())):
            sets.setdefault(tuple(item for item in files if file in files[item]), []).append(file)
        for items in sorted(sets, key=len, reverse=True):
            pairs = [ways(one, other) for at, one in enumerate(items) for other in items[at + 1:]]
            if any(not pair & folded for pair in pairs):
                folded |= set().union(*pairs)
                lines.append(f"rebalance {name} has {', '.join(items)} on {', '.join(sets[items])}, none with a verdict: they could be one change unless a judge is at work, as upkeep.md says")
    return lines


def file_owners(files, open_tasks, unlanded):
    """At most one line: the open tasks that cover one of FILES or whose change of UNLANDED holds one, so that a small ask goes there; not a task with an open part, nor one whose change has a verdict."""
    named, shared = [], set()
    for number, task in open_tasks.items():
        its_changes = [entry for entry in unlanded if number in cited(entry)]
        its = files & task_files(task).union(*(entry["files"] for entry in its_changes))
        if its and not any(entry["verdicts"] for entry in its_changes) and not any(part in open_tasks for part in model.parts(task["body"])):
            named.append(f"#{number} ({', '.join(model.status(task).holders or ()) or 'held by nobody'})")
            shared |= its
    return [f"{', '.join(named)} already on {', '.join(sorted(shared))}: a small ask goes there by `decide`, and this task is then resolved `--not-planned`"] if named else []


def tier_refusals(said, last, test):
    """Why SAID, `<tier>: <reason>`, cannot be a task's tier after LAST, the one recorded before or None; TEST is the question the reason answers."""
    tier, _, reason = said.partition(":")
    tiers = list(policy.TIERS)
    if tier not in tiers or len(reason.split()) < policy.SENTENCE_MIN_WORDS:
        return [f"`--tier` is `<tier>: <reason>`, the tier one of {', '.join(tiers)} and the reason at least {policy.SENTENCE_MIN_WORDS} words that answer the test: {test}"]
    if tier in policy.CLEAR_TIERS and not re.search(r"[\w-]{2}\.\w|\w/\w", reason):
        return [f"`--tier {tier}` is for a task whose files and check you can name, so its reason names them; when you cannot, the test gives a harder tier: {test}"]
    if last and tiers.index(last.partition(":")[0]) - tiers.index(tier) > 1:
        return [f"the task's tier is {last.partition(':')[0]}, and work that proves harder moves up one tier at a time"]
    return []


def share(spent):
    """What percent of the seconds SPENT, `{state: seconds}`, each state took."""
    return {state: round(100 * part / (sum(spent.values()) or 1)) for state, part in spent.items()}


STATES = ("work", "redo", "in line", "running", "idle")  # where a team's second goes, each counted once
NAMED = ("redo", "in line")  # the losses a look names: in the replay of task 1905 each came before an ask of the owner, running and idle before none


def redone(entries, names, now):
    """{name: the spans in which it did a change again} for NAMES: from each `fix` on a change of ENTRIES its branch owns to the next verdict on it, else to its merge or its closing, else, while it is open, to NOW."""
    found = {name: [] for name in names}
    for entry in entries:
        kept = [one for one in entry["verdicts"] if one.get("at")]
        last = entry.get("mergedAt") or entry.get("closedAt")
        ends = [parse_time(one["at"]).timestamp() for one in kept] + [parse_time(last).timestamp() if last else now]
        for name in (name for name in names if model.owns(name, entry["headRefName"])):
            found[name] += [(ends[at], ends[at + 1]) for at, one in enumerate(kept) if one["verdict"] == model.Verdict.FIX]
    return found


def losses(spent, logged, repository):
    """Where a team's seconds went, {state of STATES: seconds}, each worker second of SPENT, {name: seconds by `agent.spent` state}, once: a wait on its own run is `in line` for as long as the
    turns and places of REPOSITORY in LOGGED, the turns log's lines of the same hours, waited for the machine, and `running` beyond that; a line marked `inside` ran within a turn's line,
    so only its wait counts. With `top`, the (command, seconds) of that repository's run that
    took most, and `others`, the percent of the logged run seconds other repositories took."""
    total = {state: sum(each.get(state, 0.0) for each in spent.values()) for state in ("worked", "redo", "waited", "idle")}
    own = [row for row in logged if row.get("repository") == repository]
    in_line = min(total["waited"], sum(row["waited"] for row in own))
    ran = {}
    for row in own:
        ran[row["command"]] = ran.get(row["command"], 0.0) + row["ran"] * (not row.get("inside"))
    machine = sum(row["ran"] for row in logged if not row.get("inside"))
    return {"work": total["worked"], "redo": total["redo"], "in line": in_line, "running": total["waited"] - in_line, "idle": total["idle"],
            "top": max(ran.items(), key=lambda item: item[1], default=None), "others": round(100 * (machine - sum(ran.values())) / machine) if machine else 0}


def lost(logged, repository):
    """The runs of REPOSITORY in LOGGED, the turns log's lines, that failed, oldest first, each (day, cause, seconds, command). The cause is `limit` where the turn stopped the run, it left
    with 124 as `timeout` does, or a later run of the same command with the same arguments on the same tree passed, so nothing but the hour was wrong: its seconds are those it ran and those
    its next run on that tree waited. Any other failure is `fault`, with the seconds it ran. A run that gave way to another is no failure. A line from before the log kept an exit counts
    only where stopped, and one with no tree is no repeat of another."""
    own, found = [row for row in logged if row.get("repository") == repository], []
    for at, row in enumerate(own):
        if not (row.get("stopped") or row.get("exit")) or row.get("gave"):
            continue
        again = [later for later in own[at + 1:] if row.get("tree") and (later.get("args"), later.get("tree")) == (row.get("args"), row["tree"])]  # the hash is of the whole command, its program too
        false = row.get("stopped") or row.get("exit") == 124 or any(later.get("exit") == 0 for later in again)
        found.append((row["at"][:10], "limit" if false else "fault", row["ran"] + (again[0]["waited"] if false and again else 0.0), row["command"]))
    return found


def lost_lines(found):
    """A line a day for FOUND, what `lost` gave: the hours and the runs of each cause."""
    days = {}
    for day, cause, seconds, _command in found:
        runs = days.setdefault(day, {}).setdefault(cause, [0.0, 0])
        runs[0], runs[1] = runs[0] + seconds, runs[1] + 1
    return [f"lost {day}: " + ", ".join(f"{cause} {causes[cause][0] / 3600:.1f} hours in {causes[cause][1]} run{'s' * (causes[cause][1] != 1)}" for cause in ("limit", "fault") if cause in causes)
            for day, causes in sorted(days.items())]


def losses_text(found):
    whole = sum(found[state] for state in STATES)
    top = f"; its run that took most: `{found['top'][0]}`, {found['top'][1] / 3600:.1f} hours" if found["top"] else ""
    return ", ".join(f"{state} {round(100 * found[state] / (whole or 1))}%" for state in STATES) + f" of {whole / 3600:.1f} hours{top}"


def upkeep_lines(found, machine, named):
    """At most one `upkeep` line for FOUND, the `losses` of a team's last hours: its largest loss, when that is one of NAMED and took `policy.LOOK`'s share of a team of its hours or more. NAMED
    keeps the share each loss was named at, so it comes again only that much higher; MACHINE is what the machine reads now."""
    whole, hours = sum(found[state] for state in STATES), policy.LOOK["hours"]
    loss = max(STATES[1:], key=found.get)
    percent = 100 * found[loss] / (whole or 1)
    if whole < policy.LOOK["team"] * 3600 or loss not in NAMED or percent < max(policy.LOOK["share"], named.get(loss, -policy.LOOK["grown"]) + policy.LOOK["grown"]):
        return []
    named[loss] = percent
    others = f"; other repositories ran {found['others']}% of the machine's hours, so order only your own runs" if loss == "in line" and found["others"] > 50 else ""
    return [f"upkeep {loss} took {percent:.0f}% of the team's last {hours} hours: {losses_text(found)}; {machine}{others}; mend that loss as upkeep.md says, "
            f"then read `use-session.py hours {hours}` a look later"]


def join_lines(found, open_tasks, now, joined):
    """At most one `upkeep` line: once `policy.JOIN` tasks of the manager's FOUND that no line named before were filed within the last hour, each group of open tasks with no open part that
    cover a same file, of any kind but a fixture, which follows its code, with the files two of them cover; a path is matched whole, so a folder joins no file under it; a batch that shares none prints nothing. JOINED keeps the tasks a line counted, so one more prints nothing."""
    fresh = {task["number"] for task in found if task["number"] not in joined and now - parse_time(task["createdAt"]).timestamp() <= 3600}
    if len(fresh) < policy.JOIN:
        return []
    files = {task["number"]: {path for detail in COVERS.finditer(task["body"]) for part in covered_parts(detail[0]) if "fixtures" not in (path := part.partition("#")[0]).split("/")}
             for task in found if not model.status(task).parked and not any(part in open_tasks for part in model.parts(task["body"]))}
    groups = []  # tasks joined through any file they share, so a task on two files joins both of their groups
    for number, names in sorted(files.items()):
        near = [group for group in groups if group[1] & names]
        groups = [group for group in groups if group not in near] + [({number}.union(*(group[0] for group in near)), names.union(*(group[1] for group in near)))]
    shared = [(sorted(numbers), sorted(name for name in names if sum(name in files[number] for number in numbers) > 1)) for numbers, names in groups if len(numbers) > 1 and numbers & fresh]
    if not shared:
        return []
    joined |= fresh
    shown = "; ".join(f"{' '.join(f'#{number}' for number in numbers)} on {', '.join(names[:SHOWN_WAITS])}{f' and {len(names) - SHOWN_WAITS} more' * (len(names) > SHOWN_WAITS)}" for numbers, names in sorted(shared))
    return [f"upkeep {len(fresh)} tasks were filed within the hour, and these cover the same files: {shown}; join each group into one stream as upkeep.md says, unless a bar the owner set keeps them apart"]


def is_work(record):
    """Whether RECORD shows its author at work on the task: a report or question, but for the report that it was filed and a midway look, which may name a task not begun."""
    return record["kind"] in ("report", "question") and not model.first_line(record).startswith(("task filed", model.MIDWAY))


def begun(task, changed):
    """Whether TASK shows a start: a change in CHANGED cites it, or a holder's record on it `is_work`."""
    return task["number"] in changed or any(holds(task, record["author"]) and is_work(record) for record in task["comments"])


@dataclasses.dataclass
class Memory:
    """What one heartbeat keeps between its polls, so a line comes again only for news: a manager's `readings` of each run's CPU, the report urls `fed`, the workers and tasks `uneven` last named
    and those `ordered` named, the tasks that `led` in waits, the pairs `folded` named, each worker and task a commit showed `committed`, the share each loss was `named` at and the filed tasks a line `joined`; a worker's tasks seen waiting, what each last showed, the last record read of each parent, whether a read is the first and when it was `told` to look midway."""
    readings: dict = dataclasses.field(default_factory=dict)
    fed: set = dataclasses.field(default_factory=set)
    uneven: tuple = (None, None)
    ordered: dict = dataclasses.field(default_factory=dict)
    led: set = dataclasses.field(default_factory=set)
    folded: set = dataclasses.field(default_factory=set)
    committed: set = dataclasses.field(default_factory=set)
    named: dict = dataclasses.field(default_factory=dict)
    joined: set = dataclasses.field(default_factory=set)
    waited: set = dataclasses.field(default_factory=set)
    read_of: dict = dataclasses.field(default_factory=dict)
    above: dict = dataclasses.field(default_factory=dict)
    first: bool = True
    told: float = 0.0


def uneven_line(team, found, open_tasks, blockers, changed, hours, committed, memory):
    """At most one `rebalance` line: a worker of TEAM that by HOURS, {name: its seconds by state}, mostly worked and holds tasks of FOUND it has not begun, and one that worked
    little and holds none; a task that changes a file of one the first has begun is left out, since it would wait on that. The line comes again only with other names, and the last pair stays while it fits.
    COMMITTED gives the tasks a worker's unlanded commits cite, a start too; it reads git, so it is asked only of the worker a line is about to name."""
    started = lambda task, name: begun(task, changed) or (name, task["number"]) in memory.committed
    waiting_for = {}
    for task in sorted(found, key=lambda task: task["number"]):
        status = model.status(task)
        if not (status.asking or waiting(task, open_tasks, blockers) or any(part in open_tasks for part in model.parts(task["body"]))):
            for name in set(status.holders or ()) & set(team):
                if not started(task, name):
                    waiting_for.setdefault(name, []).append(task["number"])
    movable = {name: free for name, numbers in waiting_for.items() if (free := [number for number in numbers if not any(
        holds(task, name) and started(task, name) and covered_files(open_tasks[number]) & covered_files(task) for task in open_tasks.values())])}
    # a session younger than half the span tells little
    worked = {name: share(spent)["worked"] for name, spent in hours.items() if name in team and sum(spent.values()) >= policy.UNEVEN["hours"] * 1800}
    busy = [name for name in movable if worked.get(name, 0) >= policy.UNEVEN["busy"]]
    spare = [name for name, percent in worked.items() if name not in waiting_for and percent <= policy.UNEVEN["spare"]]
    if not (busy and spare):
        return []
    last = memory.uneven
    full = last[0] if last[0] in busy else max(busy, key=lambda name: (len(movable[name]), worked[name]))
    free = last[1] if last[1] in spare else min(spare, key=worked.get)
    if (names := (full, free, *movable[full])) == last:
        return []
    if new := {(full, number) for number in committed(full)} - memory.committed:
        memory.committed |= new
        return uneven_line(team, found, open_tasks, blockers, changed, hours, committed, memory)
    memory.uneven = names
    tier = lambda number: (model.tier(open_tasks[number]) or "").partition(":")[0]
    return [f"rebalance {full} worked {worked[full]}% of the last {policy.UNEVEN['hours']} hours and shows no start on {', '.join(f'#{number}' + f' at {tier(number)}' * bool(tier(number)) for number in movable[full])}, while {free} worked {worked[free]}% and holds nothing "
            f"it could begin now; ask {full} which it has not begun, and decide what moves to {free}, as upkeep.md says"]


def order_lines(team, found, open_tasks, blockers, ordered):
    """An `order` line per task of the manager's FOUND that others wait on and that can run, while the worker of TEAM who holds it is on one that only some of
    them wait on, or, when nobody holds it, while some worker is; a task that waits on both counts for neither. A part takes its parents' holder and the tasks that wait on them. A line comes again only for one more
    waiting task. The manager or owner who gave the task to its holder after the one that worker is on settled the order; the manager decides."""
    waiters = {}
    for number, task in open_tasks.items():
        for blocker in blockers.get(number, []) if not model.status(task).parked else ():
            waiters.setdefault(blocker, set()).add(number)

    def holders(number):
        return next((values for one in model.chain(number, open_tasks) if (values := model.status(open_tasks[one]).holders)), ())

    def given(number):
        """Whether the manager or owner gave the task to who holds it now, on it or a parent, and when last; else when a worker did, since its own record, such as one on a part it files, moves no gift."""
        gifts, now = [], set(holders(number))
        for one in model.chain(number, open_tasks):
            for record in reversed(open_tasks[one]["comments"]):
                names = record["fields"].get("holders")
                if names is not None and not names:  # released, so what came before gives it to nobody
                    break
                if now & set(names or ()):  # a `hold` writes no `by`, and an owner's word may be recorded by a worker
                    gifts.append((model.decider_role(record["fields"].get("by", record["author"])) != "worker", record["created"]))
        return max(gifts)

    def settled(number, ahead):
        gave, at = given(number)
        return gave and at > max(given(one)[1] for one in ahead)

    def behind(number):
        return set().union(*(waiters.get(one, ()) for one in model.chain(number, open_tasks)))
    leaves = [number for number, task in open_tasks.items() if not any(part in open_tasks for part in model.parts(task["body"]))]
    ready = [number for number in leaves if not waiting(task := open_tasks[number], open_tasks, blockers)
             and not (status := model.status(task)).asking and status.owner_since is None
             and not any(blockers.get(one) or model.status(open_tasks[one]).parked for one in model.chain(number, open_tasks)[1:])]
    on = {}  # the task each worker last worked on, by its records; one it asks about or that waits leaves it on none, not on the one before
    for name in team:
        written = [(record["created"], number) for number in leaves if name in holders(number) for record in open_tasks[number]["comments"]
                   if model.same_name(record["author"], name) and is_work(record)]
        if written and max(written)[1] in ready:
            on[name] = max(written)[1]
    lines = []
    for number in sorted({task["number"] for task in found} & set(ready)):
        held = holders(number)
        ahead = {name: one for name, one in on.items() if (name in held or not held) and behind(one) < behind(number)}
        alone = behind(number).difference(*map(behind, ahead.values()))
        if ahead and number not in on.values() and alone - ordered.setdefault(number, set()) and not (held and settled(number, ahead.values())):
            ordered[number] |= alone
            lines.append(f"order #{number}: {len(alone)} open task{'s wait' if len(alone) > 1 else ' waits'} on it ({' '.join(f'#{one}' for one in sorted(alone))}), and "
                         f"{'its worker' if held else 'nobody holds it, while'} {', '.join(f'{name} is on #{one}' for name, one in ahead.items())}, which none of them waits on; "
                         "decide whether it goes first, as the manager playbook's Order rule says")
    return lines


def manager_gaps(me, listed, data, live, clock, epoch, limits, memory=None):
    """A manager's gaps between DATA and its team LISTED and LIVE; with no MEMORY, for a single look, no run is stuck and no report is fed."""
    feeds, memory = memory is not None, memory or Memory()
    team, found, blockers = members(me, listed), data["found"], data["blockers"]
    open_tasks = {task["number"]: task for task in [*data["everything"], *found]}
    near = set(team) | set(live["labels"].get(me.get("workspace_id", ""), ()))
    # a sub-folder's task a root manager reads is held in that folder's manager's workspace, and a started worker names its tab before its agent is live
    far = near | {agent.get("name") for agent in listed} | {label for labels in live["labels"].values() for label in labels}
    lost = live.get("lost", {})  # `seats.lost`: a holder that is not live, which its leftover tab's label must not hide
    near, far = near - lost.keys(), far - lost.keys()
    lines = [f"shared workspace: {', '.join(crowd)} manage another project in your workspace; move to a workspace of your own: "
             f"`start` `{me['name']}-next` with `succeed {me['name']}`, as Succession says, which opens one"] if (crowd := crowding(me, listed)) else []
    lines += [lost[name] for name in sorted(lost) if lost[name] and any(holds(task, name) for task in found)]
    for task in found:
        status = model.status(task)
        if not waiting(task, open_tasks, blockers) and not status.parked and status.owner_since is None \
                and not any(holds(task, name) for name in (far if task["scope"] and not data["scoped"] else near) | {name for name, line in lost.items() if line} if name):
            lines.append(model.line(f"route #{task['number']} is held by no live worker: route it, or name by `depend` the open task it waits for, or close it as not planned;", title=task["title"]))
        if status.asking:
            ask = model.open_questions(task)[-1]["ask"]
            lines.append(f"answer #{task['number']}: its worker asks at {ask['url']}; answer by `decide` there with `--answers {ask['url']}`; the worker waits on it")
    lines += model.decision_gaps(found)
    lines += [f"unapproved #{pull['number']}: its record shows a merge with no approve verdict, so it was merged outside use-landing; ask the owner whether it stands, and if so run `use-landing.py accept {pull['number']} --owner-said <file>`"
              for pull in data["prs"] if pull.get("approved") is False]  # a hand-written record bypasses every gate, so the heartbeat names it
    by = {agent.get("name"): agent for agent in listed}
    for name in team:
        held = [task for task in data["everything"] if holds(task, name)]
        merged = [pull["number"] for pull in data["prs"] if model.owns(name, pull["headRefName"])]
        status = by[name].get("agent_status")
        choices = prompt_text(live["screens"][name]) if status == "blocked" and name in live["screens"] else None
        if choices:
            lines.append(f"blocked {name} (pane {by[name].get('pane_id')}): it waits at a tool-use prompt; tell the owner this screen, then answer by the manager's Triage row for a tool prompt once the owner says so: {choices}")
        elif merged and not held:  # a merged change is news only once its worker has nothing left to do
            lines.append(f"merged {' '.join(f'#{number}' for number in merged)} by {name}: it holds nothing open; close it and clean its worktree")
        elif status in ("idle", "done") and not live["background"].get(name) \
                and (not held or any(not waiting(task, open_tasks, blockers) and not model.status(task).asking for task in held)):
            lines.append(f"idle {name}: holds {' '.join(f'#{task['number']}' for task in held) or 'nothing open'}; give it its next step, answer what it waits on, or close it when it holds nothing open"
                         + (f"; the owner stopped it by Esc at {since}: carry out first what they typed there, then tell them in one line that it goes on, with its tasks, and that their word parks one" if (since := live.get("stopped", {}).get(name)) else ""))
    lines += rebalance_lines(team, found, open_tasks, blockers, memory.led)
    lines += fold_lines(team, found, open_tasks, data["unlanded"], data["changed"], memory.folded)
    lines += uneven_line(team, found, open_tasks, blockers, data["changed"], live.get("hours", {}), live.get("committed"), memory)
    lines += order_lines(team, found, open_tasks, blockers, memory.ordered)
    lines += join_lines(found, open_tasks, epoch, memory.joined)
    lines += upkeep_lines(live["losses"], live["machine"], memory.named) if live.get("losses") else []
    session_of = {agent.get("name"): (agent.get("agent_session") or {}).get("value") for agent in listed}
    for name in team:
        for pid, command, reading, criteria, age in live["runs"].get(session_of.get(name), []):
            last, since = memory.readings.get(pid, (None, clock))
            # never before the process began, since a new one may take the pid and the reading of one that ended
            memory.readings[pid] = (reading, max(since, clock - age) if last == reading else clock)
            if clock - memory.readings[pid][1] >= limits["stuck"]:
                lines.append(f"stuck {name}: pid {pid} (`{command}`) has used no CPU for {limits['stuck'] / 60:g} minutes; ask {name} what it waits on, "
                             f"and to stop it by TaskStop or `kill {pid}` and name the cause on its task if it hangs")
            if criteria and criteria[0] >= limits["slow"]:
                lines.append(f"slow {name}: `{criteria[1]}` has run over {limits['slow'] / 60:g} minutes; ask {name} whether its progress lines still move, "
                             f"and weigh a narrower run, such as `--since <sha>` or fewer criteria")
    for ticket in live["turns"]:
        if ticket["by"] in team and ticket["turn"] and epoch - ticket["turn"] >= limits["turn"]:
            lines.append(f"overlong {ticket['resource']}: {ticket['by']} holds the turn since {model.stamp(ticket['turn'])}, over {limits['turn'] / 60:g} minutes, with `{ticket['command']}`; "
                         f"ask {ticket['by']} whether it still moves, and to stop it by TaskStop if not, since the others in line wait on it")
    news = {}
    for task, comment in data.get("feed", []):
        if feeds and comment["url"] not in memory.fed and not model.same_name(comment["author"], me["name"]):  # what this manager posted itself is no news to it
            memory.fed.add(comment["url"])
            news.setdefault(task["number"], (task, []))[1].append(comment)
    tell = "push it to the owner by PushNotification" if live.get("push") else "tell the owner in your tab; send no push, since Remote Control is off in your session"
    step = "a step of a task still open: answer it if it asks something, and pass it on if it holds a result the owner asked for"
    return lines + [model.line(f"feed #{task['number']} has a report ({posted[-1]['url']}): {step if task['state'] == 'open' else tell};", title=task["title"],
                               report=" | ".join(model.shown(comment).strip().splitlines()[0] for comment in posted)) for task, posted in news.values()]


def taken_line(seen, task, me):
    """The line for TASK, which came to name the worker ME while it watched, unless ME wrote that record itself; the read it asks for shows the older records, so SEEN starts there."""
    kept = [record for record in task["comments"] if "holders" in record["fields"]][-1]
    seen[task["number"]] = {"cursor": model.comment_number(kept["url"]), "since": None}
    return None if model.same_name(kept["author"], me) else f"changed #{task['number']} (`holders` by comment-{model.comment_number(kept['url'])}): it now names you; read it by `use-board.py read {task['number']}`, {CHECK}"


def worker_gaps(me, data, clock, epoch, limits, memory):
    """What ended a wait of the worker ME, as the act it needs; at the first read of MEMORY a task held now is no news."""
    name, found, waited, read_of, above = me["name"], data["found"], memory.waited, memory.read_of, memory.above
    open_tasks = {task["number"]: task for task in found}
    held = [task for task in found if holds(task, name)]
    lines = []
    for number in set(read_of) - {task["number"] for task in held}:
        # the place read to is kept, so a task that comes back shows what others wrote meanwhile, and one now only a parent what binds from there
        above[number] = max(above.get(number, 0), read_of[number]["cursor"])
        if number in open_tasks and not read_of[number].get("left"):  # still open and no longer naming this worker; the latest record makes each drop its own line
            dropped = model.comment_number(open_tasks[number]["comments"][-1]["url"])
            lines.append(f"changed #{number} (`holders` by comment-{dropped}): it no longer names you; read it by `use-board.py read {number}`, {CHECK}")
        read_of[number]["left"] = True
    if not held:
        lines.append("holds nothing: no open task names you in its `holders`; read your task and name yourself by `hold`, or close yourself when your work is done")
    for task in held:
        lines += filter(None, [taken_line(read_of, task, name)] if not memory.first and task["number"] not in read_of else [])
        read_of.get(task["number"], {}).pop("left", None)
        lines += filter(None, [change_line(read_of, task, name, clock, limits["batch"])])
        if waiting(task, open_tasks, data["blockers"]):
            waited.add(task["number"])
        elif task["number"] in waited:
            waited.discard(task["number"])
            lines.append(f"start #{task['number']}: every task it waited on is closed")
    memory.first = False
    lines += parent_lines(above, held, open_tasks, name)
    waits = [(model.status(task).owner_since, task["number"]) for task in held]
    if held and all(since for since, _ in waits) and epoch - model.seconds(min(waits)[0]) >= limits["close_wait"]:
        lines.append(f"close {name}: #{min(waits)[1]} has waited on the owner since {min(waits)[0]} and every task you hold waits on the owner; "
                     "commit your work, post `REPORTED:` with where it stands and what the answer decides, then run `use-session.py close <your name>`, without `--remove-worktree`; "
                     "your manager starts a fresh worker once the owner answers")
    lines += [f"rebase {branch}: it conflicts with {base} in {', '.join(files)}" for branch, base, files in data["unfiled"]]
    return lines + [f"rebase #{pull['number']}: it conflicts with its base" for pull in data["prs"] if model.owns(name, pull["headRefName"]) and pull.get("conflicts")]


def held_since(task, name):
    """When the hold of TASK that names NAME today began, in seconds; None when NAME does not hold it."""
    since = None
    for _, fields, comment in model.records(task):
        if "holders" in fields:
            since = (since or comment["created"]) if name in fields["holders"] else None
    return since and model.seconds(since)


def midway_line(me, data, epoch, told, limits):
    """The line that asks the worker ME to look at its work midway: `midway` seconds after it took the oldest task it can work on, last recorded a look or was TOLD (an epoch);
    None before, and while the newest verdict on a change of its own approves, since only the merge is left. A task with no criterion of its own whose open parts all wait or sit with others waits on them."""
    name, open_tasks = me["name"], {task["number"]: task for task in data["found"]}

    def workable(task):
        if waiting(task, open_tasks, data["blockers"]) or model.status(task).asking:
            return False
        parts = [open_tasks[number] for number in model.parts(task["body"]) if number in open_tasks]
        return not parts or bool(model.criteria(task["body"])) or any((holds(part, name) or not any(model.holder_values(part)[-1:])) and workable(part) for part in parts)  # a part nobody holds is this worker's to start
    held = [task for task in data["found"] if holds(task, name) and workable(task)]
    if not held or any(model.owns(name, pull["headRefName"]) and pull.get("ready") for pull in data["prs"]):
        return None
    # read from every task, since a look on a task closed since still counts
    looks = [comment["created"] for comment in data["posted"] if comment["kind"] == "report" and model.same_name(comment["author"], name) and comment["line"].startswith(model.MIDWAY)]
    since = max(min(held_since(task, name) for task in held), told, *map(model.seconds, looks))
    if epoch - since < limits["midway"]:
        return None
    numbers = " ".join(f"#{task['number']}" for task in held)
    return (f"midway {numbers}: {limits['midway'] / 3600:g} hours without a look at the whole: read each one's Goal and binding decisions again by `use-board.py read`, weigh what you learned and what is left, "
            f"and record on the task it is about `comment <task> --reported \"{model.MIDWAY}<{model.GO_ON}, pivot, split or stop>; <why, and what comes next>\"`; "
            "report a wait that others share on the root task too, apart from the look; go on, or pivot or split inside the Goal, at once; a stop, or a pivot that changes the Goal or gives up a criterion, asks your manager by `--blocked` first, since the look alone stops nothing")


# --- the write gate

ANY, OWN = "any", "own"  # OWN: only on a change whose branch the writer's name owns
TEAM = {"manager": ANY, "worker": ANY, None: ANY}
# kind of record -> {role: where it may write it}; None is a session in no team, such as the owner's own
MAY = {"comment": TEAM,
       "decision": TEAM,
       "hold": TEAM,  # who holds a task, which `hold` sets with no decider named
       "owner decision": {"manager": ANY, "worker": ANY},  # the typed-words check, not the role, keeps it the owner's
       **{verb: TEAM for verb in ("file", "edit", "title", "resolve", "reopen", "depend")},
       "abandon": {"manager": ANY, "worker": OWN},
       "accept": {"manager": ANY},  # the typed-words check keeps the acceptance the owner's
       **{verb: {"worker": OWN, None: ANY} for verb in ("change", "merge")}}  # a manager never files or merges, a worker only its own branch, or merges one citing a task it holds
QUOTE = re.compile(r"^>(.*)$", re.M)


def write_kind(verb, fields):
    if "by" not in fields:
        return "hold" if "holders" in fields else verb
    return "owner decision" if fields["by"] == "owner" else "decision"


def flat(text):
    return " ".join(text.split())


def quotes(text):
    """The owner's words TEXT quotes, each run of `>` lines outside a code block one quote, so a quote repeated or taken from two prompts or answers is still the owner's."""
    prose = re.sub(r"^(`{3,}|~{3,}).*?^\1", "", text, flags=re.M | re.S)
    return [quote for run in re.findall(r"(?:^>.*(?:\n|$))+", prose, re.M) if (quote := flat("\n".join(QUOTE.findall(run))))]


def quoted(words):
    """The `>` lines that quote WORDS, an empty line between two parts kept empty, so `quotes` reads each part as one the owner said by itself."""
    return "".join((f"> {line}".rstrip() if line.strip() else "") + "\n" for line in words.strip().splitlines())


def all_typed(said, typed):
    """Whether each quote of SAID stands in one of the prompts and answers TYPED."""
    return all(any(quote in flat(prompt) for prompt in typed) for quote in said)


def write_refusals(verb, number, fields, writer):
    """Why WRITER, a `model.Writer`, may not do VERB (a board write verb, or `abandon`, `accept`, `change` or `merge`) on task or change NUMBER, whose record FIELDS holds
    (for a comment its `text` and fields, for an accept the owner's words as `text`, for a landing verb the change, with `held`, the open tasks WRITER holds, for a merge); empty when it may."""
    found = []
    what = write_kind(verb, fields)
    role = writer.role and str(writer.role)
    where = MAY[what].get(role)
    if where is None or where == OWN and not model.owns(writer.name, fields.get("headRefName", "")) and not (fields.get("held") and cited(fields) & set(fields["held"])):
        allowed = ", ".join(f"{name or 'a session in no team'}{' on its own branch' * (at == OWN)}" for name, at in MAY[what].items())
        place = f"change {number}" if verb in ("abandon", "accept", "merge") else f"branch {fields['headRefName']}" if verb == "change" else f"#{number}" if number else "the board"
        found.append(f"{writer.name or 'this session'} ({role or 'in no team'}) may not write {'an' if what[0] in 'aeiou' else 'a'} {what} on {place}: only {allowed} may")
    if what == "decision" and fields["by"] != writer.name:
        found.append(f"a decision is its writer's own, by {writer.name}, never by {fields['by']}")
    if "typed_in" in fields and what != "owner decision":
        found.append(f"only a decision by the owner names the session their words were typed in, never {'an' if what[0] in 'aeiou' else 'a'} {what}")
    if what in ("owner decision", "accept"):
        said = quotes(fields.get("text", ""))
        wordless = ("; an act of the owner that leaves no typed words, such as a login by `! <command>`, closes no question: ask for such an act by a message, and close this one by words the owner types"
                    if "answers" in fields else "")
        if not said:
            found.append(f"{'an acceptance' if what == 'accept' else 'a decision by the owner'} quotes the owner's words as its `>` lines: pass them by `--owner-said <file>`{wordless}")
        elif not all_typed(said, writer.typed):
            found.append(f"the `>` lines are no words the owner typed or picked in {'the session ' + fields['typed_in'] + ', where only a manager or a worker counts' if 'typed_in' in fields else 'this session'}; quote the owner's prompt as they typed it, with no `>` of your own, "
                         f"or the answer they picked{'' if 'typed_in' in fields or what == 'accept' else ', and name the session they typed it in by `--typed-in <its name or id>` of `use-board.py decide`, the one call that takes it, when that is another'}; "
                         "a row marked as sent by another session, a subagent, a hook, a notification, a coordinator or a channel never counts, nor does a kick-off prompt" + wordless)
    return found


# --- the approval carry of a change, a record of the landing with its `verdicts`, each {sha, verdict, forks, text}

# a task number holds at most 18 digits, since `int` refuses a very long one
CITES = re.compile(r"\((?:#|task )(\d{1,18})\)")
SUBJECT_CITES = re.compile(r"(?:#|\btask )(\d{1,18})\b")  # a commit's subject may cite several, as in `(#504, #513)`
TASK_URL = re.compile(r"refs/teamwork-blackboard/(?:[^\s#);,]*/)?(\d{1,18})\b")


def cited(entry):
    """The task numbers the change ENTRY cites: those of `(#<n>)` or `(task <n>)` in its title, else that of the first task url in its body."""
    return {int(number) for number in CITES.findall(entry["title"]) or TASK_URL.findall(entry["body"])[:1]}


def text_number(entry):
    """The number of ENTRY's text now, 1 for the one it was filed with."""
    return len(entry.get("texts", [])) + 1


def approved(entry, sha):
    """Whether the newest verdict ENTRY keeps at SHA is `approve`, given on the text ENTRY has now, since the merge writes that text into its commit."""
    said = [(kept["verdict"], kept.get("text", 1)) for kept in entry.get("verdicts", []) if kept["sha"] == sha]
    return said[-1:] == [(model.Verdict.APPROVE, text_number(entry))]


def sent_back_after(entry, sha):
    """The head of a `fix` ENTRY keeps after its newest verdict at SHA, an approved head; None for none."""
    word = [one for one in entry["verdicts"] if one["sha"] == sha or one["verdict"] == model.Verdict.FIX][-1]
    return word["sha"] if word["verdict"] == model.Verdict.FIX else None


# --- the time estimate, from the hours of past tasks, so no session adds durations in its head

MIN_GROUP = 5  # past tasks sharing a label below which every past task is the sample
DRAWS = 1000
LEVELS = (0.1, 0.9)
MIN_COST = 0.05  # hours under which a restart was an immediate handoff, which would make the median 0


def parse_time(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def durations(tasks):
    """One row per closed task with no parts, oldest end first, its hours from its change's first commit, else its creation, to its close."""
    rows = [{"number": task["number"], "labels": task["labels"], "criteria": sum(groups[1] in ("check", "score") for groups in model.criteria(task["body"])), "end": task["closedAt"],
             "hours": (parse_time(task["closedAt"]) - parse_time(task.get("changeStart") or task["createdAt"])).total_seconds() / 3600}
            for task in tasks if task.get("closedAt") and not model.parts(task["body"])]
    return sorted(rows, key=lambda row: row["end"])


def bounds(values, levels=LEVELS):
    ordered = sorted(values)

    def at(level):
        position = (len(ordered) - 1) * level
        low = int(position)
        return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (position - low)
    return at(levels[0]), at(levels[1])


def group(history, labels):
    """(hours of past tasks with the same first label, else of every past task when fewer than MIN_GROUP share it, whether it fell back)."""
    key = lambda names: (sorted(name for name in names if name.startswith("scope:")) or sorted(names) or [""])[0]
    same = [row["hours"] for row in history if key(row["labels"]) == key(labels)]
    return (same, False) if len(same) >= MIN_GROUP else ([row["hours"] for row in history], True)


def total_range(groups, seed=0):
    """The LEVELS bounds of the sums of one random past duration per task, a bootstrap, never a sum of the bounds."""
    generator = random.Random(seed)
    return bounds([sum(generator.choice(hours) for hours in groups) for _ in range(DRAWS)])


def restart_hours(sessions):
    """The median hours between a session and the next of its name, by SESSIONS, for each name its (first, last) times; None when no restart took longer than MIN_COST."""
    gaps = [(later[0] - earlier[1]).total_seconds() / 3600 for one in map(sorted, sessions) for earlier, later in zip(one, one[1:])]
    return statistics.median(hours) if (hours := [gap for gap in gaps if gap > MIN_COST]) else None


# --- the worker prompt's steering lines

URL = re.compile(r"\S+://\S+")


def steering_rows(table):
    """Each row of the steering TABLE's text as a dict of its columns, in file order."""
    found = []
    for line in table.splitlines():
        columns = [column.strip() for column in line.strip().strip("|").split(" | ")]
        if line.startswith("|") and len(columns) == 4 and columns[0] not in ("key", "---"):
            found.append(dict(zip(("key", "with", "case", "line"), columns)))
    return found


def steering(table, keys):
    """The lines of KEYS in the steering TABLE's text joined by a space, or a ValueError naming the fix."""
    by_key = {row["key"]: row for row in steering_rows(table)}
    unknown = [key for key in keys if key not in by_key]
    if unknown:
        raise ValueError(f"no steering key {', '.join(unknown)}: the keys are {', '.join(by_key)}")
    keys = list(dict.fromkeys(keys))
    alone = [key for key in keys if by_key[key]["with"] == "alone"]
    if alone and len(keys) > 1:
        raise ValueError(f"{alone[0]} takes its line alone: drop the other keys")
    text = " ".join(by_key[key]["line"] for key in keys)
    if (words := len(URL.sub("", text).split())) > policy.STEERING_WORDS:
        raise ValueError(f"these lines hold {words} words, over the cap of {policy.STEERING_WORDS}: drop a key")
    return text


# --- the criteria form: a `[check]` is one scenario, `` `<command>` prints `PASS`; on base `FAIL` ``, and the lint every body write and `run-criteria.py lint` apply

# a `[check]`'s details open with its command in a code span, then the one scenario form
SCENARIO = re.compile(r"(`+)\s?(.+?)\s?(?<!`)\1(?!`)\s+prints\s+`?PASS`?\s*[;,]\s*on base\s+`?FAIL`?(?![\w-])", re.S)
PATH_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?Path(?:\*\*)?:(?:\*\*)?[ \t]*(.*)$", re.M | re.I)
RELATION = re.compile(r"^\s*(?:caller|before|after|meets)\s*:\s*(\S.*?)\s*$", re.I)
# a value saying there is no such party names none, unless a party follows `but` or `except`
NOBODY = re.compile(r"^(?:none|no one|nobody|nothing|no\s|n/a|unknown|tbd|-|<[^>]*>)(?!.*\b(?:but|except)\b)", re.I)
PLACEHOLDER = re.compile(r"<[A-Za-z][\w .-]*>")
SINGLE_QUOTED = re.compile(r"'[^']*'")
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")
# `claude -p` or `--print` starts a live session, behind whatever wrapper or brace runs it
SESSION = re.compile(r"(?<![\w\"'.-])claude(?![\w-])[^|;&\n]*?\s(?:-p|--print)\b")
WATCHES = re.compile(r"\bwatches:\s*([^;`]*?)(?=\s+(?:on base|prints)(?=\s)|;|\.(?:\s|$)|$)")
PAID = re.compile(r"\bpaid:\s*(\S*)")
SLOT = re.compile(r"\bslot:\s*(`+)\s?(.+?)\s?(?<!`)\1(?!`)")
# a line a project's tool prints when it could not judge, such as a scarce resource held by someone else
UNCLEAR = "UNCLEAR:"
CODE_FILE = re.compile(r"\.(?:py|js|cjs|tsx?|sh)$")
COVERS = re.compile(r"\bcovers:\s*((?:`[^`]+`\s*,?\s*)+)")
# programs that only read or reshape text, so a check made of them alone runs nothing of the system it judges
SCANS = {"grep", "egrep", "fgrep", "rg", "awk", "sed", "cat", "head", "tail", "wc", "sort", "uniq", "cut", "tr", "test", "[", "diff", "cmp", "jq", "echo", "printf", "true", "false"}
WRAPPERS = {"env", "command", "exec", "nice", "nohup", "time", "timeout", "xargs"}
# programs that write nothing until their input ends, so the program before them finishes its writes
ABSORBERS = {"tail", "sort", "wc"}
LEADERS = {"!", "if", "then", "elif", "else", "while", "until", "do", "done", "fi", "{", "}"}  # words of a stage that run nothing
# a program by a path outside these is the project's own, whatever its name
SYSTEM_FOLDERS = ("/bin/", "/usr/", "/opt/")
# a write posts a body with these, since a missing one only costs a fuller judge round later
WARNINGS = {"no covers", "no failure path"}
FIX = {
    "unknown heading": "name it `## Goal` or `## Definition of done`, or fold its text into one, since every other section is dropped unread",
    "loose criterion": "move it under `## Definition of done`, since a criterion elsewhere is never run",
    "indented criterion": "start the criterion at the line's start, since an indented one is never read",
    "unread list item": "start the item with `N.` or `-`, since a `+` or `N)` item is never read",
    "continuation line": "join the line to its criterion's or make it a criterion, since a criterion is read from its own line only",
    "unclosed fence": "close the fence, since every line after an open one is read as its example",
    "malformed part": "write a part as `N. [task] #n <title>`",
    "no criterion": "write a criterion or a `N. [task] #n <title>` part under `## Definition of done`",
    "no Definition of done": "put the criteria under a `## Definition of done` heading, the only one read",
    "no path in the Goal": "add to the Goal one line `Path: caller: <caller>; before: <step before>; after: <step after>; meets: <who sees the result>`, as **scope the path** of task-grammar.md says",
    "path names no flow": "write the `Path:` line as `label: party` items split by `;`, at least one of `caller:`, `before:`, `after:` or `meets:` naming a party, never `none` or a blank",
    "no kind": "open the criterion with `[check]` or `[score]`",
    "no name": "put a bold name after the kind: `[check] **<name>**: <details>`",
    "not a scenario": "write the check as `` `<command>` prints `PASS`; on base `FAIL`; <details> ``, its command in one code span first",
    "placeholder in the command": "write the command as run, with no `<word>` in it",
    "elided command": "write the whole command; `...` or `…` as a word outside quotes cannot run",
    "text scan": "run the system and judge its behaviour; a grep, `awk` or file read alone checks words, not what works",
    "early-exiting grep": "write the output to a file and grep it only when the program succeeds, `<run> > out && grep -q <text> out`, since `grep -q` exits at its first match and the program before it can die of a broken pipe after the check prints `PASS`",
    "no failure path": "print `FAIL` when it does not pass, `<command> 2>&1 | tail -1 | grep -x PASS || echo FAIL`, since a usage line or `ok` text on the base reads `wrong base`",
    "whole repository check": "run the fixture runners the change touches; no worker or judge runs the whole check",
    "live stage not replayable": "make the first pipe stage the only `claude -p` run and name the paths it reads outside backticks, as in watches: <path>..., so its transcript replays",
    "paid not a number": "write the most runs a sweep may make of the check as a number, `paid: 1`",
    "no sample": "name the sample with `sample:`",
    "no rubric": "name the rubric with `rubric:`",
    "no base measure": "score the base on the sample first, then state the number you measured after `base`",
    "no covers": "name the parts the criterion checks: `covers: `<path>`, `<folder>` or `<path>#<section>``, since a fix re-judges every criterion that names none",
    "too many criteria": "keep one criterion per outcome",
}


def command_of(detail):
    """The command of a `[check]`'s DETAIL written in the scenario form, else None."""
    found = SCENARIO.match(detail.strip())
    return found.group(2) if found else None


def check_verdict(status, out):
    """`unclear` when a line opens `UNCLEAR:`, since the project said it could not judge; else `pass` when a scenario exits 0, its last line is `PASS` and no
    line is `FAIL` or opens `fail `, so a runner that fails one case after another's `PASS` fails."""
    lines = [line.strip() for line in out.strip().splitlines()]
    if any(line.startswith(UNCLEAR) for line in lines):
        return "unclear"
    failed = any(line == "FAIL" or line.startswith("fail ") for line in lines)
    return "pass" if status == 0 and lines and lines[-1] == "PASS" and not failed else "fail"


def hides(text):
    return f"{'a backtick' if text == '`' else f'`{text}`'} in the first stage could hide a pipe"


def after_first_pipe(command):
    """(COMMAND without its first pipe stage, None), or (None, why) when the split is not certain: no pipe, a compound command, or before the pipe a
    character that could hide one, outside quotes anything but words, blanks, `. / = : , + @ % ~ < -` and the words `2>&1` and `2>/dev/null`, inside
    double quotes a `$(`, `${`, backtick or backslash."""
    if (first := next(iter(command.split()), "")) in {"if", "while", "until", "for", "case", "select", "time", "function", "coproc"}:
        return None, f"`{first}` opens a compound command"
    quote, i = None, 0
    while i < len(command):
        char = command[i]
        if char == "\\" or quote == '"' and (char == "`" or command[i:i + 2] in ("$(", "${")):
            return None, hides(command[i:i + 2] if char == "$" else char)
        if quote:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "|" and command[i:i + 2] != "||":
            return command[i + 1:], None
        elif (i == 0 or command[i - 1] in " \t") and (joined := re.match(r"2>(?:&1|/dev/null)(?=[ \t|&;<>()]|$)", command[i:])):
            i += joined.end()
            continue
        elif not re.match(r"[\w \t./=:,+@%~<-]|\$\w|\$(?=[\"'])", command[i:]):
            return None, hides(re.match(r"&&|\|\||.", command[i:], re.S)[0])
        i += 1
    return None, "the check has no pipe"


def starts_session(command):
    """True when COMMAND runs `claude -p` outside a single-quoted word, a substitution included."""
    return bool(SESSION.search(SINGLE_QUOTED.sub(" ", command)))


def watched(detail):
    """The paths after `watches:`, which key a live check's saved transcript."""
    found = WATCHES.search(re.sub(model.SPAN, "", detail))
    return found.group(1).split() if found else []


def paid(detail):
    """The most runs a `[check]` that says `paid: <n>` may make in one sweep, its run at the head among them; None when it says none; -1 when not a number."""
    found = PAID.search(re.sub(model.SPAN, "", detail))
    return None if not found else int(found.group(1).rstrip(".;,")) if found.group(1).rstrip(".;,").isdigit() else -1


def slot(detail):
    """The command after `slot:`, which exits 0 only while the caller holds the scarce resource the check needs; "" when `slot:` names no command in a
    code span, so a typing slip never starts the check; None when it names none."""
    found = SLOT.search(detail)
    return found.group(2) if found else "" if re.search(r"\bslot:", re.sub(model.SPAN, "", detail)) else None


def live_stage(detail):
    """(first stage, the stages after it) of a `[check]` whose first pipe stage alone starts a session and which names what it `watches:`, else None."""
    command = command_of(detail)
    rest = after_first_pipe(command)[0] if command else None
    if rest is None or not watched(detail) or not starts_session(command[:len(command) - len(rest) - 1]) or starts_session(rest):
        return None
    return command[:len(command) - len(rest) - 1].strip(), rest


def covered_parts(detail):
    """The parts a criterion's `covers:` names, each a path, a folder or `<path>#<section>`; none means every part."""
    found = COVERS.search(detail)
    return re.findall(r"`([^`]+)`", found.group(1)) if found else []


def program_name(word):
    """The name WORD is matched by in SCANS and WRAPPERS: a system path's basename, else WORD itself."""
    return word.rsplit("/", 1)[-1] if word.startswith(SYSTEM_FOLDERS) else word


def program_words(words):
    """The words of a simple command from its program on, past assignments and wrappers."""
    while words and (re.fullmatch(r"\w+=.*|-\w.*|\d+[smhd]?", words[0]) or program_name(words[0]) in WRAPPERS):
        words = words[1:]
    return words


def quiet_reader(words):
    """True when the simple command WORDS is a grep that stops at its first match and reads its input, not a file."""
    if not words or program_name(words[0]) not in ("grep", "egrep", "fgrep"):
        return False
    quiet = any(word in ("--quiet", "--silent") or re.match(r"-[^-efmABCdD]*q", word) for word in words[1:])
    return quiet and len([word for word in words[1:] if not word.startswith("-")]) <= 1


def breaks_pipe(command):
    """True when a pipeline of COMMAND feeds a program that runs the system into a quiet grep, which may exit while that program still writes.
    Not read: `sh -c`, backticks, a substitution anywhere in the pipeline, quoted or as an argument, compound commands and `$'..'`."""
    lexer = shlex.shlex(command, punctuation_chars=True)  # not posix, so quoted text keeps its quotes and is never an operator
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return False
    stages, redirected = [[]], False
    for token in tokens + [";"]:
        if set(token) & set("<>"):
            stages[-1], redirected = stages[-1][:-1] if stages[-1] and stages[-1][-1].isdigit() else stages[-1], True
        elif not set(token) <= set("|&;()"):
            stages[-1], redirected = stages[-1] + ([] if redirected or not stages[-1] and token in LEADERS else [token]), False
        else:
            for operator in re.findall(r"\|\||&&|\|&|[|&;(]", token):
                if operator in ("|", "|&"):
                    stages.append([])
                    continue
                programs = [program_words(stage) for stage in stages]
                for at in range(1, len(programs)):
                    runs = any(words and program_name(words[0]) not in SCANS for words in programs[:at])
                    if runs and quiet_reader(programs[at]) and not (programs[at - 1] and program_name(programs[at - 1][0]) in ABSORBERS):
                        return True
                stages = [[]]
    return False


def scans_only(command):
    """True when every simple command in COMMAND only reads text; a substitution or inline code may run the system, so it counts as a run."""
    if "$(" in SINGLE_QUOTED.sub("", command) or "`" in command:
        return False
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return False
    stage = []
    for token in tokens + [";"]:
        if token and set(token) <= set("|&;()\n"):
            stage = program_words(stage)
            if stage and program_name(stage[0]) not in SCANS:
                return False
            stage = []
        else:
            stage.append(token)
    return True


def prints_fail(command, scripts):
    """True when COMMAND names `FAIL`, or each `&&` run of it is a script that may print it: one run bare, one SCRIPTS does not find, since
    `run-criteria.py base` passes a missing script, or one whose text holds `FAIL` and, where an option is passed, every word and option
    passed, a path, number or quoted text aside, since a mode the script lacks answers with a usage line; positional words alone often name what an
    imported module defines."""
    if re.search(r"\bFAIL\b", command):
        return True
    if found := re.fullmatch(r"(?:ba|z)?sh -c (?:'([^']*)'|\"([^\"]*)\")", command):
        command = found.group(1) or found.group(2) or ""
    for run in command.split("&&"):
        run = re.sub(r"\s*(?:\d?>&\d|\d?>\s*[^\s|;&]+)", "", run)
        run = re.sub(r"\s*\|\s*tail -(?:n ?)?1(?:\s*\|\s*cut -d' ' -f1)?\s*$", "", run)  # the verdict line, or its first word, is still printed
        lexer = shlex.shlex(run, punctuation_chars=True)  # not posix, so a quoted word keeps its quotes
        lexer.whitespace_split = True
        try:
            words = program_words(list(lexer))
        except ValueError:
            return False
        # the script is the first word naming a code file, whatever wrapper, interpreter or flag stands before it
        at = next((at for at, word in enumerate(words) if " " not in word and CODE_FILE.search(word.strip("'\""))), None)
        if at is None or program_name(words[0]) in SCANS or any(set(word) <= set("|&;()<>") for word in words):
            return False
        path, args = words[at].strip("'\""), words[at + 1:]
        if not args or (text := scripts(path)) is None:
            continue
        passed = [part for word in args for part in word.split("=") if not re.search(r"[/'\"]|^[\d.]+$", part)]
        passed = ["FAIL"] + passed * any(word.startswith("-") for word in args)
        if not all(re.search(rf"(?<![\w-]){re.escape(part)}(?![\w-])", text) for part in passed):
            return False
    return True


def defects(kind, name, detail, scripts):
    """The defects of one criterion of KIND, NAME and DETAIL."""
    found = ([] if kind in ("check", "score") else ["no kind"]) + ([] if name else ["no name"])
    if kind == "check":
        command = command_of(detail)
        if command is None:
            return found + ["not a scenario"]
        bare = QUOTED.sub(" ", command)
        found += ["placeholder in the command"] if PLACEHOLDER.search(bare) else []
        found += ["elided command"] if re.search(r"(?<!\S)(?:\.\.\.|…)(?!\S)", bare) else []
        found += ["whole repository check"] if policy.WHOLE_CHECK in bare else []
        found += ["text scan"] if scans_only(command) else []
        # a sweep feeds a live check's later stages a saved transcript, so no session writes into them
        live = live_stage(detail)
        found += ["early-exiting grep"] if breaks_pipe(live[1] if live else command) else []
        found += ["live stage not replayable"] if starts_session(command) and not live_stage(detail) else []
        found += ["paid not a number"] if paid(detail) == -1 else []
        found += [] if prints_fail(command, scripts) else ["no failure path"]
    if kind == "score":
        rest = re.sub(model.SPAN, lambda span: span.group(2) if re.fullmatch(r"[\d\s.,/%:]*(?:of[\d\s.,/%:]*)?", span.group(2)) else " ", detail)
        found += [f"no {word}" for word in ("sample", "rubric") if f"{word}:" not in detail]
        found += [] if re.search(r"\bbase\b[^;]*?\d", rest, re.I) else ["no base measure"]
    return found


def goal_defects(goal):
    """The defects of a Goal's `Path:` line: absent, or naming no party of the changed part's flow."""
    lines = [text.strip() for text in PATH_LINE.findall(goal)]
    if not any(lines):
        return ["no path in the Goal"]
    named = [found.group(1) for text in lines for item in text.split(";") if (found := RELATION.match(item))]
    return [] if any(not NOBODY.match(value) for value in named) else ["path names no flow"]


def lint(body, scripts=lambda path: None):
    """[(position, key, defects)] of BODY's form, Goal and criteria; the key names what holds the defects, so an old body's can be told from a new one's."""
    sections = model.sections(body)
    goal = sections.get("goal")
    goal_found = [] if goal is None else goal_defects(goal) + ([] if "done" in sections else ["no Definition of done"])
    criteria = [(number, line, model.CRITERION.match(line).groups()[1:]) for number, line in enumerate(model.ITEM.findall(sections.get("done", "")), 1)]
    criteria = [(number, " ".join(line.split()), groups) for number, line, groups in criteria if groups[0] != "task"]
    flagged = [(number, line, found) for number, line, groups in criteria
               if (found := defects(*groups, scripts) + (["no covers"] if groups[0] in ("check", "score") and not COVERS.search(groups[2]) else []))]
    flagged = [(f"body, {len(criteria)} criteria of at most {policy.CRITERIA}", "body", ["too many criteria"])] * (len(criteria) > policy.CRITERIA) + flagged
    flagged = [("body", "body", ["no criterion"])] * ("done" in sections and model.done_items(body) == ([], [])) + flagged
    form = [(f"line {number}", f"form {' '.join(line.split())}", [name]) for number, line, name in model.form_defects(body)]
    return form + ([("goal", "goal", goal_found)] if goal_found else []) + flagged


def body_refusals(body, old="", warned=False, scripts=lambda path: None):
    """The sentences, each ending in its fix, of what `lint` finds in BODY and OLD did not hold, so an edit to another part is never blocked;
    WARNED gives instead those of WARNINGS, which a write posts with advice.
    SCRIPTS gives the text of the script a path of a `[check]` names, or None."""
    held = {(key, name) for _, key, found in lint(old, scripts) for name in found}
    return [f"{position}: {name}: {FIX[name]}" for position, key, found in lint(body, scripts) for name in found
            if (key, name) not in held and (name in WARNINGS) == warned]
