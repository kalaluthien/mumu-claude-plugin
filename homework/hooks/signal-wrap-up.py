#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask for a wrap-up at a stop, with a sentence of counts the wrap-up skill routes on.

usage: signal-wrap-up.py                        the Stop hook: its payload on stdin;
                                                HOMEWORK_WRAP_UP=off silences it and writes nothing
       signal-wrap-up.py <transcript|session>   print the sentence for a transcript's last stop
       signal-wrap-up.py outcome <home> <session> filed|empty
                                                report what a session's last asked wrap-up did
       signal-wrap-up.py dreamed <home>         start the memory count again, once a dream has ended

A dream rides on a lesson ask, since a dream alone rarely pays.
The memory count is the files of every memory folder modified since the last dream ended, or since the first stop that found no such time, so
reading one counts nothing and a write by any tool or command counts; a command that keeps an older modification time, such as `cp -p`, counts nothing.
That time and the lesson threshold are kept once per memory home, in `<home>.wrap-up.json` beside it,
so every plugin data folder reads the one count of the one memory folder; with no `autoMemoryDirectory` the
hook neither asks nor writes.
A stop, an outcome and a dream's end change that file one at a time, under a lock on `<home>.wrap-up.json.lock`, and replace it whole; a stop's
`git` call gets 10 s, since every other change waits on it.
Enabling the plugin for a project is the opt-in, so no arm step writes anything.
Every stop in a repository adds the dollars of its transcript's and its subagents' lines written since the previous stop to
`<main checkout>/.homework/cost-since-report.json`, which a cost report kept in `.homework/cost-reports/` starts again, and adds
`/.homework/` to the repository's `info/exclude`; the sentence says `cost report due` once that spend reaches HOMEWORK_COST_LIMIT
dollars (500) and HOMEWORK_COST_HOURS hours (24) passed since the last report or cue.
"""
import fcntl
import glob
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import cost  # noqa: E402
import memory_home  # noqa: E402
import transcript  # noqa: E402

FAILURE_POINTS = 2
CALLS_PER_POINT = 30
START, UP, DOWN, LOWEST, HIGHEST = 8.0, 1.0, 0.125, 6.0, 12.0
MEMORY_LIMIT = 8
FIRST_RETRO = 25
ASK_GAP = 3
SESSIONS_KEPT = 200  # asked and pending keep the newest sessions only, so the state file stays small
GIT_SECONDS = 10
TEMPLATE = (transcript.SIGNAL + " {failures} failed tool calls and {calls} tool calls since the last stop "
            "make {points:g} lesson points of {threshold:g}; this session's first retro {first}; {memory} memory files changed since the last "
            "dream, of {memory_limit}; cost report {cost}.")
ASK = " Run the wrap-up skill with this sentence before you stop."


def segment(entries):
    """Entries since the previous stop, a trailing stop entry dropped."""
    end = len(entries)
    while end and transcript.is_stop(entries[end - 1]):
        end -= 1
    start = next((i + 1 for i in range(end - 1, -1, -1) if transcript.is_stop(entries[i])), 0)
    return entries[start:end]


def toplevel(folder):
    """The repository's top folder and its common git folder, the second None when git gave only the first."""
    try:
        run = subprocess.run(["git", "-C", folder or ".", "rev-parse", "--show-toplevel", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=GIT_SECONDS)
    except subprocess.TimeoutExpired:
        return None, None
    lines = run.stdout.split("\n") if run.returncode == 0 else []
    return (lines[0].strip() or None) if lines else None, (lines[1].strip() or None) if len(lines) > 1 else None


def cost_cue(transcript_path, common, may_cue):
    """`due: ...` when this repository's spend since its last cost report passed the limit and hours, else `not due ...`; the spend is the
    main checkout's, shared by its worktrees."""
    if not common or not os.path.isdir(common):
        return "not counted"
    checkout = os.path.dirname(os.path.normpath(common)) if os.path.basename(os.path.normpath(common)) == ".git" else common
    subagents = glob.glob(os.path.join(glob.escape(transcript_path.removesuffix(".jsonl")), "subagents", "**", "*.jsonl"), recursive=True)
    try:
        spent, limit, due = cost.add(checkout, common, [transcript_path, *subagents], may_cue)
    except OSError:
        return "not counted"
    return f"{'due' if due else 'not due'}: ${spent:,.0f} spent in this repository since its last cost report, of ${limit:,.0f}"


def counts(entries):
    failures, calls = 0, 0
    for entry in segment(entries):
        calls += sum(1 for _ in transcript.blocks_of(entry, "tool_use"))
        for result in transcript.blocks_of(entry, "tool_result"):
            if not result.get("is_error"):
                continue
            failures += 1
    session = sum(len(transcript.blocks_of(entry, "tool_use")) for entry in entries)
    return {"failures": failures, "calls": calls, "session": session,
            "points": round(failures * FAILURE_POINTS + calls / CALLS_PER_POINT, 1)}


def changed_memory(since):
    """How many memory files have a modification time after SINCE, each real file once, since two memory folders may be one folder; an index is left
    out, since it only lists the others."""
    files = (path for pool in memory_home.pools() for path in glob.glob(os.path.join(glob.escape(pool), "*.md")))
    return len({os.path.realpath(path) for path in files if os.path.basename(path) != "MEMORY.md" and os.path.isfile(path) and os.path.getmtime(path) > since})


def bounded(threshold):
    return min(HIGHEST, max(LOWEST, threshold))


def state_file(home):
    return os.path.normpath(home) + ".wrap-up.json"


def load(home):
    """The saved state of a memory home, each key that is missing or of the wrong type taken from the defaults."""
    state = {"threshold": START, "dreamed": time.time(), "asked": {}, "pending": {}}
    try:
        with open(state_file(home), encoding="utf-8") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        saved = {}
    if isinstance(saved, dict):
        state.update((key, saved[key]) for key in state
                     if isinstance(saved.get(key), (int, float) if key in ("threshold", "dreamed") else type(state[key])))
    state["threshold"] = bounded(state["threshold"])
    return state


def save(home, state):
    for key in ("asked", "pending"):
        state[key] = dict(list(state[key].items())[-SESSIONS_KEPT:])
    written = state_file(home) + ".new"
    with open(written, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(written, state_file(home))  # so a reader, which takes no lock, never meets half a file


def lock(home):
    """Lock the memory home's state until the returned handle is dropped, so no change made between a load and its save is lost."""
    os.makedirs(os.path.dirname(state_file(home)), exist_ok=True)
    handle = open(state_file(home) + ".lock", "ab")
    fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def first_retro(found, asked):
    if asked:
        return "asked"
    return "due" if found["session"] >= FIRST_RETRO else f"at {found['session']} of {FIRST_RETRO} tool calls"


def sentence(found, threshold):
    return TEMPLATE.format(threshold=threshold, memory_limit=MEMORY_LIMIT, **found)


def hook():
    home = memory_home.home()
    if not home or os.environ.get("HOMEWORK_WRAP_UP") == "off":
        return 0
    payload = json.load(sys.stdin)
    entries = transcript.entries_of(payload.get("transcript_path") or "")
    if entries is None:
        return 0
    entrypoint = next((str(e["entrypoint"]) for e in entries if "entrypoint" in e), "")
    if entrypoint.startswith("sdk"):
        return 0
    held = lock(home)  # noqa: F841, kept until the return drops it
    state = load(home)
    found = counts(entries)
    threshold = state["threshold"]
    session, stops = payload.get("session_id", ""), sum(1 for e in entries if transcript.is_stop(e))
    # the stops right after an ask hold the wrap-up's own work and its fallout
    just_asked = stops - state["asked"].get(session, -ASK_GAP - 1) <= ASK_GAP
    # a stop the hook already blocked still counts, since the wrap-up writes its lessons in that turn
    # a session past a short fix owes one retro, whatever the lesson threshold, which other sessions' outcomes move
    first = first_retro(found, session in state["asked"]) == "due"
    lesson = found["points"] >= threshold
    top, common = toplevel(payload.get("cwd"))
    # every stop counts its spend, even one that asks nothing, so the ledger misses no reply
    asks = not payload.get("stop_hook_active") and not just_asked
    cue = cost_cue(payload.get("transcript_path") or "", common, asks) if top else "not counted"
    if asks and (lesson or first or cue.startswith("due")) and top:
        reason = sentence(dict(found, memory=changed_memory(state["dreamed"]), first=first_retro(found, False), cost=cue), threshold) + ASK
        # a cost cue alone leaves the session's retro and lesson asks as they were, since its own hours keep it from repeating
        if lesson or first:
            state["asked"].pop(session, None)
            state["asked"][session] = stops
        # only a lesson ask's outcome tunes the lesson threshold
        if lesson:
            state["pending"].pop(session, None)
            state["pending"][session] = True
        json.dump({"decision": "block", "reason": reason}, sys.stdout)
    save(home, state)
    return 0


def outcome(home, session, result):
    # with no state nothing waits for an outcome, and a mistyped home stays untouched
    held = lock(home) if os.path.exists(state_file(home)) else None  # noqa: F841, kept until the return drops it
    state = load(home)
    if state["pending"].pop(session, False):
        step = UP if result == "empty" else -DOWN
        state["threshold"] = bounded(state["threshold"] + step)
        save(home, state)
    print(f"wrap-up outcome {result}: lesson threshold now {state['threshold']:g}")
    return 0


def dreamed(home):
    held = lock(home)  # noqa: F841, kept until the return drops it
    state = load(home)
    state["dreamed"] = time.time()
    save(home, state)
    print("wrap-up dreamed: memory count now 0")
    return 0


def main(args):
    if not args:
        return hook()
    if any(argument.startswith("-") for argument in args):  # never a transcript, a session or a home
        known = bool({"-h", "--help"} & set(args))
        print(__doc__, file=sys.stdout if known else sys.stderr)
        return 0 if known else 2
    if args[0] == "dreamed" and len(args) == 2:
        return dreamed(args[1])
    if args[0] == "outcome" and len(args) == 4 and args[3] in ("filed", "empty"):
        return outcome(args[1], args[2], args[3])
    if len(args) == 1 and args[0] not in ("outcome", "dreamed"):
        path = transcript.find(args[0])
        entries = transcript.entries_of(path or "")
        if entries is None:
            print(f"no transcript: {args[0]}", file=sys.stderr)
            return 1
        home = memory_home.home()
        state = load(home or os.devnull)
        found = counts(entries)
        asked = any(transcript.asked_at(entry) for entry in entries)
        print(sentence(dict(found, memory=changed_memory(state["dreamed"]) if home else 0, first=first_retro(found, asked), cost="not counted"), state["threshold"]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
