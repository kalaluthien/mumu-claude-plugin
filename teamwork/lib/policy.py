"""The team's work policy as values: what a new model, price or way of working would change, each in this one place. references/policy.md holds the same policy as
prose and repeats no value of this file; `use-session.py policy` prints them all. To change policy, edit or replace this file, that one or a module it names, and nothing else. Only values, no logic but two counts that follow the cores: a swap of this file changes no other.
A broken or missing file stops none of the hook's denials or blocks, and a file that lacks a value stops each command before it acts,
but for the verbs of `route-event.py`, which go on.
Nothing checks a value's sense: each number is whole and 1 or more, `LIVE_RUNS` alone also 0. A cap or a limit of 0 is reached at once, so its rule asks, refuses, times
out or deletes every time; a least or a count to show of 0 turns its rule off. A word in place of a number ends most commands that read it in an error, what they did before that
standing, and may pass on unread, as `COMPACT_WINDOW` does to claude."""
import os

# --- models

TIERS = {"open": "fable", "deep": "opus", "mid": "sonnet", "light": "haiku"}  # each tier's model, the hardest work first
CLEAR_TIERS = ("mid", "light")  # those a worker runs at only when its task names each file and the check
MANAGER = ("opus", "low")  # the model and effort every manager runs at
# dollars a million tokens of (input, cache read, output) cost by the public list, by the start of a model's name, the longest that fits; a cache write costs 1.25 times the input for
# five minutes and 2 times for an hour (platform.claude.com/docs/en/about-claude/pricing, 30 December 2026). Left out: a Haiku 5.5 prompt over 100,000 tokens costs five times its row. A subscription pays none of it: it only weighs one reply against another
PRICES = {"claude-fable-5-2": (8, 0.2, 40), "claude-fable-5-1": (10, 0.25, 50), "claude-fable": (10, 1, 50), "claude-opus-5-": (4, 0.2, 20), "claude-opus": (5, 0.5, 25),
          "claude-sonnet-5-": (2, 0.1, 10), "claude-sonnet-5": (2, 0.2, 10), "claude-sonnet": (3, 0.3, 15), "claude-haiku-5-5": (0.1, 0.01, 0.5), "claude-haiku": (1, 0.1, 5)}
COMPACT_WINDOW = 250000  # tokens at which a worker compacts where the owner chose no other

# --- the team

LIVE_WORKERS = 6
QUEUE = 3  # tasks one worker holds that each wait on a task, from which its queue is worth rebalancing
# percent of its last `hours` a worker worked itself: from `busy` its tasks not begun may move, to `spare` it has time for one; of 107 such shares measured
# on 22-23 December 2026 one in ten was 49 or more, and half were 27 or less
UNEVEN = {"hours": 2, "busy": 50, "spare": 30}
LIMITS = {"stuck": 900, "slow": 3600, "close_wait": 3600, "batch": 300, "turn": 3600, "midway": 10800, "look": 10800}  # seconds, each a default the heartbeat's environment may override
WEEK_BOUND = 99  # percent of the week's usage at which the team starts nothing and stops at a sound point
# from `near` percent each worker saves its work; the rest are seconds: how often the week is read anew, sooner `renewed_near`, since six workers used up to 2% an hour, how long
# one `renewal` may run, 40 to 62 seconds at a load of 23 and 173 at one of 54, and how old a reading is still `trusted`
WEEK = {"near": 95, "renewed": 1800, "renewed_near": 300, "renewal": 280, "trusted": 7200}
# how a forecast reads the past: the tasks closed in the last `days`, `least` of them; on 108 tasks of 22-29 December 2026 a longer past held no more true times
FORECAST = {"days": 7, "least": 8}
RETURN_DAYS = 7  # days since its last session ended, past which a manager starts anew instead of resuming it
HELD_DAYS = 7  # days a closed worker's landed work stays held, to be brought back, before a later close deletes it
# a look at where the team's last `hours` went, as often as `LIMITS` says: the larger of redo and the line is named when it took `share` percent of a team of `team` hours or more, and again only `grown` points higher;
# chosen on two days of one project, 24 and 25 December 2026, and tried unchanged on 9.8 days of two
LOOK = {"hours": 3, "share": 30, "grown": 10, "team": 4}
# when the machine is short, tried on the loads of 24 to 30 December 2026: from `load` percent of a core for each core over five minutes, a program of no session that holds `held` percent of the memory, less than `disk` percent of
# the disk free or `left` hours until none is, `processes` percent of the most a person may run, or `battery` percent left with the power off. It is read every `every` seconds, its folders every `sizes`; what was told
# is forgotten after `calm` seconds without want. A reading keeps the `kept` largest programs, and an alert names `shown`
MACHINE = {"load": 400, "held": 50, "disk": 7, "left": 3, "processes": 80, "battery": 30, "every": 120, "sizes": 21600, "calm": 1800, "kept": 8, "shown": 3}
# a sweep starts with `start` checks at once, and every `every` seconds runs one more while the loads of one and five minutes are below `up` percent of a core for each core, one fewer above `down` (owner, 30 December 2026)
PACE = {"start": max(1, os.sysconf("SC_NPROCESSORS_ONLN") // 5), "every": 600, "up": 150, "down": 300}
KEPT_SECONDS = 86400  # how long the pane shows a choice made alone once a judge kept it or its correction landed
JOIN = 8  # tasks filed within an hour, from which those that cover a same file are named to join
BATCHED = {"report", "event"}  # record kinds that wait for a batch; every other kind wakes the worker at once

# --- checks and rounds

WHOLE_MACHINE = "machine"  # the resource whose turn a whole check or a release build of any repository holds
TURN_NICE = 10  # how far a turn's command gives way to the person's own work
RUNNER_PLACES = max(2, os.sysconf("SC_NPROCESSORS_ONLN") * 2 // 5)  # 4 on 10 cores: fixture runners and criterion checks outside a whole check's turn that run at once over the machine
RUNNER_NICE = 19  # how far they give way, behind TURN_NICE, so they fill what the check leaves idle
TURN_SECONDS = 7200  # a turn's command that had more of its own time, as lib/own_time.py counts it, is stopped, so the next in line gets the resource
CHECK_SECONDS = 900  # a check that had more of its own time fails
# a check whose processes together hold more than this percent of the machine's memory fails; of the readings of six hours on 31 December 2026, on 16 GB, no Rust build held over 2.0 GB and no whole check over 2.5,
# while a test that looped without end went from 10 to 33 GB in eight minutes
CHECK_MEMORY = 50
MEND_SECONDS = 1800  # how long the waiting merges hold for the mend of a base fault
LIVE_RUNS = 4  # live sessions a task's checks may start
WHOLE_CHECK = "check-repository.py"  # the costly check no criterion may run
CRITERIA = 5  # criteria of one task
SAME_FAILS = 2  # fails of one criterion with the same output at which its worker asks the manager
FIX_VERDICTS = 4  # the `fix` verdicts on one task at which its worker asks the manager

# --- words: the live board's plain lines ran to 20 words, and a second `,` `;` or `:` joined a further idea in every dense one

TITLE_CHARS = 40
SENTENCE_WORDS = 20
SENTENCE_MIN_WORDS = 5
SENTENCE_BREAKS = 1
STEERING_WORDS = 100  # the steering lines of one worker prompt; urls do not count
EARLIER_DECISIONS = 5  # decisions shown to a worker that stops on a question, the newest first

# --- cues for habits, said by the hook

# said as a report arrives, since the same rule kept in memory is not recalled while the reply is written
CLAIMS = ("Before you pass on what a report, message or document says (a state, version, cause, fix, or where to find or how to do something), open the thing it is about "
          "(the file, log, commit, device or live system), unless you read it since it last changed. State what you read there plainly, with no caveat. "
          "Call what you could not open unchecked, in a few words that name whose claim it is.")
GO_ON = "Take its next step; stop again only while a subagent, a check or your manager has it."

# --- the values the owner set, each with the number of the task that keeps their words; only their word changes one

OWNER = {"LIVE_WORKERS": 1582, "MANAGER": 1522, "RETURN_DAYS": 1922, "WEEK_BOUND": 1924}
