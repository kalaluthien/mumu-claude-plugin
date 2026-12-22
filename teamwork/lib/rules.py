"""The team's pure control, each rule a function of `model` values and of what a caller read, never reading anything itself:
- the task board: `tree(nodes, live)` the open tasks in reading order, `layout`, `heading` and `board_text` laid out by display cells, `summary` the lines above it
- the heartbeat: `manager_gaps` and `worker_gaps`, each gap a line naming the act that closes it, `goals`, `change_line`, `rebalance_lines`
- the write gate `write_refusals`, by the one table `MAY` of which role may write which kind of record
- the approval carry of a change: `approved`, `sent_back_after`, `cited`
- the time estimate: `group`, `bounds`, `total_range`, `restart_hours`, `durations`, `backtest`
- the worker prompt's steering lines: `steering`, from the table assets/handoff-worker-prompt.md holds
- the criteria form: `command_of`, `check_verdict`, `slot`, `live_stage`, `lint` and `body_refusals`, which run-criteria.py and every body write read a criterion by"""
import datetime
import random
import re
import shlex
import statistics
import unicodedata

import model

# --- display cells


def cells(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def wrap(text, width, first=None):
    """Greedy word wrap by display cells, the first line FIRST cells wide when given; a word wider than a line breaks after its last hyphen that fits, else is cut."""
    if width is None:
        return [text]
    lines, line = [], ""
    for word in [word for word in re.split(r"[ \t\n]+", text) if word]:  # a no-break space glues the words it joins
        room = width if first is None or lines else first
        if line and cells(line) + 1 + cells(word) > room:
            lines.append(line)
            line, room = "", width
        while len(word) > 1 and cells(word) > room:  # a room too narrow for one character still takes one per line, so every wrap ends
            cut = len(word)
            while cut > 1 and cells(word[:cut]) > room:
                cut -= 1
            cut = next((at + 1 for at in [word[:cut].rfind("-")] if at > 0), cut)
            lines.append(word[:cut])
            word, room = word[cut:], width
        line = f"{line} {word}" if line else word
    return lines + [line]


def cut(lines, width, limit):
    """LINES kept to LIMIT, the last ending `…` when any was dropped."""
    if len(lines) <= limit:
        return lines
    last = lines[limit - 1]
    while last and cells(last) + 1 > width:
        last = last[:-1].rstrip()
    return lines[:limit - 1] + [last + "…"]


def note(mark, text, room, limit=None):
    """MARK and its text, later lines indented past the mark, at most LIMIT lines."""
    indent = cells(mark) + 1
    inner = None if room is None else room - indent
    lines = cut(wrap(text, inner), inner, limit) if limit else wrap(text, inner)
    return [f"{mark} {lines[0]}"] + [" " * indent + line for line in lines[1:]]


def one_line(text, width):
    return cut(wrap(text, width), width, 1)[0] if width else text


# --- the task board

SHOWN_CLOSED = 4  # the latest closed parts a parent lists, newest first
SHOWN_DECISIONS = 5
PANE_WIDTH = 40  # a narrow docked pane, for a listing given no width
MIN_TEXT = 16  # cells a row keeps for its text before its depth stops growing
NOTE_LINES = 3  # lines a question or decision takes at most, so one long text leaves room for the next task
MARKS = {"owner": "!", "parked": "‖", "blocked": "⊘", "held": "●", "ready": "○", "landed": "✓", "stopped": "✗"}


def blockers_of(node):
    return [{"number": blocker["number"], "closed": model.completed(blocker)} for blocker in node["blockedBy"]["nodes"]]


def entry(node, superseded=frozenset(), live=None):
    """One task as the board shows it, its holders among LIVE: its state, status, open questions, decisions, criteria and closed parts."""
    every = blockers_of(node)
    state = model.status(node, [blocker["number"] for blocker in every if not blocker["closed"]], live,
                         [any(wait["state"] != "completed" for wait in part["blockedBy"]["nodes"]) for part in node["parts"]["nodes"] if part["state"] == "open"])
    parts, comments = node["partsSummary"], model.as_task(node)["comments"]
    closed = sorted(({"number": task["number"], "title": task["title"], "url": task["url"], "blockers": blockers_of(task), "stopped": task["state"] == "stopped",
                      "closedAt": task.get("closedAt", ""), "time": model.pane_time(task.get("closedAt", ""))} for task in node["parts"]["nodes"] if task["state"] != "open"),
                    key=lambda task: task["closedAt"], reverse=True)
    progress = f"{parts['completed']}/{parts['total']} parts done" if parts.get("total") else ""
    return {"number": node["number"], "title": node["title"], "url": node["url"], "scope": node.get("scope", ""),
            "state": state.wait.value, "holder": " ".join(state.holders or []), "wait": state.waits if state.wait in (model.Wait.OWNER, model.Wait.PARKED) else "",
            "progress": progress, "done": [item for item in state.done if item["kind"] != "task"],
            "latest": max((comment["created"] for comment in comments), default=""), **model.shown_decisions(node, superseded), "tasks": [], "blockers": every,
            "closed": closed[:SHOWN_CLOSED], "earlier": max(len(closed) - SHOWN_CLOSED, 0)}


def tree(nodes, live=None):
    """The open tasks as a tree, parts under their parent by number, roots by need: waiting on the owner first, then held, then the rest, latest comment first in each."""
    superseded = model.superseded_in(nodes)
    items = {node["number"]: entry(node, superseded, live) for node in nodes}
    top = []
    for node in nodes:
        (items[parent]["tasks"] if (parent := (node["parent"] or {}).get("number")) in items else top).append(items[node["number"]])

    def need(task):
        task["tasks"].sort(key=lambda part: part["number"])
        parts = [need(part) for part in task["tasks"]]
        return min([{"owner": 0, "held": 1}.get(task["state"], 2)] + [part[0] for part in parts]), max([task["latest"]] + [part[1] for part in parts])
    needs = {task["number"]: need(task) for task in top}
    return sorted(sorted(top, key=lambda task: (needs[task["number"]][1], -task["number"]), reverse=True), key=lambda task: needs[task["number"]][0])


def walk(tasks):
    for task in tasks:
        yield task
        yield from walk(task["tasks"])


def blocked_by(blockers):
    return "blocked by " + " ".join(open_ones) if (open_ones := [f"#{blocker['number']}" for blocker in blockers if not blocker["closed"]]) else ""


def status_parts(task):
    """A task's status as named parts: who holds it, what it waits on, how far its parts are."""
    parked = task["state"] == "parked"  # its wait names who holds it, so the holder part would say `owner` twice
    parts = [("parked", "parked" if parked else ""), ("holder", "" if parked else task["holder"]), ("word" if parked else "owner", task["wait"]),
             ("blocked", blocked_by(task["blockers"])), ("progress", task["progress"])]
    return [(kind, text) for kind, text in parts if text]


def layout(tasks, width=PANE_WIDTH):
    """Each task in reading order as a row with its `guide` before its first line, `pad` before later ones, and `home`, the parent a row too deep names."""
    placed = []

    def place(task, depth, ancestors):
        home = None
        if depth and width is not None and width - (2 + 4 * depth) < MIN_TEXT:
            depth, home = depth - 1, ancestors[-1]
        placed.append((task, depth, home))
        for part in task["tasks"]:
            place(part, depth + 1, ancestors + [task["number"]])
    for task in tasks:
        place(task, 0, [])

    def more_at(index, depth):
        return next((later == depth for _, later, _ in placed[index + 1:] if later <= depth), False)
    out = []
    for index, (task, depth, home) in enumerate(placed):
        guide, pad = "", "  "
        if depth:
            lead = "  " + "".join("│   " if more_at(index, level) else "    " for level in range(1, depth))
            last = not more_at(index, depth)
            guide, pad = lead + ("└ " if last else "├ "), lead + ("    " if last else "│   ")
        out.append({**task, "done": [{**item, "line": f"☐ {item['name']}"} for item in task["done"]],
                    "closed": [{**part, "line": closed_line(part)} for part in task["closed"]], "tasks": [], "guide": guide, "pad": pad, "home": home})
    return out


def closed_line(part):
    return " ".join(filter(None, [MARKS["stopped" if part["stopped"] else "landed"], part["time"] and f"[{part['time']}]", f"#{part['number']} {part['title']}", blocked_by(part["blockers"])]))


def heading(row, width):
    """A row's `title`, `status` with `status_parts` spans `[start, end, kind]`, `notes`, `questions` the notes a folded row shows, `quiet` the dim notes."""
    room = None if width is None else width - max(cells(row["guide"]), cells(row["pad"]))
    parts = status_parts(row)
    said = " ".join(text for _, text in parts)
    if room is None or cells(said) <= room:  # parts share a line when they fit; else each takes its own lines
        status, spans, at = [said] if parts else [], [[]] if parts else [], 0
        for kind, text in parts:
            spans[0].append([at, at + len(text), kind])
            at += len(text) + 1
    else:
        pieces = [(line, kind) for kind, text in parts for line in wrap(text, room)]
        status, spans = [line for line, _ in pieces], [[[0, len(line), kind]] for line, kind in pieces]
    notes, quiet = [], []

    def add(lines, dim=False):
        quiet.extend(range(len(notes), len(notes) + len(lines)) if dim else [])
        notes.extend(lines)
    for k, question in enumerate(row.get("questions", [])):
        add(note("?", question, room, NOTE_LINES), k in row.get("team_questions", ()))
    shown = len(notes)
    offered = [(question, options) for question, options in zip(row.get("questions", []), row.get("options", [])) if options]
    for question, options in offered:  # with two questions open, each list repeats its question, so a number names one answer
        notes += (note("?", question, room, NOTE_LINES) if len(offered) > 1 else []) + [line for place, option in enumerate(options, 1) for line in note(f"{place}.", option, room)]
    decided = row.get("decided", [])
    for decision in decided[:SHOWN_DECISIONS]:
        add(note(decision["mark"], (f"[{decision['time']}] " if decision["time"] else "") + decision["decision"], room, NOTE_LINES), decision["mark"] == "◇")
    add(wrap(f"+ {len(decided) - SHOWN_DECISIONS} older decisions", room) if len(decided) > SHOWN_DECISIONS else [], True)
    label = f"{MARKS[row['state']]} #{row['number']} {row['title']}" + (f" · {row['scope']}" if row.get("scope") else "") + (f" (in #{row['home']})" if row["home"] else "")
    # the first line sits after the guide, the later ones after the wider pad
    return {"title": wrap(label, room, None if width is None else width - cells(row["guide"])), "status": status, "status_parts": spans, "notes": notes,
            "questions": shown, "quiet": quiet}


def board_text(tasks, width=None):
    """The board as text, every row unfolded, each line wrapped to WIDTH."""
    for row in layout(tasks, width):
        room = None if width is None else width - max(cells(row["guide"]), cells(row["pad"]))
        head = heading(row, width)
        yield row["guide"] + head["title"][0]
        yield from (row["pad"] + line for line in head["title"][1:] + head["status"] + head["notes"])
        details = [item["line"] for item in row["done"]] + [part["line"] for part in row["closed"]] + ([f"+ {row['earlier']} earlier parts"] if row["earlier"] else [])
        yield from (row["pad"] + line for detail in details for line in wrap(detail, room))


def summary(tasks, width=None):
    """The lines above the open tasks, each `{line, kind}`: the counts, each question to the owner, each holder's current task, the blocked and parked tasks, the latest landing."""
    every = list(walk(tasks))
    of = lambda state: [task for task in every if task["state"] == state]
    out = [{"line": f"{len(every)} open · {len(of('owner'))} wait on the owner · {len(of('blocked'))} blocked", "kind": "count"}]
    for task in of("owner"):
        asked = next((question for k, question in enumerate(task.get("questions", [])) if k not in task.get("team_questions", ())), task["title"])
        out.append({"line": one_line(f"{MARKS['owner']} #{task['number']} {asked}", width), "kind": "owner"})
    names = sorted({name for task in every for name in task["holder"].split()} - {model.PARK_HOLDER})
    column = max(map(cells, names), default=0)
    for name in names:
        # the task a holder works on now: of those it holds, one with no part it also holds, the latest commented on first
        held = [task for task in every if name in task["holder"].split() and not any(name in part["holder"].split() for part in walk(task["tasks"]))]
        task = max(held, key=lambda task: (task["latest"], -task["number"]))
        out.append({"line": one_line(f"{MARKS['held']} {name}{chr(0xa0) * (column - cells(name) + 1)} #{task['number']} {task['title']}", width), "kind": "held"})
    out += [{"line": line, "kind": state} for state in ("blocked", "parked") if of(state) for line in note(MARKS[state], f"{state}: " + " ".join(f"#{task['number']}" for task in of(state)), width)]
    landed = max((part for task in every for part in task["closed"] if not part["stopped"]), key=lambda part: part["closedAt"], default=None)
    return out + ([{"line": one_line(f"{MARKS['landed']} " + (f"[{landed['time']}] " if landed["time"] else "") + f"#{landed['number']} {landed['title']}", width), "kind": "landed"}] if landed else [])


# --- the heartbeat

GOAL_STATES = {"asks": "waits on your manager", "waits": "waits on a task", "open": "is open"}
BATCHED = {"report", "event"}  # record kinds that wait for a batch; every other kind wakes the worker at once
CHECK = "then fix any mismatch between its decisions, its `holders` and your progress"
QUEUE = 3  # tasks one worker holds that each wait on a task, from which its queue is worth rebalancing
CAP = 6  # live workers per team, the owner's word on #1582
COVERED = re.compile(r"covers:\s*`([^`]*)`")
LIMITS = {"stuck": 900, "slow": 3600, "close_wait": 3600, "batch": 300}  # seconds, each a default the heartbeat's environment may override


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
    """The `changed` line for TASK's new records by others than ME, at once unless all are BATCHED and the first waited under BATCH_SECONDS; a first sight shows nothing."""
    found = task["comments"]
    last = model.comment_number(found[-1]["url"])
    kept = seen.setdefault(task["number"], {"cursor": last, "since": None})
    new = [record for record in found if model.comment_number(record["url"]) > kept["cursor"] and record["author"] != me]
    if not new:
        kept["cursor"] = last
        return None
    kept["since"] = now if kept["since"] is None else kept["since"]
    if all(record["kind"] in BATCHED for record in new) and now - kept["since"] < batch_seconds:
        return None
    cursor = kept["cursor"]
    kept.update(cursor=last, since=None)
    named = ", ".join(f"comment-{model.comment_number(record['url'])}" for record in new)
    said = [f"comment-{model.comment_number(record['url'])} {record['kind']} by {model.quote(record['author'], 40)}: {model.quote(record['line'])}" for record in new]
    return "; ".join([f"changed #{task['number']} ({named}): read only these by `use-board.py read {task['number']} --since {cursor}`, {CHECK}", *said])


def covered_files(task):
    return {name.strip() for text in COVERED.findall(task["body"]) for name in text.split(",") if name.strip()}


def rebalance_lines(team, found, open_tasks, blockers):
    """`rebalance` lines for the manager's tasks FOUND: a worker with a queue of waiting tasks, and a task that waits on another only for a file both change."""
    workers = list(team)
    parked = {number for number, task in open_tasks.items() if model.status(task).parked}
    # a parked task joins no queue, and a wait on it is none a rebalance can move
    waits = {task["number"]: [blocker for blocker in blockers.get(task["number"], []) if blocker not in parked] for task in found if task["number"] not in parked}
    lines = []
    for name in workers:
        queue = [number for number, task in open_tasks.items() if holds(task, name) and waits.get(number)]
        if len(queue) >= QUEUE:
            room = (f"{len(workers)} of {CAP} live workers: start a worker at the cheapest fitting tier for unrelated waiting work" if len(workers) < CAP
                    else f"the team is at the cap of {CAP} live workers: ask the owner to pass it")
            lines.append(f"rebalance {name} holds {' '.join(f'#{number}' for number in queue)}, each waiting on a task: fold the ones that change the same code into one change, split unrelated parts, "
                         f"keep a wait only for a needed result, move up the task others wait on; {room}; as the manager playbook's Rebalance rule says")
    for number, held in waits.items():
        for blocker in (blocker for blocker in held if blocker in open_tasks and not re.search(rf"#{blocker}\b", open_tasks[number]["body"])):
            if shared := covered_files(open_tasks[number]) & covered_files(open_tasks[blocker]):
                lines.append(f"rebalance #{number} waits on #{blocker} only for {', '.join(sorted(shared))}, which both change: fold them into one change, or split them so each runs at once; as the manager playbook's Rebalance rule says")
    return lines


def manager_gaps(me, listed, data, live, clock, limits=LIMITS, readings=None, fed=None):
    """A manager's gaps between DATA and its team LISTED and LIVE; READINGS keeps each run's CPU reading (none: no run is stuck), FED the report urls fed."""
    team, found, blockers = members(me, listed), data["found"], data["blockers"]
    open_tasks = {task["number"]: task for task in [*data["everything"], *found]}
    near = set(team) | set(live["labels"].get(me.get("workspace_id", ""), ()))
    # a sub-folder's task a root manager reads is held in that folder's manager's workspace, and a started worker names its tab before its agent is live
    far = near | {agent.get("name") for agent in listed} | {label for labels in live["labels"].values() for label in labels}
    lines = [f"shared workspace: {', '.join(crowd)} manage another project in your workspace; move to a workspace of your own: "
             f"`start` `{me['name']}-next` with `succeed {me['name']}`, as Succession says, which opens one"] if (crowd := crowding(me, listed)) else []
    for task in found:
        status = model.status(task)
        if not waiting(task, open_tasks, blockers) and not status.parked and status.owner_since is None \
                and not any(holds(task, name) for name in (far if task["scope"] and not data["scoped"] else near) if name):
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
            lines.append(f"idle {name}: holds {' '.join(f'#{task['number']}' for task in held) or 'nothing open'}; give it its next step, answer what it waits on, or close it when it holds nothing open")
    lines += rebalance_lines(team, found, open_tasks, blockers)
    session_of = {agent.get("name"): (agent.get("agent_session") or {}).get("value") for agent in listed}
    readings = {} if readings is None else readings
    for name in team:
        for pid, command, reading, criteria in live["runs"].get(session_of.get(name), []):
            last, since = readings.get(pid, (None, clock))
            readings[pid] = (reading, since if last == reading else clock)
            if clock - readings[pid][1] >= limits["stuck"]:
                lines.append(f"stuck {name}: pid {pid} (`{command}`) has used no CPU for {limits['stuck'] / 60:g} minutes; ask {name} what it waits on, "
                             f"and to stop it by TaskStop or `kill {pid}` and name the cause on its task if it hangs")
            if criteria and criteria[0] >= limits["slow"]:
                lines.append(f"slow {name}: `{criteria[1]}` has run over {limits['slow'] / 60:g} minutes; ask {name} whether its progress lines still move, "
                             f"and weigh a narrower run, such as `--since <sha>` or fewer criteria")
    news = {}
    for task, comment in data.get("feed", []):
        if fed is not None and comment["url"] not in fed and comment["author"] != me["name"]:  # what this manager posted itself is no news to it
            fed.add(comment["url"])
            news.setdefault(task["number"], (task, []))[1].append(comment)
    tell = "push it to the owner by PushNotification" if live.get("push") else "tell the owner in your tab; send no push, since Remote Control is off in your session"
    return lines + [model.line(f"feed #{task['number']} has a report ({posted[-1]['url']}): {tell};", title=task["title"],
                               report=" | ".join(model.shown(comment).strip().splitlines()[0] for comment in posted)) for task, posted in news.values()]


def worker_gaps(me, data, clock, epoch, waited, read_of, limits=LIMITS):
    """What ended a wait of the worker ME, as the act it needs; WAITED and READ_OF, kept by the caller, hold the tasks seen waiting and what each last showed."""
    name, found = me["name"], data["found"]
    open_tasks = {task["number"]: task for task in found}
    held = [task for task in found if holds(task, name)]
    lines = []
    for number in set(read_of) - {task["number"] for task in held}:
        del read_of[number]
        if number in open_tasks:  # still open and no longer naming this worker; the latest record makes each drop its own line
            dropped = model.comment_number(open_tasks[number]["comments"][-1]["url"])
            lines.append(f"changed #{number} (`holders` by comment-{dropped}): it no longer names you; read it by `use-board.py read {number}`, {CHECK}")
    if not held:
        lines.append("holds nothing: no open task names you in its `holders`; read your task and name yourself by `hold`, or close yourself when your work is done")
    for task in held:
        lines += filter(None, [change_line(read_of, task, name, clock, limits["batch"])])
        if waiting(task, open_tasks, data["blockers"]):
            waited.add(task["number"])
        elif task["number"] in waited:
            waited.discard(task["number"])
            lines.append(f"start #{task['number']}: every task it waited on is closed")
    waits = [(model.status(task).owner_since, task["number"]) for task in held]
    if held and all(since for since, _ in waits) and epoch - model.seconds(min(waits)[0]) >= limits["close_wait"]:
        lines.append(f"close {name}: #{min(waits)[1]} has waited on the owner since {min(waits)[0]} and every task you hold waits on the owner; "
                     "commit your work, post `REPORTED:` with where it stands and what the answer decides, then close yourself as worker.md's Long wait says; "
                     "your manager starts a fresh worker once the owner answers")
    return lines + [f"rebase #{pull['number']}: it conflicts with its base" for pull in data["prs"] if model.owns(name, pull["headRefName"]) and pull.get("conflicts")]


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
    if what in ("owner decision", "accept"):
        prose = re.sub(r"^(`{3,}|~{3,}).*?^\1", "", fields.get("text", ""), flags=re.M | re.S)
        # each run of `>` lines is one quote, so a quote repeated or taken from two prompts or answers is still the owner's
        said = [quote for run in re.findall(r"(?:^>.*(?:\n|$))+", prose, re.M) if (quote := flat("\n".join(QUOTE.findall(run))))]
        if not said:
            found.append(f"{'an acceptance' if what == 'accept' else 'a decision by the owner'} quotes the owner's words as its `>` lines: pass them by `--owner-said <file>`")
        elif not all(any(quote in flat(prompt) for prompt in writer.typed) for quote in said):
            found.append("the `>` lines are no words the owner typed or picked in this session; quote the owner's prompt as they typed it, or the answer they picked")
    return found


# --- the approval carry of a change, a record of the landing with its `verdicts`, each {sha, verdict, forks}

# a task number holds at most 18 digits, since `int` refuses a very long one
CITES = re.compile(r"\((?:#|task )(\d{1,18})\)")
TASK_URL = re.compile(r"refs/teamwork-blackboard/(?:[^\s#);,]*/)?(\d{1,18})\b")


def cited(entry):
    """The task numbers the change ENTRY cites: those of `(#<n>)` or `(task <n>)` in its title, else that of the first task url in its body."""
    return {int(number) for number in CITES.findall(entry["title"]) or TASK_URL.findall(entry["body"])[:1]}


def approved(entry, sha):
    """Whether the newest verdict ENTRY keeps at SHA is `approve`."""
    said = [kept["verdict"] for kept in entry.get("verdicts", []) if kept["sha"] == sha]
    return said[-1:] == [model.Verdict.APPROVE]


def sent_back_after(entry, sha):
    """The head of a `fix` ENTRY keeps after its newest verdict at SHA, an approved head; None for none."""
    word = [one for one in entry["verdicts"] if one["sha"] == sha or one["verdict"] == model.Verdict.FIX][-1]
    return word["sha"] if word["verdict"] == model.Verdict.FIX else None


# --- the time estimate, from the hours of past tasks, so no session adds durations in its head

MIN_GROUP = 5  # past tasks sharing a label below which every past task is the sample
DRAWS = 1000
LEVELS = (0.1, 0.9)
MIN_COST = 0.05  # hours under which a restart was an immediate handoff, which would make the median 0
RUN = 5  # the tasks a backtest's total range is checked over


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


def restart_hours(summaries):
    hours = [hour for one in summaries for hour in one["restart_hours"] if hour > MIN_COST]
    return statistics.median(hours) if hours else None


def restart_summary(project, name, sessions):
    """The hours between each of NAME's sessions in PROJECT, by SESSIONS as (first, last, idle gaps), oldest first."""
    return {"worker": name, "project": project, "restart_hours": [max(0.0, (later[0] - earlier[1]).total_seconds() / 3600) for earlier, later in zip(sessions, sessions[1:])]}


def backtest(rows, seed=0):
    """Each task from the MIN_GROUP-th on estimated from those closed before it: how often its range and each run of RUN tasks' total range held the hours it took; None for too few."""
    scored = [(row["hours"], *bounds(group(rows[:index], row["labels"])[0])) for index, row in enumerate(rows) if index >= MIN_GROUP]
    runs = [(sum(row["hours"] for row in rows[index:index + RUN]), total_range([group(rows[:index], row["labels"])[0] for row in rows[index:index + RUN]], seed))
            for index in range(MIN_GROUP, len(rows) - RUN + 1)]
    if not runs:
        return None
    return {"tasks": len(rows), "scored": len(scored), "covered": sum(low <= hours <= high for hours, low, high in scored) / len(scored),
            "width": statistics.median(high - low for _, low, high in scored), "total_covered": sum(low <= hours <= high for hours, (low, high) in runs) / len(runs), "runs": len(runs)}


# --- the worker prompt's steering lines

WORD_CAP = 100  # the cap on a worker prompt that manager.md's Routing decision states; urls do not count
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
    if (words := len(URL.sub("", text).split())) > WORD_CAP:
        raise ValueError(f"these lines hold {words} words, over the cap of {WORD_CAP}: drop a key")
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
COVERS = re.compile(r"\bcovers:\s*((?:`[^`]+`\s*,?\s*)+)")
MOST = 5
# programs that only read or reshape text, so a check made of them alone runs nothing of the system it judges
SCANS = {"grep", "egrep", "fgrep", "rg", "awk", "sed", "cat", "head", "tail", "wc", "sort", "uniq", "cut", "tr", "test", "[", "diff", "cmp", "jq", "echo", "printf", "true", "false"}
WRAPPERS = {"env", "command", "exec", "nice", "nohup", "time", "timeout", "xargs"}
# programs that write nothing until their input ends, so the program before them finishes its writes
ABSORBERS = {"tail", "sort", "wc"}
LEADERS = {"!", "if", "then", "elif", "else", "while", "until", "do", "done", "fi", "{", "}"}  # words of a stage that run nothing
# a program by a path outside these is the project's own, whatever its name
SYSTEM_FOLDERS = ("/bin/", "/usr/", "/opt/")
# a write posts a body with these, since a missing one only costs a fuller judge round later
WARNINGS = {"no covers"}
FIX = {
    "unknown heading": "name it `## Goal` or `## Definition of done`, or fold its text into one, since every other section is dropped unread",
    "indented criterion": "start the criterion at the line's start, since an indented one is never read",
    "unread list item": "start the item with `N.` or `-`, since a `+` or `N)` item is never read",
    "continuation line": "join the line to its criterion's or make it a criterion, since a criterion is read from its own line only",
    "unclosed fence": "close the fence, since every line after an open one is read as its example",
    "malformed part": "write a part as `N. [task] #n <title>`",
    "no criterion": "write a criterion or a `N. [task] #n <title>` part under `## Definition of done`",
    "no Definition of done": "put the criteria under a `## Definition of done` heading, the only one read",
    "no path in the Goal": "add to the Goal one line `Path: caller: <caller>; before: <step before>; after: <step after>; meets: <who sees the result>`, as protocol.md's **Scope the path** says",
    "path names no flow": "write the `Path:` line as `label: party` items split by `;`, at least one of `caller:`, `before:`, `after:` or `meets:` naming a party, never `none` or a blank",
    "no kind": "open the criterion with `[check]` or `[score]`",
    "no name": "put a bold name after the kind: `[check] **<name>**: <details>`",
    "not a scenario": "write the check as `` `<command>` prints `PASS`; on base `FAIL`; <details> ``, its command in one code span first",
    "placeholder in the command": "write the command as run, with no `<word>` in it",
    "elided command": "write the whole command; `...` or `…` as a word outside quotes cannot run",
    "text scan": "run the system and judge its behaviour; a grep, `awk` or file read alone checks words, not what works",
    "early-exiting grep": "write the output to a file and grep it only when the program succeeds, `<run> > out && grep -q <text> out`, since `grep -q` exits at its first match and the program before it can die of a broken pipe after the check prints `PASS`",
    "whole repository check": "run the fixture runners the change touches; no worker or judge runs the whole check",
    "live stage not replayable": "make the first pipe stage the only `claude -p` run and name the paths it reads, `watches: <path>...`, so its transcript replays",
    "paid not a number": "write the most runs a sweep may make of the check as a number, `paid: 1`",
    "no sample": "name the sample with `sample:`",
    "no rubric": "name the rubric with `rubric:`",
    "no base measure": "state the base's measure on the sample as a number, as in `base scores 0 of 4`",
    "no covers": "name the parts the criterion checks: `covers: `<path>`, `<folder>` or `<path>#<section>``, since a fix re-judges every criterion that names none",
    "more than 5 criteria": "keep one criterion per outcome, at most 5",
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


def after_first_pipe(command):
    """COMMAND without its first pipe stage, or None when the split is not certain: no pipe, a compound command, or before the pipe a character
    that could hide one, outside quotes anything but words, blanks and `. / = : , + @ % ~ < -`, inside double quotes a `$(`, `${`, backtick or backslash."""
    if command.split()[:1] and command.split()[0] in {"if", "while", "until", "for", "case", "select", "time", "function", "coproc"}:
        return None
    quote, i = None, 0
    while i < len(command):
        char = command[i]
        if char == "\\" or quote == '"' and (char == "`" or command[i:i + 2] in ("$(", "${")):
            return None
        if quote:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "|" and command[i:i + 2] != "||":
            return command[i + 1:]
        elif not re.match(r"[\w \t./=:,+@%~<-]|\$\w|\$(?=[\"'])", command[i:]):
            return None
        i += 1
    return None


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
    rest = after_first_pipe(command) if command else None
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


def defects(kind, name, detail):
    """The defects of one criterion of KIND, NAME and DETAIL."""
    found = ([] if kind in ("check", "score") else ["no kind"]) + ([] if name else ["no name"])
    if kind == "check":
        command = command_of(detail)
        if command is None:
            return found + ["not a scenario"]
        bare = QUOTED.sub(" ", command)
        found += ["placeholder in the command"] if PLACEHOLDER.search(bare) else []
        found += ["elided command"] if re.search(r"(?<!\S)(?:\.\.\.|…)(?!\S)", bare) else []
        found += ["whole repository check"] if "check-repository.py" in bare else []
        found += ["text scan"] if scans_only(command) else []
        # a sweep feeds a live check's later stages a saved transcript, so no session writes into them
        live = live_stage(detail)
        found += ["early-exiting grep"] if breaks_pipe(live[1] if live else command) else []
        found += ["live stage not replayable"] if starts_session(command) and not live_stage(detail) else []
        found += ["paid not a number"] if paid(detail) == -1 else []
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


def lint(body):
    """[(position, key, defects)] of BODY's form, Goal and criteria; the key names what holds the defects, so an old body's can be told from a new one's."""
    sections = model.sections(body)
    goal = sections.get("goal")
    goal_found = [] if goal is None else goal_defects(goal) + ([] if "done" in sections else ["no Definition of done"])
    criteria = [(number, line, model.CRITERION.match(line).groups()[1:]) for number, line in enumerate(model.ITEM.findall(sections.get("done", "")), 1)]
    criteria = [(number, " ".join(line.split()), groups) for number, line, groups in criteria if groups[0] != "task"]
    flagged = [(number, line, found) for number, line, groups in criteria
               if (found := defects(*groups) + (["no covers"] if groups[0] in ("check", "score") and not COVERS.search(groups[2]) else []))]
    flagged = [("body", "body", ["more than 5 criteria"])] * (len(criteria) > MOST) + flagged
    flagged = [("body", "body", ["no criterion"])] * ("done" in sections and model.done_items(body) == ([], [])) + flagged
    form = [(f"line {number}", f"form {' '.join(line.split())}", [name]) for number, line, name in model.form_defects(body)]
    return form + ([("goal", "goal", goal_found)] if goal_found else []) + flagged


def body_refusals(body, old="", warned=False):
    """The sentences, each ending in its fix, of what `lint` finds in BODY and OLD did not hold, so an edit to another part is never blocked;
    WARNED gives instead those of WARNINGS, which a write posts with advice."""
    held = {(key, name) for _, key, found in lint(old) for name in found}
    return [f"{position}: {name}: {FIX[name]}" for position, key, found in lint(body) for name in found
            if (key, name) not in held and (name in WARNINGS) == warned]
