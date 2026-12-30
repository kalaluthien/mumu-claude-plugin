"""What the work will take, read from what Claude Code keeps: the week's usage, how it stands beside the owner's bound, and the lines that stop a team there and send it on after the reset.
A week that cannot be read stops nothing."""
import contextlib
import dataclasses
import datetime
import enum
import json
import os
import random
import re
import signal
import statistics
import subprocess
import tempfile
import time

import agent
import model
import policy


@dataclasses.dataclass(frozen=True)
class Week:
    """The `percent` of the week used, when it `resets` and when Claude Code `read` it, both in seconds since the epoch."""
    percent: float
    resets: float
    read: float


class Stand(enum.Enum):
    """How the week stands: `UNREAD` when no reading tells, `OPEN` below the bound, `NEAR` it, or `FULL`."""
    UNREAD, OPEN, NEAR, FULL = range(4)


def kept_week():
    """The `Week` Claude Code last kept, None when it kept none this code can read."""
    try:
        kept = json.loads(agent.state_file().read_text())["cachedUsageUtilization"]  # relies on claude: `cachedUsageUtilization` and the names below
        week = kept["utilization"]["seven_day"]
        percent = week.get("utilization_precise")
        found = Week(float(week["utilization"] if percent is None else percent), datetime.datetime.fromisoformat(week["resets_at"]).timestamp(), kept["fetchedAtMs"] / 1000)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None
    return found if 0 <= found.percent < float("inf") else None


def stand(week, now):
    """How WEEK stands at NOW. Past its reset it tells nothing of the new week but that it began, so work goes on; one read too long ago tells nothing."""
    if week is None or now - week.read >= policy.WEEK["trusted"]:
        return Stand.UNREAD
    if now >= week.resets or week.percent < policy.WEEK["near"]:
        return Stand.OPEN
    return Stand.FULL if week.percent >= policy.WEEK_BOUND else Stand.NEAR


def full():
    """The week when it stands at the bound now, else None, as also under a broken policy file, which stops none of the hook's blocks."""
    week = kept_week()
    with contextlib.suppress(AttributeError):
        return week if stand(week, time.time()) == Stand.FULL else None


class Renewal:
    """Has Claude Code read the week anew, in a process of its own, since the call takes most of a minute, and more on a busy machine."""

    def __init__(self):
        self.process, self.began, self.failed = None, 0.0, False

    def poll(self, week, now):
        """Start a call when WEEK is old enough and none runs; `failed` then says whether the last one that ended, or ran too long, left the week unread."""
        if self.process:
            if self.process.poll() is None and now - self.began < policy.WEEK["renewal"]:
                return
            with contextlib.suppress(ProcessLookupError, PermissionError):  # one that ended may have left a child
                os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()
            self.process, self.failed = None, stand(week, now) == Stand.UNREAD
        span = policy.WEEK["renewed_near" if week and week.percent >= policy.WEEK["near"] else "renewed"]
        # a config folder with no such file has no login to ask with
        if now - max(self.began, week.read if week else 0) >= span and agent.state_file().exists():
            self.began = now
            with contextlib.suppress(OSError):
                self.process = subprocess.Popen(agent.READ_USAGE, cwd=tempfile.gettempdir(), start_new_session=True,
                                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# the lines that ask for work, which a full week holds back: by their first words, or, for one that opens with a session's name, by the act it asks
ASKS_WORK = re.compile(r"(route|idle|rebalance|order|upkeep|start|midway) |.*(route its work anew|`use-session\.py restore )")


@dataclasses.dataclass
class Told:
    """What one heartbeat said of the week: whether it stood `full`, and when the week that came near the bound `resets`, None once a `go on` line followed; and each line it
    `held` back, with how many polls in a row it stood, 0 for one said once and gone, since `rules` says some lines once only."""
    full: bool = False
    resets: float | None = None
    held: dict = dataclasses.field(default_factory=dict)


def go_on(manager, lines, told):
    """LINES, then those held back that were due once only, then the line that ends a stop, after which TOLD holds none. One that stood longer and is not in LINES was settled meanwhile."""
    once = [line for line, polls in told.held.items() if polls < 2 and line not in lines]
    told.full, told.resets, told.held = False, None, {}
    return [*lines, *once, (f"go on: the week's usage was reset, fell below {policy.WEEK_BOUND}% or can no longer be read: " +
            ("bring back each session `use-session.py restore` prints as missing, route what waited, and resume what was paused until the reset; each live worker is told by itself" if manager else
             "take up the next act your task notes, and start again what the limit cut off, such as your runs, turns and subagents"))]


def over(stands, now, told):
    """Whether the stop or warning TOLD holds is over at NOW, by how the week STANDS."""
    return told.full and stands != Stand.FULL or told.resets and (now >= told.resets or stands == Stand.OPEN)


def alone(week, now, told):
    """The lines of a manager with no team at NOW: work it paused near the end of WEEK resumes once that is over, though no team was there to hear of it."""
    stands = stand(week, now)
    if over(stands, now, told):
        return go_on(True, [], told)
    if stands in (Stand.NEAR, Stand.FULL):
        told.resets = week.resets
    return []


def bounded(lines, manager, week, now, told, failed=False):
    """LINES of a heartbeat, a manager's or a worker's, as WEEK lets them stand at NOW, with the line of the week itself, by what it TOLD before; FAILED says a renewal left the week unread."""
    bound, near = policy.WEEK_BOUND, policy.WEEK["near"]
    stands = stand(week, now)
    if over(stands, now, told):
        return go_on(manager, lines, told)
    if stands in (Stand.NEAR, Stand.FULL):
        told.resets = week.resets
    if stands == Stand.FULL:
        told.full = True
        reset = f"the week's usage reached {bound}% and resets at {model.stamp(round(week.resets / 60) * 60)}"
        said = (f"full: {reset}: start nothing and hand out nothing; each live worker is told to stop at its next sound point; tell the owner both; a `go on` line comes after the reset" if manager else
                f"full: {reset}: stop at your next sound point, a judged or committed change: end what you still run, `comment` your next act on your task, and end your turn; a `go on` line comes after the reset")
        told.held = {**{line: 0 for line, polls in told.held.items() if polls < 2}, **{line: told.held.get(line, 0) + 1 for line in lines if ASKS_WORK.match(line)}}
        return [*(line for line in lines if not ASKS_WORK.match(line)), said]
    if stands == Stand.NEAR and not manager:
        return [*lines, f"near: the week's usage passed {near}% and the team stops at {bound}%: commit what you have, `comment` your next act on your task, and go on; do both again at each sound point, "
                        "since the limit may cut you off"]
    if stands == Stand.UNREAD and manager and failed:
        return [*lines, f"unread: the week's usage cannot be read, so nothing stops the team at {bound}%; work goes on; `claude -p /usage` shows whether Claude Code still tells it"]
    return lines


# --- what a task took, kept in its record as it closes, since its worker's transcripts go

STAGES = {"held": "being built", "filed": "in review", "approved": "being merged"}  # each stage a task reaches in turn, in the words a goal is told by


def reached(task, changes, reopened=None):
    """{stage: when TASK last reached it, in seconds}, by its first holder and the newest of CHANGES, those citing it, none before it was REOPENED; empty when no worker held it.
    An abandoned change tells nothing, nor does a landed one of a task still open, which goes on after it, as one reopened does, so it builds again."""
    held = [model.seconds(record["created"]) for record in task["comments"] if set(record["fields"].get("holders") or ()) - {model.PARK_HOLDER}]
    if not held:
        return {}
    start = max(held[0], model.seconds(reopened) if reopened else 0)
    closed = task.get("closedAt")
    end = model.seconds(closed) if closed else float("inf")
    filed = [change for change in changes if (change["state"] == "OPEN" or closed and change.get("mergedAt")) and start <= model.seconds(change["createdAt"]) < end]
    if not filed:
        return {"held": start}
    newest = max(filed, key=lambda change: change["number"])
    found = {"held": start, "filed": model.seconds(newest["createdAt"])}
    judged = [verdict for verdict in newest["verdicts"] if verdict.get("at")]
    if judged and judged[-1]["verdict"] == model.Verdict.APPROVE:
        found["approved"] = model.seconds(judged[-1]["at"])
    return found


def dollars(name, tokens):
    """The price of a reply of the model NAME by its TOKENS, as `agent.replies` gives them, since tokens of several models and kinds do not add up; 0 for a model `policy.PRICES` does not know, such as an error's reply."""
    known = max((start for start in policy.PRICES if name.startswith(start)), key=len, default=None)
    if known is None:
        return 0.0
    fresh, cached, out = policy.PRICES[known]
    return sum(count * price for count, price in zip(tokens, (fresh, cached, fresh * 1.25, fresh * 2, out))) / 1e6


def spent(replies, since=0.0, until=float("inf")):
    return sum(dollars(name, tokens) for at, name, tokens in replies.values() if since < at <= until)


def percent_dollars(week, now):
    """The dollars all of this machine's sessions spent per percent of WEEK, None while under one percent is used or the reading is old, since a rounded percent then tells too little."""
    if stand(week, now) == Stand.UNREAD or week.percent < 1:
        return None
    since = week.resets - 7 * 86400
    return round(spent(agent.replies(agent.transcripts(None, since), since), until=week.read) / week.percent, 2) or None


def took(at, closed, replies, rate):
    """What a task that reached each stage AT and CLOSED took from each on, as its record keeps it: the hours, the dollars of its workers' REPLIES, left out when none is left to read, and RATE, the dollars a percent of the week stood for."""
    found = {"hours": {stage: round((closed - since) / 3600, 3) for stage, since in at.items()}}
    costs = {stage: round(spent(replies, since, closed), 2) for stage, since in at.items()}
    return {**found, **({"dollars": costs} if costs["held"] else {}), **({"percentDollars": rate} if rate else {})}


# --- what a goal still takes, from what like past tasks took from the same stage

LEVELS = (0.1, 0.9)
DRAWS = 1000


@dataclasses.dataclass(frozen=True)
class Past:
    """A task that `closed`, with the `hours` and `dollars` it took from each stage on, by stage, and the dollars a `percent` of the week stood for then, None when unknown."""
    closed: float
    hours: dict
    dollars: dict
    percent: float | None


@dataclasses.dataclass(frozen=True)
class Task:
    """An open task with no parts: its `workers`, the `stage` it last reached and `since` when, the open tasks it `waits` on, those of them `outside` the goal it is told for, and whether it is `parked`, so that only a person can move it."""
    number: int
    workers: tuple
    stage: str
    since: float
    waits: tuple
    parked: bool
    outside: tuple = ()


def bounds(values, levels=LEVELS):
    """The LEVELS quantiles of VALUES, between two neighbours in proportion."""
    ordered = sorted(values)

    def at(level):
        position = (len(ordered) - 1) * level
        low = int(position)
        return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (position - low)
    return tuple(map(at, levels))


def like(past, stage, before):
    """The tasks of PAST that passed STAGE and closed in the days `policy.FORECAST` counts BEFORE a moment; empty when too few did."""
    found = [task for task in past if stage in task.hours and before - policy.FORECAST["days"] * 86400 <= task.closed < before]
    return found if len(found) >= policy.FORECAST["least"] else []


def usual(past, task, now):
    """The hours TASK usually still takes, by the median of what like PAST tasks took from its stage; None when too few tell, below 0 when it already took longer."""
    known = like(past, task.stage, now)
    return statistics.median(one.hours[task.stage] for one in known) - (now - task.since) / 3600 if known else None


def share(past, tasks, now, seed=0):
    """The (low, high) dollars TASKS still take together, None when one of them has too little past: a bootstrap over whole past tasks, never a sum of bounds. Each draws from those that took longer than it has, or from all when none did."""
    left = []
    for task in tasks:
        known = [one for one in like(past, task.stage, now) if task.stage in one.dollars]
        if len(known) < policy.FORECAST["least"]:
            return None
        left.append([one.dollars[task.stage] for one in known if one.hours[task.stage] > (now - task.since) / 3600] or [one.dollars[task.stage] for one in known])
    generator = random.Random(seed)
    return bounds([sum(map(generator.choice, left)) for _ in range(DRAWS)]) if left else None


def rate(past):
    """The dollars a percent of the week stood for at the newest close that tells, None when none does."""
    return max(((task.closed, task.percent) for task in past if task.percent), default=(0, None))[1]


# --- the words the pane and `use-board.py estimate` say it in


def time_words(hours):
    """HOURS, as `usual` gives them, as the end of a goal's line; empty for None."""
    if hours is None:
        return ""
    minutes = max(10, round(hours * 6) * 10)
    return " · longer than usual" if hours <= 0 else f" · usually {f'{minutes} min' if minutes < 60 else f'{round(hours)} h'} left"


def goal_words(tasks, past, now):
    """Where a goal stands by TASKS, its open ones: of those that can go on, the one that usually still takes the longest, named when it is not alone, one of unknown time first and one past its time last; else what they wait for outside the goal, or that it is parked."""
    moving = [task for task in tasks if not task.waits and not task.parked]
    if not moving:
        waits = sorted({wait for task in tasks if not task.parked for wait in task.outside})
        return f"after {' '.join(f'#{number}' for number in waits)}" if waits else "parked"
    left, _, task = max(((usual(past, task, now), -task.number, task) for task in moving), key=lambda one: (one[0] is None, one[0] or 0, one[1]))
    stage = STAGES[task.stage] if task.workers or task.stage != "held" else "not started"
    return (f"#{task.number} " if len(tasks) > 1 else "") + stage + time_words(left)


def week_share(past, tasks, week, now):
    """The share of WEEK that TASKS, every open one, still take; empty when unknown."""
    percent, costs = rate(past) if stand(week, now) != Stand.UNREAD else None, share(past, tasks, now)
    return f"{costs[0] / percent:.1f}–{costs[1] / percent:.1f}%" if percent and costs else ""


def week_words(week, now, share=""):
    """The pane's line for WEEK, with the SHARE of it the open goals take, when known."""
    stands = stand(week, now)
    if stands == Stand.UNREAD:
        return "The week's usage cannot be read, so no share of it is shown."
    reset = time.strftime("%a %H:%M", time.localtime(round(week.resets / 60) * 60))
    used = [f"A new week began {reset}, its usage not read yet"] if now >= week.resets else [f"Week {week.percent:.1f}% used", f"resets {reset}"]
    return " · ".join(used + [f"open goals take {share}"] * bool(share) + ["nothing new starts"] * (stands == Stand.FULL))
