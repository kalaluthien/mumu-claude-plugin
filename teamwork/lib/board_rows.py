"""The task board laid out for a width: guide-prefixed rows, each a title led by its state's mark, a status line of named parts, then its notes."""
from text_cells import cells, note, wrap

SHOWN_DECISIONS = 5
WIDTHS = (24, 30, 40, 60, 80)
PANE_WIDTH = 40  # a narrow docked pane, for a listing given no width, as before the pane is first drawn
MIN_TEXT = 16  # cells a row keeps for its text before its depth stops growing
NOTE_LINES = 3  # lines a question or decision takes at most, so one long text leaves room for the next task
# one mark per state, the same in a row, the summary and a closed part
MARKS = {"owner": "!", "parked": "‖", "blocked": "⊘", "held": "●", "ready": "○", "landed": "✓", "stopped": "✗"}


def blocked_by(blockers):
    """What a task waits on: the tasks it depends on that are still open, since a closed one no longer holds it; nothing once every one is closed."""
    open_ones = [f"#{blocker['number']}" for blocker in blockers if not blocker["closed"]]
    return "blocked by " + " ".join(open_ones) if open_ones else ""


def status_parts(task):
    """A task's status as named parts in one order: who holds it, what it waits on, how far its parts are."""
    parked = task["state"] == "parked"  # its wait names who holds it, so the holder part would say `owner` twice
    parts = [("parked", "parked" if parked else ""), ("holder", "" if parked else task["holder"]), ("word" if parked else "owner", task["wait"]), ("blocked", blocked_by(task["blockers"])), ("progress", task["progress"])]
    return [(kind, text) for kind, text in parts if text]


def rows(tasks, width=PANE_WIDTH):
    """Each task in reading order as a row: `guide`, drawn before its first line, `pad`, before every later line, `home`, the parent
    a row too deep for WIDTH names as `(in #n)` at its parent's depth, and `ancestors`; a level adds 4 cells, a root's parts start at 2."""
    placed = []

    def place(task, depth, ancestors):
        home = None
        if depth and width is not None and width - (2 + 4 * depth) < MIN_TEXT:
            depth, home = depth - 1, ancestors[-1]
        placed.append((task, depth, home, ancestors))
        for part in task["tasks"]:
            place(part, depth + 1, ancestors + [task["number"]])

    for task in tasks:
        place(task, 0, [])

    def more_at(index, depth):
        for _, later, _, _ in placed[index + 1:]:
            if later <= depth:
                return later == depth
        return False

    out = []
    for index, (task, depth, home, ancestors) in enumerate(placed):
        if depth == 0:
            guide, pad = "", "  "
        else:
            lead = "  " + "".join("│   " if more_at(index, level) else "    " for level in range(1, depth))
            last = not more_at(index, depth)
            guide, pad = lead + ("└ " if last else "├ "), lead + ("    " if last else "│   ")
        out.append({**task, "done": [{**item, "line": f"☐ {item['name']}"} for item in task["done"]],
                    "closed": [{**part, "line": closed_line(part)} for part in task["closed"]],
                    "tasks": [], "guide": guide, "pad": pad, "home": home, "ancestors": ancestors})
    return out


def label(row):
    """A row's title line: its state's mark, its number, its title, the folder it names, and `(in #n)` when it sits too deep for its parent's depth."""
    return f"{MARKS[row['state']]} #{row['number']} {row['title']}" + (f" · {row['scope']}" if row.get("scope") else "") + (f" (in #{row['home']})" if row["home"] else "")


def closed_line(part):
    """A closed part: landed or stopped by its mark, when it closed, its number and title, and what still blocks it."""
    mark = MARKS["stopped" if part["stopped"] else "landed"]
    blocked = blocked_by(part["blockers"])
    return f"{mark} " + (f"[{part['time']}] " if part["time"] else "") + f"#{part['number']} {part['title']}" + (f" {blocked}" if blocked else "")


def decision_notes(decided, room):
    """The decision lines of a task, newest first, the older ones past SHOWN_DECISIONS counted on one line, and the indexes of the lines of a manager's or a worker's decision, the quiet ones."""
    lines, quiet = [], []
    for decision in decided[:SHOWN_DECISIONS]:
        start = len(lines)
        lines += note(decision["mark"], (f"[{decision['time']}] " if decision["time"] else "") + decision["decision"], room, NOTE_LINES)
        if decision["mark"] == "◇":
            quiet += range(start, len(lines))
    if len(decided) > SHOWN_DECISIONS:
        start = len(lines)
        lines += wrap(f"+ {len(decided) - SHOWN_DECISIONS} older decisions", room)
        quiet += range(start, len(lines))
    return lines, quiet


def status_lines(row, room):
    """The status lines and, per line, the `[start, end, kind]` span of each part, so the pane colours a part by its kind, never by its words."""
    parts = status_parts(row)
    said = " ".join(text for _, text in parts)
    if not parts:
        return [], []
    if room is None or cells(said) <= room:
        spans, at = [], 0
        for kind, text in parts:
            spans.append([at, at + len(text), kind])
            at += len(text) + 1
        return [said], [spans]
    # parts share a line when they fit; else each takes its own lines
    lines, spans = [], []
    for kind, text in parts:
        for line in wrap(text, room):
            lines.append(line)
            spans.append([[0, len(line), kind]])
    return lines, spans


def heading(row, width):
    """A row's lines, wrapped to WIDTH less its guide: `title` and `status`, which the pane always shows, with `status_parts`, each status line's spans, `notes`, the open questions, which it shows too, then, once the row is open, the decisions newest first and, once every part is done, what keeps it open, `questions`, how many of the first notes are the open questions, and `quiet`, the indexes of the notes drawn dim."""
    room = None if width is None else width - max(cells(row["guide"]), cells(row["pad"]))
    shown, spans = status_lines(row, room)
    notes, calm = [], []
    for k, question in enumerate(row.get("questions", [])):
        start = len(notes)
        notes += note("?", question, room, NOTE_LINES)
        calm += range(start, len(notes)) if k in row.get("team_questions", ()) else []
    shift = len(notes)
    offered = [(question, options) for question, options in zip(row.get("questions", []), row.get("options", [])) if options]
    for question, options in offered:
        # with two questions open, each list repeats its question, so a number names one answer
        notes += note("?", question, room, NOTE_LINES) if len(offered) > 1 else []
        notes += [line for place, option in enumerate(options, 1) for line in note(f"{place}.", option, room)]
    decided_from = len(notes)
    deciding, quiet = decision_notes(row.get("decided", []), room)
    notes += deciding
    notes += note("next step:", row["next"], room) if row.get("next") else []  # the next step has no other place to be read in full
    # the first line sits after the guide, the later ones after the wider pad, so a title that fits beside its guide takes one line
    title = wrap(label(row), room, None if width is None else width - cells(row["guide"]))
    return {"title": title, "status": shown, "status_parts": spans, "notes": notes, "questions": shift, "quiet": calm + [decided_from + k for k in quiet]}


def details(row):
    """What an open row lists below its notes: its criteria, its closed parts newest first, and how many closed before them."""
    return [item["line"] for item in row["done"]] + [part["line"] for part in row["closed"]] + ([f"+ {row['earlier']} earlier parts"] if row["earlier"] else [])


def lines(tasks, width=None):
    """The board as text, every row unfolded: a row's title and status lines, then what the pane folds under it, each wrapped to WIDTH."""
    for row in rows(tasks, width):
        room = None if width is None else width - max(cells(row["guide"]), cells(row["pad"]))
        head = heading(row, width)
        yield row["guide"] + head["title"][0]
        yield from (row["pad"] + line for line in head["title"][1:] + head["status"] + head["notes"])
        yield from (row["pad"] + line for detail in details(row) for line in wrap(detail, room))


def check(tasks):
    """Per width, whether the rows fit: no line wider than the width."""
    for width in WIDTHS:
        text = list(lines(tasks, width))
        widest = max(map(cells, text), default=0)
        capped = sum(bool(row["home"]) for row in rows(tasks, width))
        yield f"width {width}: {len(text)} lines, widest {widest}, capped {capped}, " + (f"breaks: a line is {widest} cells wide" if widest > width else "fits")
