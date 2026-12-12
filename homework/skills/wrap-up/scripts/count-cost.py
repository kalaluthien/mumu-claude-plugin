#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Count every token, dollar and minute one project's Claude Code sessions spent in a window, by purpose, type, validity and time.

usage: count-cost.py <project-folder> --since <when> [--until <when>] [--name <word>] [--prices <table.json>] [--json <out.json>] [--keep]
usage: count-cost.py fixtures

A when is an ISO date or time, read as UTC unless it names an offset, or `<n>h` or `<n>d` before now. It reads every
transcript under `<config>/projects/` changed since the window opened, `<config>` being CLAUDE_CONFIG_DIR else ~/.claude,
a subagent's under its parent session. A session belongs to the project when over half of its assistant lines in the
window ran in the project folder or name the project, `--name` else the folder's name, whatever folder it was started from, so a session
started at home that worked on the project counts and one that only mentioned it does not. Streamed copies of one reply,
keyed by message id and request id, count once at their largest usage. Prices come from `--prices`, else the skill's
`assets/price-table.json`, a fast-mode reply times its model's `fast`, a `us` inference_geo reply times `geo_us`.

Prints the window, the price table's source and date, `WARNING unpriced <model>: <n> replies, <tokens> tokens left out
of every dollar` for each model the table lacks, each session it took and why, then each breakdown as `<bucket>
<tokens> <dollars> <share>` rows that add to 100%, and `buckets add to 100%` or `FAIL <breakdown> adds to <share>`.
`--json` writes the same numbers for render-cost-report.py; `--keep` also keeps them as
`<main checkout>/.homework/cost-reports/<project path or repository>/<window end>.json`, where the next run and the Stop
hook's spend count find them, adds `/.homework/` to the repository's `info/exclude`, and prints `previous report:
<path>`, the newest kept report whose window ended before this one's, or `previous report: none`. `fixtures` replays made-up transcripts and prints `ok` or
`fail` per step and `PASS` or `FAIL`. Exits 0, 1 on a breakdown not adding up or a failed fixture, 2 on a call it cannot
read. Standard library only, Python 3.14."""

import collections
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import claude_config  # noqa: E402
import cost  # noqa: E402
from cost import TOKEN_KINDS, model_key, price_of, usage_of  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
PRICE_TABLE = cost.PRICE_TABLE
FLAGS = {"--since", "--until", "--name", "--prices", "--json"}
SWITCHES = {"--keep"}
ACTIVE_GAP = 300  # seconds; a longer pause is the owner away, not work
RERUN_SPAN = 1800  # seconds a rerun after a failure or a restarted session may reach back
TOKEN_NAMES = {"input": "input", "write_5m": "cache write 5m", "write_1h": "cache write 1h", "read": "cache read", "output": "output"}
TASK = re.compile(r"(?:#|\btasks?\s+|/)(\d{2,6})\b")
CHANGE = re.compile(r"\b(?:change|changes/)\s*(\d{1,6})\b")


def when(text, now):
    relative = re.fullmatch(r"(\d+)([hd])", text)
    if relative:
        return now - int(relative.group(1)) * (3600 if relative.group(2) == "h" else 86400)
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def seconds(stamp):
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def text_of(entry):
    body = (entry.get("message") or {}).get("content")
    if isinstance(body, str):
        return body
    if isinstance(body, list):
        return "\n".join(block.get("text", "") for block in body if isinstance(block, dict) and block.get("type") == "text")
    return ""


def read_lines(path):
    entries = []
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                try:
                    entries.append((json.loads(line), line))
                except json.JSONDecodeError:
                    pass
    except OSError:
        pass
    return entries


def sessions_in(projects, since):
    """Each root session id with its main transcript and its subagents', any of them changed since the window opened."""
    sessions = collections.defaultdict(lambda: {"main": None, "subagents": [], "folder": None})
    for path in projects.glob("*/*.jsonl"):
        sessions[(path.parent.name, path.stem)].update(main=path, folder=path.parent.name)
    for path in projects.glob("*/*/subagents/**/*.jsonl"):
        relative = path.relative_to(projects).parts
        sessions[(relative[0], relative[1])]["subagents"].append(path)
        sessions[(relative[0], relative[1])]["folder"] = relative[0]
    return {key: value for key, value in sessions.items()
            if any(path.stat().st_mtime >= since for path in [value["main"], *value["subagents"]] if path)}


def role_of(name, subagent, meta, first_prompt):
    if subagent:
        words = f"{meta.get('description') or ''} {first_prompt[:2000]}"
        if re.search(r"\bjudge", words, re.I):
            return "judge"
        return {"fork": "fork", "workflow-subagent": "workflow subagent"}.get(meta.get("agentType"), "subagent")
    for word in ("manager", "sentinel", "worker"):
        if name and word in name:
            return word
    return "named session" if name else "unnamed session"


def read_session(paths, root, project_name, window):
    """The session's replies in the window, keyed, and whether it belongs to the project, with its counts."""
    start, end = window
    owned = total = 0
    units = []
    name = None
    for path in paths:
        lines = read_lines(path)
        meta = {}
        meta_path = path.with_suffix(".meta.json")
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text())
            except (OSError, json.JSONDecodeError):
                pass
        unit = {"path": path, "subagent": "/subagents/" in str(path), "replies": {}, "times": [], "first_prompt": "",
                "tools": collections.Counter(), "commands": [], "errors": set()}
        for entry, line in lines:
            if entry.get("type") in ("custom-title", "agent-name"):
                name = entry.get("customTitle") or entry.get("agentName") or name
                continue
            if entry.get("type") not in ("user", "assistant"):
                continue
            moment = seconds(entry.get("timestamp"))
            if moment is None or not start <= moment < end:
                continue
            unit["times"].append(moment)
            if entry["type"] == "user":
                if not unit["first_prompt"] and text_of(entry).strip():
                    unit["first_prompt"] = text_of(entry)
                for block in (entry.get("message") or {}).get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                        unit["errors"].add(block.get("tool_use_id"))
                continue
            total += 1
            if str(entry.get("cwd", "")).startswith(str(root)) or project_name in line:
                owned += 1
            message = entry.get("message") or {}
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    unit["tools"][block.get("name")] += 1
                    if block.get("name") == "Bash":
                        unit["commands"].append((moment, block.get("id"), str((block.get("input") or {}).get("command", ""))))
            if not message.get("usage") or message.get("model") == "<synthetic>":
                continue
            key = (message.get("id"), entry.get("requestId"))
            usage = usage_of(entry)
            old = unit["replies"].get(key)
            if old:
                for kind in TOKEN_KINDS:
                    usage[kind] = max(usage[kind], old["usage"][kind])
                moment = min(moment, old["at"])
            unit["replies"][key] = {"at": moment, "model": message.get("model"), "usage": usage}
        unit["meta"] = meta
        units.append(unit)
    for unit in units:
        unit["role"] = role_of(name, unit["subagent"], unit["meta"], unit["first_prompt"])
    return {"name": name, "units": units, "owned": owned, "total": total}


def active_spans(times):
    times = sorted(times)
    return [(a, b) for a, b in zip(times, times[1:]) if b - a < ACTIVE_GAP]


def union_length(spans):
    length, reach = 0.0, None
    for a, b in sorted(spans):
        if reach is None or a > reach:
            length += b - a
            reach = b
        elif b > reach:
            length += b - reach
            reach = b
    return length


def redone_marks(sessions):
    """Per unit, the spans whose replies redo earlier work and why; a lower bound, since a rerun that left no trace is not seen."""
    marks = collections.defaultdict(list)
    first_by_name = {}
    for key, session in sorted(sessions.items(), key=lambda item: min((t for u in item[1]["units"] for t in u["times"]), default=0)):
        start = min((t for u in session["units"] for t in u["times"]), default=None)
        if session["name"] and start is not None:
            if session["name"] in first_by_name:
                for unit in session["units"]:
                    marks[id(unit)].append((start, start + RERUN_SPAN, "restarted session"))
            else:
                first_by_name[session["name"]] = key
        judged = collections.Counter()
        for unit in sorted(session["units"], key=lambda u: min(u["times"], default=0)):
            if unit["role"] == "judge":
                found = CHANGE.search(unit["first_prompt"]) or TASK.search(unit["first_prompt"])
                target = found.group(1) if found else None
                if target:
                    judged[target] += 1
                    if judged[target] > 1:
                        marks[id(unit)].append((float("-inf"), float("inf"), "judged again"))
            failed = {}
            for moment, tool_id, command in sorted(unit["commands"]):
                shape = re.sub(r"\d+", "N", command.strip())
                if shape in failed and moment - failed[shape] <= RERUN_SPAN:
                    marks[id(unit)].append((failed[shape], moment, "rerun after a failure"))
                if tool_id in unit["errors"]:
                    failed[shape] = moment
    return marks


def purpose_of(session, unit):
    found = TASK.search(f"{session['name'] or ''} {unit['first_prompt'][:4000]}")
    return session["name"] or (f"task {found.group(1)}" if found else "unnamed")


def count(project, window, table, name=None):
    root = pathlib.Path(project).resolve()
    projects = claude_config.folder() / "projects"
    rows, chosen, unpriced, seen = [], [], collections.defaultdict(lambda: [0, 0]), set()
    sessions = {}
    for key, files in sorted(sessions_in(projects, window[0]).items()):
        paths = ([files["main"]] if files["main"] else []) + sorted(files["subagents"])
        session = read_session(paths, root, name or root.name, window)
        if session["total"] and session["owned"] * 2 > session["total"]:
            sessions[key] = session
            chosen.append({"session": key[1], "folder": key[0], "name": session["name"], "owned": session["owned"], "total": session["total"]})
    marks = redone_marks(sessions)
    tools = collections.Counter()
    spans, agent_seconds = [], 0.0
    for key, session in sessions.items():
        for unit in session["units"]:
            tools.update(unit["tools"])
            unit_spans = active_spans(unit["times"])
            spans += unit_spans
            agent_seconds += sum(b - a for a, b in unit_spans)
            for reply_key, reply in sorted(unit["replies"].items(), key=lambda item: item[1]["at"]):
                if reply_key in seen:
                    continue
                seen.add(reply_key)
                usage = reply["usage"]
                tokens = sum(usage[kind] for kind in TOKEN_KINDS)
                dollars = price_of(table, reply["model"], usage)
                if dollars is None:
                    unpriced[reply["model"]][0] += 1
                    unpriced[reply["model"]][1] += tokens
                why = next((reason for a, b, reason in marks.get(id(unit), []) if a <= reply["at"] <= b), None)
                rows.append({"at": reply["at"], "model": model_key(reply["model"]), "role": unit["role"],
                             "purpose": purpose_of(session, unit), "validity": f"redone: {why}" if why else "kept",
                             "speed": "fast" if usage["speed"] == "fast" else "standard",
                             "tokens": {kind: usage[kind] for kind in TOKEN_KINDS}, "token_total": tokens,
                             "kind_dollars": dollars or dict.fromkeys(TOKEN_KINDS, 0.0), "dollars": sum((dollars or {}).values())})
    return {"project": str(root), "window": list(window), "prices": {"source": table.get("source"), "fetched": table.get("fetched")},
            "sessions": chosen, "unpriced": {model: {"replies": n, "tokens": t} for model, (n, t) in unpriced.items()},
            "agent_hours": agent_seconds / 3600, "wall_hours": union_length(spans) / 3600, "tools": dict(tools.most_common()),
            "breakdowns": breakdowns(rows)}


def breakdowns(rows):
    def by(key):
        buckets = collections.defaultdict(lambda: [0, 0.0])
        for row in rows:
            buckets[key(row)][0] += row["token_total"]
            buckets[key(row)][1] += row["dollars"]
        return sorted(([name, tokens, dollars] for name, (tokens, dollars) in buckets.items()), key=lambda item: (-item[2], -item[1]))
    result = {name: by(key) for name, key in (
        ("model", lambda row: row["model"]), ("role", lambda row: row["role"]), ("purpose", lambda row: row["purpose"]),
        ("validity", lambda row: row["validity"]), ("speed", lambda row: row["speed"]),
        ("day", lambda row: time.strftime("%Y-%m-%d", time.gmtime(row["at"]))))}
    kinds = []
    for kind in TOKEN_KINDS:
        tokens = sum(row["tokens"][kind] for row in rows)
        kinds.append([TOKEN_NAMES[kind], tokens, sum(row["kind_dollars"][kind] for row in rows)])
    result["token kind"] = kinds
    return result


def report(data):
    lines = []
    start, end = data["window"]
    stamp = lambda moment: time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(moment))
    lines.append(f"window {stamp(start)} .. {stamp(end)}; project {data['project']}")
    lines.append(f"prices from {data['prices']['source']} fetched {data['prices']['fetched']}")
    for model, numbers in data["unpriced"].items():
        lines.append(f"WARNING unpriced {model}: {numbers['replies']} replies, {numbers['tokens']} tokens left out of every dollar")
    lines.append(f"sessions taken: {len(data['sessions'])}")
    for session in data["sessions"]:
        lines.append(f"  {session['session'][:8]} {session['name'] or '-'} in {session['folder']}: {session['owned']} of {session['total']} assistant lines on the project")
    lines.append(f"agent hours {data['agent_hours']:.1f}, wall-clock hours {data['wall_hours']:.1f} (gaps under {ACTIVE_GAP // 60} min)")
    failed = []
    for name, buckets in data["breakdowns"].items():
        tokens = sum(bucket[1] for bucket in buckets) or 1
        dollars = sum(bucket[2] for bucket in buckets) or 1
        lines.append(f"by {name}:")
        for bucket, bucket_tokens, bucket_dollars in buckets:
            lines.append(f"  {bucket}: {bucket_tokens} tokens, ${bucket_dollars:.2f}, {100 * bucket_dollars / dollars:.1f}% of dollars, {100 * bucket_tokens / tokens:.1f}% of tokens")
        if buckets and name != next(iter(data["breakdowns"])):
            reference = data["breakdowns"]["model"]
            if abs(sum(b[2] for b in buckets) - sum(b[2] for b in reference)) > 0.01 or (
                    sum(b[1] for b in buckets) != sum(b[1] for b in reference)):
                failed.append(name)
    lines.append(f"tool calls: {', '.join(f'{tool} {n}' for tool, n in list(data['tools'].items())[:15])}")
    lines.extend(f"FAIL {name} does not add to 100%" for name in failed)
    if not failed:
        lines.append("buckets add to 100%")
    return lines, not failed


def keep(project, data):
    """Keep this count where the next run and the Stop hook's spend count find it, and add `/.homework/` to the repository's
    `info/exclude`; the newest earlier count of the same project, None when there is none."""
    folder = pathlib.Path(project).resolve()
    common = subprocess.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    common = pathlib.Path(common.stdout.strip()) if common.returncode == 0 and common.stdout.strip() else None
    checkout = common.parent if common and common.name == ".git" else folder
    # a worktree's count goes to its main checkout, under the project's path there, so every worktree finds it
    inside = pathlib.Path(subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-prefix"], capture_output=True, text=True).stdout.strip() or ".")
    shelf = cost.reports(checkout) / ("-".join(inside.parts) or "repository")
    shelf.mkdir(parents=True, exist_ok=True)
    if common and common.name == ".git":
        cost.exclude(common)
    name = time.strftime("%Y-%m-%dT%H%M", time.gmtime(data["window"][1])) + ".json"
    earlier = sorted(path for path in shelf.glob("*.json") if path.name < name)
    (shelf / name).write_text(json.dumps(data, ensure_ascii=False, indent=1))
    return earlier[-1] if earlier else None


def fixtures():
    """Replay made-up transcripts: a project session, a home session on the project, a home session off it, a judged-again subagent."""
    results = []
    folder = pathlib.Path(tempfile.mkdtemp(prefix="count-cost-"))
    project = folder / "work" / "orchard"
    project.mkdir(parents=True)
    projects = folder / "config" / "projects"
    now = time.time()
    stamp = lambda offset: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - 3600 + offset))

    def reply(message_id, offset, model, cwd, text="", output=100, read=1000, speed=None, geo=None, tool=None):
        usage = {"input_tokens": 10, "output_tokens": output, "cache_read_input_tokens": read, "cache_creation_input_tokens": 0}
        if speed:
            usage["speed"] = speed
        if geo:
            usage["inference_geo"] = geo
        content = [{"type": "text", "text": text}] + ([tool] if tool else [])
        return {"type": "assistant", "timestamp": stamp(offset), "cwd": cwd, "requestId": f"r{message_id}",
                "message": {"id": f"m{message_id}", "role": "assistant", "model": model, "usage": usage, "content": content}}

    def user(offset, text, cwd):
        return {"type": "user", "timestamp": stamp(offset), "cwd": cwd, "message": {"role": "user", "content": text}}

    def write(path, entries):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))

    slug = str(project).replace("/", "-")
    inside, home = str(project), str(folder)
    write(projects / slug / "a.jsonl", [
        {"type": "custom-title", "customTitle": "orchard-worker"},
        user(0, "build it", inside),
        reply(1, 10, "claude-opus-5-5", inside, output=100),
        reply(1, 11, "claude-opus-5-5", inside, output=50),  # a later streamed copy, smaller, so keeping the last copy fails
        reply(2, 20, "claude-opus-5-5", inside, speed="fast", geo="us"),
        reply(3, 30, "claude-haiku-5-5", inside, read=200_000),
        reply(4, 40, "claude-opus-9-9", inside),
    ])
    for n, offset in ((1, 50), (2, 400)):
        write(projects / slug / "a" / "subagents" / f"agent-{n}.jsonl", [
            user(offset, "Read judge.md, then judge change 7.", inside),
            reply(10 + n, offset + 5, "claude-sonnet-5-5", inside)])
    write(projects / home.replace("/", "-") / "b.jsonl", [
        user(0, "look at orchard", home),
        reply(20, 10, "claude-opus-5-5", home, text="orchard is the project"),
        reply(21, 20, "claude-opus-5-5", home, text="orchard tests pass")])
    write(projects / home.replace("/", "-") / "c.jsonl", [
        user(0, "something else", home),
        reply(30, 10, "claude-opus-5-5", home, text="orchard mentioned once"),
        reply(31, 20, "claude-opus-5-5", home, text="unrelated"),
        reply(32, 30, "claude-opus-5-5", home, text="unrelated")])
    os.environ["CLAUDE_CONFIG_DIR"] = str(folder / "config")
    table = json.loads(PRICE_TABLE.read_text())
    data = count(project, (now - 7200, now), table)
    lines, added = report(data)
    taken = {session["session"] for session in data["sessions"]}

    def step(name, ok):
        results.append(ok)
        print(f"ok {name}" if ok else f"fail {name}")

    step("a session started at home that worked on the project is taken", "b" in taken)
    step("a session that only mentioned the project is left out", "c" not in taken)
    model = {bucket[0]: bucket for bucket in data["breakdowns"]["model"]}
    opus = model["claude-opus-5-5"]
    step("a streamed reply counts once at its largest usage", opus[1] == 4 * 1110)
    expected = (10 * 4 + 100 * 20 + 1000 * 0.2) / 1e6
    step("fast mode and a us inference_geo multiply the price", abs(opus[2] - (3 * expected + expected * 2 * 1.1)) < 1e-9)
    haiku = model["claude-haiku-5-5"]
    step("a haiku prompt over 100k tokens takes the higher rate", abs(haiku[2] - (10 * 0.5 + 100 * 2.5 + 200_000 * 0.05) / 1e6) < 1e-9)
    step("a model the table lacks is named and never priced at zero silently",
         "claude-opus-9-9" in data["unpriced"] and any(line.startswith("WARNING unpriced claude-opus-9-9") for line in lines))
    validity = {bucket[0]: bucket for bucket in data["breakdowns"]["validity"]}
    step("a second judge of the same change counts as redone", "redone: judged again" in validity)
    first = keep(project, dict(data, window=[now - 9000, now - 3600]))
    second = keep(project, data)
    step("a kept report names the newest earlier one as previous", first is None and second is not None and second.name < f"{time.strftime('%Y-%m-%dT%H%M', time.gmtime(now))}.json")
    main_checkout, worktree = folder / "repository", folder / "repository-worktree"
    git = ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid"]
    subprocess.run(["git", "init", "-q", str(main_checkout)], check=True)
    subprocess.run([*git, "-C", str(main_checkout), "commit", "-q", "--allow-empty", "-m", "start"], check=True)
    subprocess.run(["git", "-C", str(main_checkout), "worktree", "add", "-q", str(worktree)], check=True)
    keep(worktree, data)
    shelf = main_checkout / ".homework" / "cost-reports" / "repository"
    excluded = (main_checkout / ".git" / "info" / "exclude").read_text().splitlines()
    step("a count kept from a worktree lands on the main checkout's shelf and is excluded",
         len(list(shelf.glob("*.json"))) == 1 and not (worktree / ".homework").exists() and "/.homework/" in excluded)
    kinds = {bucket[0]: bucket for bucket in data["breakdowns"]["token kind"]}
    step("each token kind is priced at its own rate", abs(kinds["output"][2] - (3 * 0.002 + 0.002 * 2.2 + 100 * 2.5 / 1e6 + 2 * 0.001)) < 1e-9)
    step("every breakdown adds to 100%", added)
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args == ["fixtures"]:
        return fixtures()
    options, words, index = {}, [], 0
    while index < len(args):
        if args[index] in SWITCHES:
            options[args[index]] = True
            index += 1
        elif args[index] in FLAGS and index + 1 < len(args):
            options[args[index]] = args[index + 1]
            index += 2
        elif args[index].startswith("-"):
            print(__doc__, file=sys.stderr)
            return 2
        else:
            words.append(args[index])
            index += 1
    now = time.time()
    start = when(options.get("--since", ""), now)
    end = when(options["--until"], now) if "--until" in options else now
    if len(words) != 1 or start is None or end is None or not pathlib.Path(words[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    table = json.loads(pathlib.Path(options.get("--prices", PRICE_TABLE)).read_text())
    data = count(words[0], (start, end), table, options.get("--name"))
    lines, added = report(data)
    print("\n".join(lines))
    if "--json" in options:
        pathlib.Path(options["--json"]).write_text(json.dumps(data, ensure_ascii=False, indent=1))
    if "--keep" in options:
        print(f"previous report: {keep(words[0], data) or 'none'}")
    return 0 if added else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
