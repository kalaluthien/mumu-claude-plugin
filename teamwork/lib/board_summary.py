"""The board's summary, drawn above its tree so one look answers the questions a person brings to it: how much is open, what waits on the
owner, what each worker does, what is blocked, and what landed last. Each line is `{line, kind}`, the kind one of board_rows.MARKS's states or `count`."""
import task_board
import task_state
from board_rows import MARKS
from text_cells import cells, note, wrap


def worker_task(tasks, name):
    """The task NAME works on now: of those it holds, one with no part it also holds, the latest commented on first, the lower number on a tie."""
    held = [task for task in tasks if name in task["holder"].split()]
    leaves = [task for task in held if not any(name in part["holder"].split() for part in task_board.walk(task["tasks"]))]
    return max(leaves, key=lambda task: (task["latest"], -task["number"]))


def one_line(text, width):
    """TEXT on one line of WIDTH cells, ending `…` when cut."""
    lines = wrap(text, width)
    if len(lines) == 1:
        return lines[0]
    first = lines[0]
    while first and cells(first) + 1 > width:
        first = first[:-1].rstrip()
    return first + "…"


def summary(tree, width=None):
    """The summary's lines for the open tasks TREE, each cut to one line of WIDTH but the blocked list, which wraps."""
    every = list(task_board.walk(tree))
    owner = [task for task in every if task["state"] == "owner"]
    parked = [task for task in every if task["state"] == "parked"]
    blocked = [task for task in every if task["state"] == "blocked"]
    out = [{"line": f"{len(every)} open · {len(owner)} wait on the owner · {len(blocked)} blocked", "kind": "count"}]
    for task in owner:
        asked = next((question for k, question in enumerate(task.get("questions", [])) if k not in task.get("team_questions", ())), task["title"])
        out.append({"line": one_line(f"{MARKS['owner']} #{task['number']} {asked}", width), "kind": "owner"})
    names = sorted({name for task in every for name in task["holder"].split()} - {task_state.PARK_HOLDER})
    column = max(map(cells, names), default=0)
    for name in names:
        task = worker_task(every, name)
        out.append({"line": one_line(f"{MARKS['held']} {name}{chr(0xa0) * (column - cells(name) + 1)} #{task['number']} {task['title']}", width), "kind": "held"})
    if blocked:
        listed = " ".join(f"#{task['number']}" for task in blocked)
        out += [{"line": line, "kind": "blocked"} for line in note(MARKS["blocked"], f"blocked: {listed}", width)]
    if parked:
        listed = " ".join(f"#{task['number']}" for task in parked)
        out += [{"line": line, "kind": "parked"} for line in note(MARKS["parked"], f"parked: {listed}", width)]
    landed = max((part for task in every for part in task["closed"] if not part["stopped"]), key=lambda part: part["closedAt"], default=None)
    if landed:
        out.append({"line": one_line(f"{MARKS['landed']} " + (f"[{landed['time']}] " if landed["time"] else "") + f"#{landed['number']} {landed['title']}", width), "kind": "landed"})
    return out

