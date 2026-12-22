#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Add up what a project's sessions cost, or map where one session spent.

usage: map-session.py cost <folder> [<YYYY-MM-DD>]   the sessions started in a folder or under it, those active since the day alone when one is given
       map-session.py <transcript|session>           one session's work in the order it came

The cost is the sum of the total Claude Code writes when a session ends, subagents included, then the five costliest sessions with their
transcripts and what the sum leaves out.
The map opens a stretch each time an outside voice speaks: the owner, another agent, a hook's block, the end of background work; and,
marked `work`, at the agent's next step once a stretch has run long. A stretch's
line gives its share of the session's spend, its tool calls, its minutes, the voice and its words; under it come its failed calls, each counted
when its kind failed before. After the stretches come the subagents' share and the costliest subagents with their transcripts, each of which this
command maps too. A share is of tokens weighed by kind, whatever the model. `@<n>` is a line of the transcript. Common forms of a secret are masked.
Exits 1 when no transcript is found.
"""
import glob
import json
import os
import pathlib
import re
import sys
import time
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import claude_config  # noqa: E402
import transcript  # noqa: E402

COSTLIEST, AGENTS = 5, 10
LONG = 30  # calls after which a stretch ends at the agent's next step, since a subagent may work 200 calls with nobody speaking
SAID, SHOWN = 600, 170
# what a kind of token costs beside plain input; the cache-read share differs by model, which moves few ranks
READ, WRITTEN_5M, WRITTEN_1H, OUTPUT = 0.1, 1.25, 2, 5
VARIES = re.compile(r"\$\w+[\w./-]*|[\d/\w.-]*[/\d][\w./-]*")  # a path, number or variable, which differs between failures of one kind
REMINDER = re.compile(r"<system-reminder[^>]*>(?!\s*Another Claude).*?</system-reminder[^>]*>", re.S)
HANDED_BACK = "[Subagent hand-back]"
HANDED_FRAME = re.compile(r"^.*?\[Subagent hand-back\](?:.*?The report follows:)?|</agent-message>.*$", re.S)
PEER = re.compile(r"^.*?<cross-session-message[^>]*>|</cross-session-message>.*$", re.S)
SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.S)
NOT_SAID = ("<command-", "<local-command", "Base directory for this skill")


def shown(value, width):
    """A value on one line, its secrets masked before the cut, so no half of one is left."""
    return " ".join(transcript.masked(value).split())[:width]


def voice(entry):
    """Who speaks to the agent in this entry and what they say, None when nobody does."""
    if transcript.is_stop(entry) and entry.get("hookErrors"):
        return "hook", " ".join(map(str, entry["hookErrors"]))
    origin, text = transcript.message_in(entry)
    text = REMINDER.sub("", text).strip()
    if HANDED_BACK in text:
        return "report", HANDED_FRAME.sub("", text)
    if "<cross-session-message" in text[:300]:
        return "peer", PEER.sub("", text)
    if entry.get("isMeta") or not text or text.startswith(NOT_SAID):
        return None
    if text.startswith("<task-notification"):
        found = SUMMARY.search(text)
        return "task", found.group(1) if found else text
    if entry.get("isCompactSummary"):
        return "compaction", ""
    return "owner" if origin == "human" else "message", text


def weight(entry):
    """A reply's id and its tokens in plain input tokens, None for any other entry."""
    message = entry.get("message")
    usage = message.get("usage") if entry.get("type") == "assistant" and isinstance(message, dict) else None
    if not usage:
        return None
    written = usage.get("cache_creation_input_tokens") or 0
    lasting = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    return message.get("id"), ((usage.get("input_tokens") or 0) + READ * (usage.get("cache_read_input_tokens") or 0) + WRITTEN_1H * lasting
                               + WRITTEN_5M * max(written - lasting, 0) + OUTPUT * (usage.get("output_tokens") or 0))


def spent(entry, counted):
    """What this entry adds to the spend; one reply spans several entries, each repeating its usage, and a fork's transcript repeats its parent's."""
    reply = weight(entry)
    if not reply:
        return 0
    more = max(reply[1] - counted.get(reply[0], 0), 0)
    counted[reply[0]] = counted.get(reply[0], 0) + more
    return more


def subagents(path, counted):
    """The spend, task and transcript of each subagent of a session, those a subagent or a workflow started included, costliest first."""
    found = []
    for agent in glob.glob(os.path.join(glob.escape(os.path.splitext(path)[0]), "subagents", "**", "*.jsonl"), recursive=True):
        try:
            task = json.loads(pathlib.Path(agent[:-len(".jsonl")] + ".meta.json").read_text(encoding="utf-8")).get("description")
        except (OSError, ValueError, AttributeError):
            task = None
        found.append((sum(spent(entry, counted) for entry in transcript.entries_of(agent) or []), task or "no description", agent))
    return sorted(found, reverse=True)


def opened(line, who, said):
    return {"line": line, "who": who, "said": said, "spend": 0, "calls": 0, "times": [], "rows": []}


def map_lines(entries, path):
    stretches, met, counted, called = [], Counter(), {}, set()
    beside = not next((entry.get("isSidechain") for entry in entries if entry.get("message")), False)  # a subagent's own transcript is marked whole
    for index, entry in enumerate(entries):
        said = None if beside and entry.get("isSidechain") else voice(entry)
        steps = [*transcript.blocks_of(entry, "text"), *transcript.blocks_of(entry, "tool_use")] if entry.get("type") == "assistant" else []
        if said or not stretches:
            stretches.append(opened(index + 1, *(said or ("start", ""))))
        elif stretches[-1]["calls"] >= LONG and steps:
            stretches.append(opened(index + 1, "work", steps[0].get("text") or steps[0].get("input")))
        now = stretches[-1]
        now["times"] += filter(None, [transcript.seconds(entry.get("timestamp"))])
        now["spend"] += spent(entry, counted)
        for use in transcript.blocks_of(entry, "tool_use"):
            now["calls"] += use.get("id") not in called
            called.add(use.get("id"))
        for result in transcript.blocks_of(entry, "tool_result"):
            if result.get("is_error"):
                text = transcript.text_of(result) if result.get("content") else ""
                kind = VARIES.sub("#", " ".join(text.split())[:400])[:90]
                met[kind] += 1
                again = f", time {met[kind]} of its kind" if met[kind] > 1 else ""
                now["rows"].append(f"  @{index + 1} failed{again}: {shown(result.get('content') or '', SHOWN)}")
    agents = subagents(path, counted)
    delegated = sum(spend for spend, _, _ in agents)
    total = sum(stretch["spend"] for stretch in stretches) + delegated or 1
    lines = []
    for stretch in stretches:
        if stretch["calls"] or stretch["spend"] or stretch["who"] == "owner":
            minutes = (max(stretch["times"]) - min(stretch["times"])) / 60 if stretch["times"] else 0
            lines.append(f"@{stretch['line']} {100 * stretch['spend'] / total:.0f}% of spend, {stretch['calls']} calls, {minutes:.0f} min"
                         f" [{stretch['who']}] {shown(stretch['said'], SAID)}".rstrip())
            lines += stretch["rows"]
    if agents:
        lines.append(f"subagents: {100 * delegated / total:.0f}% of spend in {len(agents)} transcripts, the costliest first")
        lines += [f"  {100 * spend / total:.0f}% {shown(task, SHOWN)}: {agent}" for spend, task, agent in agents[:AGENTS]]
    return lines


def started_in(path):
    """The folder a session started in, None when its transcript names none."""
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if '"cwd"' in line:
                try:
                    folder = json.loads(line).get("cwd")
                except (json.JSONDecodeError, AttributeError):
                    continue
                if folder:
                    return folder
    return None


def last_total(path):
    """The session and dollars of the last total Claude Code wrote in a transcript, None when it holds none."""
    found = None
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if '"cost-state"' in line:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if record.get("type") == "cost-state" and "totalCostUSD" in record:
                    found = record.get("sessionId"), record["totalCostUSD"]
    return found


def cost_lines(folder, since):
    """What the ended sessions of a project cost, None when it has no session."""
    encoded = glob.escape(re.sub(r"[^A-Za-z0-9]", "-", folder))
    sessions, unended = {}, 0
    for path in glob.glob(os.path.join(glob.escape(str(claude_config.folder())), "projects", encoded + "*", "*.jsonl")):
        if os.path.getmtime(path) < since or not f"{started_in(path) or ''}/".startswith(folder.rstrip("/") + "/"):
            continue
        found = last_total(path)
        if not found:
            unended += 1
        elif found[1] >= sessions.get(found[0], (0, ""))[0]:  # a copied transcript repeats its session's total
            sessions[found[0]] = (found[1], path)
    if not sessions and not unended:
        return None
    return [f"${sum(dollars for dollars, _ in sessions.values()):,.2f} in {len(sessions)} ended sessions started in {folder}",
            *(f"  ${dollars:,.2f} {path}" for dollars, path in sorted(sessions.values(), reverse=True)[:COSTLIEST]),
            f"{'counted whole: a session active since that day, what it spent before included; ' if since else ''}left out: {unended} sessions with no total, still running or killed; what a resumed session spent since it last ended; sessions "
            "started in another folder; transcripts already deleted"]


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    asks_cost = args[:1] == ["cost"]
    try:
        since = time.mktime(time.strptime(args[2], "%Y-%m-%d")) if asks_cost and len(args) == 3 else 0
    except ValueError:
        since = None
    if since is None or any(arg.startswith("-") for arg in args) or len(args) not in ((2, 3) if asks_cost else (1,)):
        print(__doc__, file=sys.stderr)
        return 2
    if asks_cost:
        folder = os.path.realpath(args[1])
        lines = cost_lines(folder, since)
        print("\n".join(lines) if lines else f"no session started in {folder}{f' was active since {args[2]}' if since else ''}", file=sys.stdout if lines else sys.stderr)
        return 0 if lines else 1
    path = transcript.find(args[0])
    entries = transcript.entries_of(path or "")
    if entries is None:
        print(f"no transcript: {args[0]}", file=sys.stderr)
        return 1
    print("\n".join([f"transcript: {path}", *map_lines(entries, path)]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
