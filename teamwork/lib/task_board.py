"""The task board: the board's open tasks as a tree in the owner's reading order, each with the one state the pane marks it by."""
import decisions
import record_types
import task_state
import task_links

# the latest closed parts a parent lists, newest first, a count of the earlier ones below them
SHOWN_CLOSED = 4


def next_step_of(comments):
    """A parent's next step: the latest report whose first paragraph names one, so a parent with nothing open says why it stays open; empty when none does."""
    firsts = [record_types.shown(comment).replace("\r\n", "\n").split("\n\n")[0] for comment in comments if comment["kind"] == "report"]
    return next((" ".join(first.rsplit("next step:", 1)[1].split()) for first in reversed(firsts) if "next step:" in first), "")


def progress_of(summary, next_step):
    """The parts' count; once every part is done and the task is still open, it says what holds the task open: a report's next step, else nothing named."""
    total = summary.get("total")
    if not total:
        return ""
    count = f"{summary['completed']}/{total} parts done"
    if summary["completed"] != total:
        return count
    return count + (", task waits on its next step" if next_step else ", task still open")


def blockers_of(node):
    """Every task this one depends on; one closed as completed is marked closed, since only that releases it."""
    return [{"number": blocker["number"], "closed": task_links.completed(blocker)} for blocker in node["blockedBy"]["nodes"]]


def entry(node, superseded=frozenset(), live=None):
    """One task as the board shows it, its holders among LIVE, the live sessions' names (every recorded one when None): its state, its status, its open questions and decisions, its criteria, its parts' progress."""
    every = blockers_of(node)
    blockers = [blocker["number"] for blocker in every if not blocker["closed"]]
    state = task_state.compose({"body": node["body"], "comments": node["comments"]["nodes"]}, blockers, live)
    summary = node["partsSummary"]
    closed = [{"number": task["number"], "title": task["title"], "url": task["url"], "blockers": blockers_of(task),
               "stopped": task["state"] == "stopped", "closedAt": task.get("closedAt", ""), "time": decisions.pane_time(task.get("closedAt", ""))}
              for task in node["parts"]["nodes"] if task["state"] != "open"]
    closed.sort(key=lambda task: task["closedAt"], reverse=True)
    next_step = next_step_of(node["comments"]["nodes"]) if summary.get("total") and summary.get("total") == summary.get("completed") else ""
    holder = " ".join(state["holders"] or [])
    wait = state["waits"] if state["waits"] in (task_state.OWNER_WAIT, task_state.PARKED_WAIT) else ""
    return {"number": node["number"], "title": node["title"], "url": node["url"], "scope": node.get("scope", ""),
            "state": "parked" if state["parked"] else "owner" if wait else "blocked" if blockers else "held" if holder else "ready",
            "holder": holder, "wait": wait, "progress": progress_of(summary, next_step),
            "done": [item for item in state["done"] if item["kind"] != "task"],
            "next": next_step, "latest": max((comment["created"] for comment in node["comments"]["nodes"]), default=""),
            **decisions.shown(node, superseded), "tasks": [], "blockers": every, "closed": closed[:SHOWN_CLOSED], "earlier": max(len(closed) - SHOWN_CLOSED, 0)}


def need_of(task):
    """How soon a task needs someone, with its parts: 0 when it or a part waits on the owner, 1 when it or a part is held with no open blocker, else 2; and the latest comment time among them."""
    parts = [need_of(part) for part in task["tasks"]]
    own = {"owner": 0, "held": 1}.get(task["state"], 2)
    return min([own] + [part[0] for part in parts]), max([task["latest"]] + [part[1] for part in parts])


def board(nodes, live=None):
    """The open tasks as a tree: parts under their parent by number, roots by what they need: the owner's answer first, then held, then blocked or unheld,
    the latest comment first in each, its holders among LIVE as `entry` says."""
    superseded = decisions.superseded_in(nodes)
    items = {node["number"]: entry(node, superseded, live) for node in nodes}
    top = []
    for node in nodes:
        parent = (node["parent"] or {}).get("number")
        (items[parent]["tasks"] if parent in items else top).append(items[node["number"]])

    def order(tasks):
        for task in tasks:
            task["tasks"].sort(key=lambda part: part["number"])
            order(task["tasks"])
    order(top)
    needs = {task["number"]: need_of(task) for task in top}
    top.sort(key=lambda task: task["number"])
    top.sort(key=lambda task: needs[task["number"]][1], reverse=True)  # stable, so a tie keeps the lower number first
    top.sort(key=lambda task: needs[task["number"]][0])
    return top


def walk(tasks):
    """Every task of the tree, each before its parts."""
    for task in tasks:
        yield task
        yield from walk(task["tasks"])
