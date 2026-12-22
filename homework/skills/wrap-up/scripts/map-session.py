#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Map what a session did since its last finished retro, add up what a project's sessions cost, or map where one session spent.

usage: map-session.py [<transcript|session>] [<page>]   the session in CLAUDE_CODE_SESSION_ID and page 1 by default
       map-session.py cost <folder> [<YYYY-MM-DD>]      the sessions started in a folder or under it, those active since the day alone when one is given
       map-session.py spend <transcript|session>        one session's whole work, its subagents too

A map opens a stretch each time an outside voice speaks: the owner, another agent, a hook's block, the end of background work. A stretch's line
gives its share of the spend (tokens weighed by kind, whatever the model), its tool calls, its minutes, the voice and its words; under it come its
failed calls, each counted when its kind failed before. `@<n>` is a line of the transcript. Common forms of a secret are masked.
The map since the last retro leaves the subagents' spend out, and shows output that says fail in a call that did not, each row with the call that
led to it. It prints an entry whole up to some thousand characters, in pages, since Bash cuts a longer output.
The map of a session's spend cuts each entry short, parts a stretch that has run long at the agent's next step, marked `work`, and ends with the
subagents' share and the costliest subagents with their transcripts, each of which it maps too.
The cost is the sum of the total Claude Code writes when a session ends, subagents included, then the five costliest sessions with their
transcripts and what the sum leaves out. Exits 1 when no transcript is found.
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
SAID, SHOWN, CALL = 4000, 1500, 500
SAID_SHORT, SHOWN_SHORT = 600, 170
PAGE = 28000  # characters; Bash cuts an output past 30000
READ_AT_MOST = 4000  # characters of one output searched for a failure, since a long file read is seldom one
# what a kind of token costs beside plain input; the cache-read share differs by model, which moves few ranks
READ, WRITTEN_5M, WRITTEN_1H, OUTPUT = 0.1, 1.25, 2, 5
SAYS_FAIL = re.compile(r"^.*(?:\bFAIL(?:ED)?\b|\bpanicked\b|^error\b|\bconflict).*$", re.M | re.I)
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


def window_start(entries):
    """Index after the stop that ended the last retro the hook asked for; one a new turn cut off, as after a restart, did not end."""
    for ask in reversed([index for index, entry in enumerate(entries) if transcript.asked_at(entry, "retro")]):
        after = next((index for index in range(ask + 1, len(entries)) if transcript.is_stop(entries[index]) or transcript.starts_turn(entries[index])), None)
        if after is not None and transcript.is_stop(entries[after]):
            return after + 1
    return 0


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


def stretches_of(entries, start=0, whole=False):
    """The stretches, and what each reply counted for; `whole` is the retro's own map, which parts no stretch and cuts little."""
    stretches, met, counted, called = [], Counter(), {}, {}
    now = opened(0, "", "")  # what came before the window, of which only the failures met count
    beside = not next((entry.get("isSidechain") for entry in entries if entry.get("message")), False)  # a subagent's own transcript is marked whole
    for index, entry in enumerate(entries):
        said = None if index < start or beside and entry.get("isSidechain") else voice(entry)
        steps = [*transcript.blocks_of(entry, "text"), *transcript.blocks_of(entry, "tool_use")] if entry.get("type") == "assistant" else []
        if index == start or said:
            now = opened(index + 1, *(said or ("start", "")))
            stretches.append(now)
        elif not whole and now["calls"] >= LONG and steps:
            now = opened(index + 1, "work", steps[0].get("text") or steps[0].get("input"))
            stretches.append(now)
        now["times"] += filter(None, [transcript.seconds(entry.get("timestamp"))])
        now["spend"] += spent(entry, counted)
        for use in transcript.blocks_of(entry, "tool_use"):
            now["calls"] += use.get("id") not in called
            called[use.get("id")] = use
        for result in transcript.blocks_of(entry, "tool_result"):
            content = result.get("content") or ""
            text = transcript.text_of(result) if content else ""
            use = called.get(result.get("tool_use_id")) or {}
            led = f" <- {shown(f'{use.get("name")} {transcript.masked(use.get("input"))}' if use else '', CALL)}" if whole else ""
            if result.get("is_error"):
                kind = VARIES.sub("#", " ".join(text.split())[:400])[:90]
                met[kind] += 1
                again = f", time {met[kind]} of its kind" if met[kind] > 1 else ""
                now["rows"].append(f"  @{index + 1} failed{again}: {shown(content, SHOWN if whole else SHOWN_SHORT)}{led}")
            elif whole and SAYS_FAIL.search(text[:READ_AT_MOST]):
                now["rows"].append(f"  @{index + 1} says fail: {shown(content, SHOWN)}{led}")
    return stretches, counted


def printed(stretches, total, width):
    lines = []
    for stretch in stretches:
        if stretch["calls"] or stretch["spend"] or stretch["who"] == "owner":
            minutes = (max(stretch["times"]) - min(stretch["times"])) / 60 if stretch["times"] else 0
            lines.append(f"@{stretch['line']} {100 * stretch['spend'] / total:.0f}% of spend, {stretch['calls']} calls, {minutes:.0f} min"
                         f" [{stretch['who']}] {shown(stretch['said'], width)}".rstrip())
            lines += stretch["rows"]
    return lines


def spend_lines(entries, path):
    stretches, counted = stretches_of(entries)
    agents = subagents(path, counted)
    delegated = sum(spend for spend, _, _ in agents)
    total = sum(stretch["spend"] for stretch in stretches) + delegated or 1
    lines = printed(stretches, total, SAID_SHORT)
    if agents:
        lines.append(f"subagents: {100 * delegated / total:.0f}% of spend in {len(agents)} transcripts, the costliest first")
        lines += [f"  {100 * spend / total:.0f}% {shown(task, SHOWN_SHORT)}: {agent}" for spend, task, agent in agents[:AGENTS]]
    return lines


def retro_pages(entries):
    stretches, _ = stretches_of(entries, window_start(entries), whole=True)
    pages, size = [[]], 0
    for line in printed(stretches, sum(stretch["spend"] for stretch in stretches) or 1, SAID):
        if pages[-1] and size + len(line) > PAGE:
            pages.append([])
            size = 0
        pages[-1].append(line)
        size += len(line) + 1
    return pages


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
    asked, rest = (args[0], args[1:]) if args[:1] in (["cost"], ["spend"]) else ("retro", args)
    try:
        since = time.mktime(time.strptime(rest[1], "%Y-%m-%d")) if asked == "cost" and len(rest) == 2 else 0
    except ValueError:
        since = None
    fits = {"cost": len(rest) in (1, 2), "spend": len(rest) == 1, "retro": len(rest) < 2 or len(rest) == 2 and rest[1].isdigit()}[asked]
    if since is None or not fits or any(arg.startswith("-") for arg in rest):
        print(__doc__, file=sys.stderr)
        return 2
    if asked == "cost":
        folder = os.path.realpath(rest[0])
        lines = cost_lines(folder, since)
        print("\n".join(lines) if lines else f"no session started in {folder}{f' was active since {rest[1]}' if since else ''}", file=sys.stdout if lines else sys.stderr)
        return 0 if lines else 1
    session = rest[0] if rest else os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    path = transcript.find(session) if session else None
    entries = transcript.entries_of(path or "")
    if entries is None:
        print(f"no transcript: {session or 'CLAUDE_CODE_SESSION_ID names none'}", file=sys.stderr)
        return 1
    if asked == "spend":
        print("\n".join([f"transcript: {path}", *spend_lines(entries, path)]))
        return 0
    pages = retro_pages(entries)
    page = min(max(int(rest[1]), 1), len(pages)) if len(rest) == 2 else 1
    more = f"; `map-session.py {path} {page + 1}` prints the next" if page < len(pages) else ""
    print("\n".join([f"transcript: {path}, page {page} of {len(pages)}{more}", *pages[page - 1]]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
