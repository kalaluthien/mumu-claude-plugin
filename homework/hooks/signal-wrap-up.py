#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask for a wrap-up at a stop, naming each source that is due and why.

usage: signal-wrap-up.py   the Stop hook: its payload on stdin; HOMEWORK_WRAP_UP=off silences it and writes nothing

A source is a playbook `skills/wrap-up/references/<source>.md` with a module of its name in [lib/due/](../lib/due/), whose `due(stop, kept)`
gives the reason it is due, or None; adding the two files adds a source, and no line here names one. `kept` is the source's own part of
`<data>/due.json`, where <data> is CLAUDE_PLUGIN_DATA.
Every stop of a session a person started in a git repository asks each source, even a stop this hook caused, whose `may_ask` is false.
Runs that change the file wait for each other on `<data>/due.json.lock` and replace it whole.
"""
import contextlib
import dataclasses
import fcntl
import importlib
import json
import os
import pathlib
import sys

LIB = pathlib.Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB))
import memory_home  # noqa: E402
import transcript  # noqa: E402

SOURCES = sorted(path.stem for path in (LIB / "due").glob("*.py"))


@dataclasses.dataclass
class Stop:
    session: str
    cwd: str
    entries: list
    may_ask: bool


@contextlib.contextmanager
def state(data):
    os.makedirs(data, exist_ok=True)
    path = os.path.join(data, "due.json")
    with open(path + ".lock", "ab") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8") as handle:
                kept = json.load(handle)
        except (OSError, ValueError):
            kept = {}
        yield kept
        with open(path + ".new", "w", encoding="utf-8") as handle:
            json.dump(kept, handle)
        os.replace(path + ".new", path)


def reason(source, stop, kept):
    for part in (kept.get(source, {}), {}):
        try:
            why = importlib.import_module(f"due.{source}").due(stop, part)
        except Exception as error:
            print(f"signal-wrap-up: {source} failed: {error!r}", file=sys.stderr)
            continue
        kept[source] = part
        return why
    return None


def hook(data):
    if os.environ.get("HOMEWORK_WRAP_UP") == "off":
        return 0
    payload = json.load(sys.stdin)
    entries = transcript.entries_of(payload["transcript_path"])
    if entries is None or next((str(entry["entrypoint"]) for entry in entries if "entrypoint" in entry), "").startswith("sdk"):
        return 0
    if not memory_home.git(payload["cwd"], "rev-parse", "--git-common-dir"):
        return 0
    stop = Stop(payload["session_id"], payload["cwd"], entries, not payload.get("stop_hook_active"))
    with state(data) as kept:
        reasons = {source: reason(source, stop, kept) for source in SOURCES}
    due = "; ".join(f"{source} due, {why}" for source, why in reasons.items() if why)
    if due:
        json.dump({"decision": "block", "reason": f"{transcript.SIGNAL} {due}. Run the wrap-up skill with this sentence before you stop."}, sys.stdout)
    return 0


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        print("signal-wrap-up: CLAUDE_PLUGIN_DATA names no data folder", file=sys.stderr)
        return 1
    return hook(data)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
