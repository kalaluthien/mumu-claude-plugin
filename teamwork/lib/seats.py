"""The team's seats: each session the board and the kept session names expect, and whether it lives, worked out afresh on each call from the board's holders, the
names Claude Code sessions kept, their transcripts and processes, since herdr forgets a name, or all of them, over a restart. It keeps no record of its own."""
import dataclasses
import pathlib
import time

import agent
import model
import policy
import rules
import session



@dataclasses.dataclass(frozen=True)
class Seat:
    """`state` is `back`; `unnamed`, live where herdr lists its session with no name; `missing`, ended and resumable; `ended`, with no way to resume it; `awaited`, holding work given to
    a session yet to start; or `unsure`, when the signs of it disagree, which `signs` tells, since a guess has named the wrong session. `bare` says a live one was resumed without the
    options of its role; `row` is herdr's, `last` the session to resume, `lives` whether any sign shows a session of it alive, `starting` a `claude` of its name with nothing said yet, `wanted` whether a task or a live session expects it, `asked` (task, seconds) of each open question of its name."""
    name: str
    state: str
    tasks: tuple = ()
    row: dict = None
    last: agent.Session = None
    bare: bool = False
    lives: bool = False
    starting: bool = False
    wanted: bool = True
    signs: tuple = ()
    asked: tuple = ()


def given_since(task, name):
    """When TASK, which NAME holds today, was first given to it with no other worker since, in seconds; None when NAME does not hold it. So a pause and a resume keep the day a session that ended meanwhile knew."""
    since, held = None, ()
    for _, fields, comment in model.records(task):
        if "holders" in fields:
            held = fields["holders"]
            since = (since or comment["created"]) if name in held else None if set(held) - {model.PARK_HOLDER} else since
    return model.seconds(since) if since and name in held else None


def role(name):
    return model.role_of((name or "").removesuffix("-next"))


def holders(tasks):
    return {name for task in tasks for name in (model.holder_values(task) or [()])[-1] if role(name)}


def unresumable(name, last):
    """Why the session LAST of NAME cannot be resumed with the options of its role, else None."""
    if not last.folder or not pathlib.Path(last.folder).is_dir():
        return f"its folder {last.folder} is gone"
    if role(name) == model.Role.WORKER:
        if None in (last.model, last.effort):
            return "its transcript names no model and effort"
        if last.manager is None:
            return "its transcript names no manager, so its workspace is unknown"


class Team:
    """The sessions of the checkout ROOT beside those herdr LISTED: who a name's session is, whether it still runs and whose repository it is of."""

    def __init__(self, root, listed):
        self.root, self.listed = root, listed
        self.kept, self.processes = agent.last_sessions(root), agent.processes()
        self.unkept = [each for each in self.processes if agent.transcript_of(each.session) is None or agent.kept_name(each.session) is None]

    def sessions(self, name):
        """{id: the session} of each kept under NAME, one after a `/clear` with those before it, which tell what it was started with."""
        found, each = {}, self.kept.get(name)
        while each:
            found[each.id], each = each, each.earlier
        return found

    def runs(self, name):
        """Each process that shows a sign of being NAME's: its session is kept under it, or no kept name or transcript tells whose it is and it was started by that name or to resume such a session."""
        ids, after = self.sessions(name), lambda process, option: next((value for word, value in zip(process.words, process.words[1:]) if word == option), None)
        return [each for each in self.processes if each.session in ids] + [each for each in self.unkept if each.session not in ids and (
            after(each, "--resume") in ids or after(each, "--name") == name and each.folder and agent.inside(each.folder, self.root))]

    def stranger(self, row, name):
        """Whose session herdr's ROW shows when it is not NAME's, in words, else None; one no transcript or kept name tells is taken for NAME's."""
        own, called = agent.session(shown(row)), agent.kept_name(shown(row))
        if own and own.folder and not agent.inside(own.folder, self.root):
            return f"a session of another repository, in {own.folder}"
        return f"a session kept as {called}" if called not in (None, name) else None

    def seat(self, name, tasks=(), wanted=True):
        """NAME's seat, with those of the open TASKS it holds; a project has one manager, so of one and its successor a gone one is `unsure` while the other lives or ended later."""
        own = self.alone(name, tasks, wanted)
        if role(name) != model.Role.MANAGER or own.state not in ("missing", "ended", "awaited") or own.state == "awaited" and own.tasks:
            return own
        other = self.alone(pair(name))
        if other.lives or other.last and not unresumable(other.name, other.last) and other.last.wrote > (own.last.wrote if own.last else 0):
            return dataclasses.replace(own, state="unsure", signs=(f"{past(own)}, and {other.name} {'lives' if other.lives else 'ended later'}, while a project has one manager",))
        return own

    def alone(self, name, tasks=(), wanted=True):
        """NAME's seat by its own signs, whatever its predecessor or successor does; only one row, with at most the one process it shows, or no sign at all, decides."""
        held, last, ids, runs = [task for task in tasks if rules.holds(task, name)], self.kept.get(name), self.sessions(name), self.runs(name)
        rows = [(row, self.stranger(row, name)) for row in self.listed if row.get("name") == name or shown(row) in ids  # or a session cleared just now, with a name but no transcript
                or agent.kept_name(shown(row)) == name and not agent.transcript_of(shown(row)) and agent.inside(row.get("cwd"), self.root)]
        ours = [row for row, stranger in rows if not stranger]
        asked = tuple((task["number"], model.seconds(question["ask"]["created"])) for task in tasks for question in model.open_questions(task)
                      if model.same_name(question["ask"]["author"], name))  # a successor signs as it was started
        seat = Seat(name, "unsure", tuple(task["number"] for task in held), last=last, asked=asked, wanted=wanted, lives=bool(ours or runs), starting=bool(runs) and not rows and not any(agent.transcript_of(each.session) for each in runs))
        if len(rows) == len(ours) == 1 and len(runs) < 2 and all(shown(ours[0]) in (None, each.session) for each in runs):
            row = ours[0]
            process = next((each for each in self.processes if shown(row) and each.session == shown(row)), next(iter(runs), None))
            runs_now = shown(row) or process and process.session
            if row.get("name") == name or not row.get("name") and process:
                return dataclasses.replace(seat, state="back" if row.get("name") else "unnamed", row=row, last=ids.get(runs_now) or agent.session(runs_now) or last, bare=bool(process and agent.bare(process.words)))
        if not rows and not runs:
            if last is None or held and all(given_since(task, name) > last.wrote for task in held):  # the hold is for a session yet to start, not the one that ended before it
                return dataclasses.replace(seat, state="awaited")
            return dataclasses.replace(seat, state="ended" if unresumable(name, last) else "missing")
        signs = [f"herdr lists {stranger or 'it'} in pane {row.get('pane_id')} {'as ' + row['name'] if row.get('name') else 'with no name'}" for row, stranger in rows]
        signs += [f"a `claude` of it runs as pid {each.pid}" + (" without its role's limits" if agent.bare(each.words) else "")
                  + ("" if any(shown(row) == each.session for row, _ in rows) else ", in no pane herdr lists") for each in runs]
        return dataclasses.replace(seat, signs=(*signs, *([past(seat)] if last and not seat.lives else [])))

    def live(self, name):
        """herdr's row of NAME when it is live beyond doubt, else None."""
        seat = self.alone(name)
        return seat.row if seat.state == "back" else None

    def look(self, tasks, names=()):
        """The seats of the team, managers first, and those of NAMES: each holder of TASKS, each live session, their managers, and, not `wanted`, every other manager that was kept,
        however long ago it ended, since nothing on disk tells one that was closed from one that went down with herdr."""
        live = {name for name in self.kept if self.runs(name)} | {row.get("name") for row in self.listed if (own := agent.session(shown(row))) and agent.inside(own.folder, self.root)}
        found = {name: self.seat(name, tasks) for name in {*holders(tasks), *names, *live} if role(name)}
        for name in {each.last.manager for name, each in found.items() if role(name) == model.Role.WORKER and each.last and each.last.manager} - found.keys():
            found[name] = self.seat(name, tasks)
        expected = set(found)
        for name in {name for name in self.kept if role(name) == model.Role.MANAGER} - expected:
            found[name] = self.seat(name, tasks, pair(name) in expected)
        return sorted(found.values(), key=lambda each: (role(each.name) != model.Role.MANAGER, each.name))


def pair(name):
    """The successor of the manager NAME, or the one it succeeds."""
    return name.removesuffix("-next") if name.endswith("-next") else f"{name}-next"


def past(seat):
    return f"its session ended {time.strftime('%Y-%m-%d %H:%M', time.localtime(seat.last.wrote))}" if seat.last else "no session of this name was kept"


def returning(seat):
    """(whether the ended manager of SEAT starts anew, the facts of its last session with the row that decides), by the rule references/succession.md states: the first row that fits."""
    ending, last, gone = seat.last.ending, seat.last, unresumable(seat.name, seat.last)
    asked = [f"#{number}" for number, at in seat.asked if not ending.began or rules.parse_time(ending.began).timestamp() - 1 <= at]
    if gone:
        anew, row = True, f"it cannot be resumed, as {gone}"
    elif ending.cut_off or asked:
        anew, row = False, f"it ended in the middle of its work: {ending.cut_off}" if ending.cut_off else f"its question on {' '.join(asked)} waits for an answer"
    elif time.time() - last.wrote > policy.RETURN_DAYS * 86400:
        anew, row = True, f"it ended more than {policy.RETURN_DAYS} days ago"
    else:
        anew, row = False, f"it had finished its work and ended no more than {policy.RETURN_DAYS} days ago"
    return anew, f"session {last.id} last wrote {time.strftime('%Y-%m-%d %H:%M', time.localtime(last.wrote))}; by the rule it {'starts anew' if anew else 'is resumed'}, since {row}"


def last_manager(name, team, tasks):
    """The seat whose session wrote last as the manager NAME or its pair, None when none was kept."""
    own, other = team.seat(name, tasks), team.alone(pair(name), tasks)
    seat = own if own.last and own.state != "unsure" else other
    return seat if seat.last else None


def told(seat):
    """What the manager tells the owner of the worker of SEAT, ended while it held a task and brought back; read before it is, since its transcript then goes on."""
    ending = seat.last.ending
    died = [*(["its last turn"] if ending.cut_off and "turn" in ending.cut_off else []), *ending.died]
    return model.line(f"{seat.name} is back with {' '.join(f'#{number}' for number in seat.tasks)}, {past(seat)}; their word to hold one parks it by `stop-work.py pause <task> --owner-said <file>`;") + f" died: {', '.join(map(model.quote, died)) or 'nothing'}"


def shown(row):
    """The id of the session herdr's ROW shows, None when it gives none."""
    return (row.get("agent_session") or {}).get("value")


def lost(tasks, listed, root):
    """{name: its line of `described`} of each holder of the open TASKS that is not live under its name in the checkout ROOT; the line is None for one whose session never had
    the work, so that its task is routed though a tab's label names it, and one that starts now is left out."""
    if not (held := holders(tasks)):
        return {}
    team = Team(root, listed)
    found = [team.seat(name, tasks) for name in held]
    return {each.name: None if each.state == "awaited" else described(each) for each in found if each.state != "back" and not each.starting}


def limits(name):
    return f"its role's limits (`--disallowedTools {agent.TOOLS_OFF[role(name)]}`)"


def described(seat):
    """One line on SEAT: its state, lost limits first, then what to do."""
    name, holds = seat.name, f" and holds {' '.join(f'#{number}' for number in seat.tasks)}" if seat.tasks else ""
    act, anew = f"run `use-session.py restore {name}`", "route its work anew" if role(name) == model.Role.WORKER else "start it anew by `use-session.py start`"
    bare = f"it runs without {limits(name)}, its model and its settings, so it can do more than its role allows; " if seat.bare else ""
    ended = past(seat)
    if seat.state == "missing" and role(name) == model.Role.MANAGER:
        ended, act = returning(seat)[1], f"run `use-session.py start {name}`, which does so"
    return f"{'bare' if seat.bare else seat.state} {name}: {bare}" + {
        "back": f"it is live{holds}" + (f"; to restart it with them once it is idle, {act}" if seat.bare else ""),
        "unnamed": f"it runs{holds}, but herdr lost its name; {act}",
        "unsure": f"{'; '.join(seat.signs)}{holds}; find out which sign is right before you start, close or message one of this name",
        "missing": f"{ended}{holds}{'' if seat.wanted else ', and no task or live session expects it'}; {act}",
        "ended": f"{ended}{holds}, and cannot be resumed, since {seat.last and unresumable(name, seat.last)}; {anew}",
        "awaited": f"{ended}{', before it was given this work' if seat.last else ''}{holds}; {anew}"}[seat.state]


def empty_pane(seat, workspace):
    """The pane herdr kept for SEAT with nothing in it but a shell in its folder, in WORKSPACE when one is given; None when there is none."""
    if (panes := session.panes()) is None:
        raise RuntimeError("herdr gave no list of panes")
    return next((pane for pane in panes if pane.get("label") == seat.name and not pane.get("agent") and workspace in (None, pane.get("workspace_id"))
                 and pathlib.Path(pane.get("cwd") or "/").resolve() == pathlib.Path(seat.last.folder).resolve()), None)
