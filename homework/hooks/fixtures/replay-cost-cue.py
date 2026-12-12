#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook on stops of a made-up session in a new repository, and print `ok <case>` or `FAIL <case>` per case, then `PASS`
as the last line when all hold, else `FAIL`.

usage: replay-cost-cue.py

Cases: a stop under the limit counts its replies, never one written before the count began, and asks nothing; a stop past the limit, with the hours passed, asks with `cost report due`, leaving the session's retro ask unspent;
a stop past the limit within the hours of the last cue asks nothing; a subagent's lines count once across stops; a stop the hook itself
caused counts its spend but never cues; a kept cost report starts the count again; and `/.homework/` lands in the repository's
`info/exclude` once. Standard library only, Python 3.14."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HOOK = pathlib.Path(__file__).resolve().parents[1] / "signal-wrap-up.py"
# one Opus 5.5 reply of 1M output tokens costs $20 at the price table
REPLY_DOLLARS = 20.0


def reply(number):
    usage = {"input_tokens": 0, "output_tokens": 1_000_000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    return {"type": "assistant", "requestId": f"r{number}", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + 60)),
            "message": {"id": f"m{number}", "role": "assistant", "model": "claude-opus-5-5", "usage": usage, "content": []}}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    held = []

    def case(name, ok, detail=""):
        held.append(bool(ok))
        print(f"ok {name}" if ok else f"FAIL {name}: {detail}")

    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        config, home, repository = root / "config", root / "home" / "memory", root / "repository"
        config.mkdir()
        repository.mkdir()
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        transcript = root / "session.jsonl"
        subagents = root / "session" / "subagents"
        subagents.mkdir(parents=True)
        ledger = repository / ".homework" / "cost-since-report.json"
        lines = [{"entrypoint": "cli"}]
        counter = iter(range(1, 1000))

        def stop(replies, limit="100", hours="0", active=False):
            """Append REPLIES new replies and a stop, run the hook, and return what it printed."""
            lines.extend(reply(next(counter)) for _ in range(replies))
            transcript.write_text("".join(json.dumps(line) + "\n" for line in lines))
            environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "HOMEWORK_COST_LIMIT": limit, "HOMEWORK_COST_HOURS": hours}
            environment.pop("HOMEWORK_WRAP_UP", None)
            payload = {"session_id": "s1", "transcript_path": str(transcript), "cwd": str(repository), "stop_hook_active": active}
            done = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, env=environment, timeout=60)
            lines.append({"type": "system", "subtype": "stop_hook_summary", "hookErrors": [done.stdout]})
            return done.stdout + done.stderr

        def spent():
            return json.loads(ledger.read_text())["spent"]

        old = {**reply(0), "timestamp": "2020-01-01T00:00:00.000Z"}
        lines.append(old)  # written before the count began
        said = stop(2)
        case("a stop under the limit counts its replies and asks nothing", said == "" and spent() == 2 * REPLY_DOLLARS, f"{said!r} {spent()}")
        (subagents / "agent-1.jsonl").write_text(json.dumps(reply(500)) + "\n" + json.dumps(reply(501)) + "\n")
        said = stop(3)
        case("a stop past the limit asks for a cost report", "cost report due: $140 spent" in said, said)
        asked = json.loads((home.parent / "memory.wrap-up.json").read_text())["asked"]
        case("a cost cue alone leaves the session's retro ask unspent", "s1" not in asked, str(asked))
        said = stop(0)
        case("a subagent's lines count once across stops", spent() == 7 * REPLY_DOLLARS, str(spent()))
        for _ in range(4):  # past the hook's gap after its own ask
            stop(0, limit="100", hours="1")
        # the count began long ago, so only the last cue's time can hold the next one back
        state = json.loads(ledger.read_text())
        ledger.write_text(json.dumps(dict(state, since=0.0)))
        said = stop(1, hours="1")
        case("a stop within the hours of the last cue asks nothing", "cost report due" not in said and json.loads(ledger.read_text())["cued"] == state["cued"], said)
        cued = json.loads(ledger.read_text())["cued"]
        said = stop(1, active=True)
        case("a stop the hook caused counts its spend but never cues",
             "cost report due" not in said and json.loads(ledger.read_text())["cued"] == cued and spent() == 9 * REPLY_DOLLARS, f"{said!r} {spent()}")
        shelf = repository / ".homework" / "cost-reports" / "repository"
        shelf.mkdir(parents=True)
        (shelf / "2026-12-12T0000.json").write_text("{}")
        stop(1, limit="1000")
        case("a kept cost report starts the count again", spent() == REPLY_DOLLARS, str(spent()))
        exclude = (repository / ".git" / "info" / "exclude").read_text().splitlines()
        case("the repository's info/exclude lists /.homework/ once", exclude.count("/.homework/") == 1, str(exclude[-3:]))
        status = subprocess.run(["git", "-C", str(repository), "status", "--porcelain"], capture_output=True, text=True).stdout
        case("git shows no homework file as untracked", ".homework" not in status, status)
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
