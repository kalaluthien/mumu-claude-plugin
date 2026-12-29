"""What the work will take, read from what Claude Code keeps: the week's usage, how it stands beside the owner's bound, and the lines that stop a team there and send it on after the reset.
A week that cannot be read stops nothing."""
import contextlib
import dataclasses
import datetime
import enum
import json
import os
import re
import signal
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
    `held` back, with how many polls it stood, since `rules` says some lines once only."""
    full: bool = False
    resets: float | None = None
    held: dict = dataclasses.field(default_factory=dict)


def go_on(manager, lines, told):
    """LINES, then those held back that were due once only, then the line that ends a stop, after which TOLD holds none. One that stood longer and is not in LINES was settled meanwhile."""
    once = [line for line, polls in told.held.items() if polls == 1 and line not in lines]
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
        for line in filter(ASKS_WORK.match, lines):
            told.held[line] = told.held.get(line, 0) + 1
        return [*(line for line in lines if not ASKS_WORK.match(line)), said]
    if stands == Stand.NEAR and not manager:
        return [*lines, f"near: the week's usage passed {near}% and the team stops at {bound}%: commit what you have, `comment` your next act on your task, and go on; do both again at each sound point, "
                        "since the limit may cut you off"]
    if stands == Stand.UNREAD and manager and failed:
        return [*lines, f"unread: the week's usage cannot be read, so nothing stops the team at {bound}%; work goes on; `claude -p /usage` shows whether Claude Code still tells it"]
    return lines
