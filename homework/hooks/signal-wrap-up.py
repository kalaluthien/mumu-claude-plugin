#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask for a wrap-up at a stop, naming each source that is due and why.

usage: signal-wrap-up.py                  the Stop hook: its payload on stdin; HOMEWORK_WRAP_UP=off silences it and writes nothing
       signal-wrap-up.py ended <source>   what a source's own run calls as it ends, to start its count again; it changes nothing for a source that takes none, and says so

A source is a playbook `skills/wrap-up/references/<source>.md` with a module of its name in [lib/due/](../lib/due/), whose `due(stop, kept)`
gives the reason it is due, or None; adding the two files adds a source, and no line here names one. `kept` is the source's own part of
`<data>/due.json`, where <data> is HOMEWORK_DATA, else CLAUDE_PLUGIN_DATA. Only a source whose module has `ended(kept)`, which changes that part,
takes `ended`, since a part may hold every session's count.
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
import subprocess
import sys

LIB = pathlib.Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB))
import transcript  # noqa: E402

SOURCES = sorted(path.stem for path in (LIB / "due").glob("*.py"))
GIT_SECONDS = 10


@dataclasses.dataclass
class Stop:
    """What a source may read of one stop: `common` is the repository's shared git folder, `data` the plugin's data folder."""
    session: str
    path: str
    entries: list
    common: str
    data: str
    may_ask: bool


def common_folder(folder):
    """The git folder the worktrees of the repository at folder share, None outside one or when git does not answer."""
    try:
        run = subprocess.run(["git", "-C", folder or ".", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return os.path.normpath(run.stdout.strip()) if run.returncode == 0 and run.stdout.strip() else None


@contextlib.contextmanager
def state(data):
    """Each source's kept part, saved at the end, with no other run between the load and the save."""
    os.makedirs(data, exist_ok=True)
    path = os.path.join(data, "due.json")
    with open(path + ".lock", "ab") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8") as handle:
                saved = json.load(handle)
        except (OSError, ValueError):
            saved = {}
        kept = {source: part for source, part in saved.items() if isinstance(part, dict)} if isinstance(saved, dict) else {}
        yield kept
        with open(path + ".new", "w", encoding="utf-8") as handle:
            json.dump(kept, handle)
        os.replace(path + ".new", path)  # so a reader, which takes no lock, never meets half a file


def reason(source, stop, kept):
    """Why a source is due, None when it is not or when it fails, which starts its part again and keeps no other source from asking."""
    try:
        return importlib.import_module(f"due.{source}").due(stop, kept.setdefault(source, {}))
    except Exception as error:
        print(f"signal-wrap-up: {source} failed, its count starts again: {error!r}", file=sys.stderr)
        kept[source] = {}
        return None


def hook(data):
    if os.environ.get("HOMEWORK_WRAP_UP") == "off":
        return 0
    payload = json.load(sys.stdin)
    path = payload.get("transcript_path") or ""
    entries = transcript.entries_of(path)
    if entries is None or next((str(entry["entrypoint"]) for entry in entries if "entrypoint" in entry), "").startswith("sdk"):
        return 0
    common = common_folder(payload.get("cwd"))
    if not common:
        return 0
    stop = Stop(payload.get("session_id", ""), path, entries, common, data, not payload.get("stop_hook_active"))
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
    if args and (len(args) != 2 or args[0] != "ended" or args[1] not in SOURCES):
        print(__doc__, file=sys.stderr)
        return 2
    data = os.environ.get("HOMEWORK_DATA") or os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        print("signal-wrap-up: neither HOMEWORK_DATA nor CLAUDE_PLUGIN_DATA names the data folder", file=sys.stderr)
        return 1
    if not args:
        return hook(data)
    ended = getattr(importlib.import_module(f"due.{args[1]}"), "ended", None)
    if not ended:
        print(f"signal-wrap-up: {args[1]} takes no `ended`, since its count goes on by itself: nothing changed, and nothing is left to run")
        return 0
    with state(data) as kept:
        ended(kept.setdefault(args[1], {}))
    print(f"{args[1]} ended: its count starts again")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
