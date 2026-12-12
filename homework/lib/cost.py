"""Price Claude Code replies at the wrap-up skill's price table, and keep one repository's spend since its last cost report."""
import fcntl
import json
import os
import pathlib
import re
import time
from datetime import datetime

PRICE_TABLE = pathlib.Path(__file__).resolve().parents[1] / "skills" / "wrap-up" / "assets" / "price-table.json"
TOKEN_KINDS = ("input", "write_5m", "write_1h", "read", "output")
LIMIT = 500.0  # dollars since the last report; a backtest of two weeks gave a cue about once a day of heavy work
OFFSETS_KEPT = 2000
HOURS = 24.0  # since the last report or cue, so a heavy day gives one cue, not one every few hours


def seconds(stamp):
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def table():
    return json.loads(PRICE_TABLE.read_text())


def model_key(model):
    return re.sub(r"-\d{8}$", "", model or "")


def usage_of(entry):
    raw = entry["message"]["usage"]
    cache = raw.get("cache_creation") or {}
    write_1h = cache.get("ephemeral_1h_input_tokens", 0) or 0
    write_5m = cache.get("ephemeral_5m_input_tokens", 0) or 0
    # an older transcript gives only the total cache write, which is priced as the 5-minute kind
    write_5m += max((raw.get("cache_creation_input_tokens", 0) or 0) - write_1h - write_5m, 0)
    return {"input": raw.get("input_tokens", 0) or 0, "write_5m": write_5m, "write_1h": write_1h,
            "read": raw.get("cache_read_input_tokens", 0) or 0, "output": raw.get("output_tokens", 0) or 0,
            "speed": raw.get("speed"), "geo": raw.get("inference_geo")}


def price_of(prices, model, usage):
    """Dollars for one reply per token kind, None when the table lacks its model."""
    row = prices["models"].get(model_key(model))
    if row is None:
        return None
    prompt = usage["input"] + usage["write_5m"] + usage["write_1h"] + usage["read"]
    rates = row["over_100k"] if "over_100k" in row and prompt > 100_000 else row
    times = (row.get("fast", 1) if usage["speed"] == "fast" else 1) * (prices.get("geo_us", 1) if usage["geo"] == "us" else 1)
    return {kind: usage[kind] * rates[kind] * times / 1e6 for kind in TOKEN_KINDS}


def billed(entry):
    message = entry.get("message") or {}
    return entry.get("type") == "assistant" and isinstance(message, dict) and message.get("usage") and message.get("model") != "<synthetic>"


def spend(entries, prices):
    """Dollars of the replies among ENTRIES, each streamed reply once at its largest; a model the table lacks adds nothing here, since
    count-cost.py names it when the report runs."""
    replies = {}
    for entry in entries:
        if not billed(entry):
            continue
        key = (entry["message"].get("id"), entry.get("requestId"))
        dollars = sum((price_of(prices, entry["message"].get("model"), usage_of(entry)) or {}).values())
        replies[key] = max(replies.get(key, 0.0), dollars)
    return sum(replies.values())


def exclude(common):
    """Add `/.homework/` to the common folder's `info/exclude`, so no repository shows homework's data as untracked."""
    line = b"/.homework/"
    path = pathlib.Path(common) / "info" / "exclude"
    # bytes, since the person's patterns may be in any encoding
    old = path.read_bytes() if path.exists() else b""
    if line not in old.splitlines():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(old + b"\n" * bool(old and not old.endswith(b"\n")) + line + b"\n")


def reports(checkout):
    return pathlib.Path(checkout) / ".homework" / "cost-reports"


def ledger_path(checkout):
    return pathlib.Path(checkout) / ".homework" / "cost-since-report.json"


def limits():
    """The cue's dollars and hours, HOMEWORK_COST_LIMIT and HOMEWORK_COST_HOURS when they hold numbers."""
    def number(name, default):
        try:
            return float(os.environ.get(name, default))
        except ValueError:
            return default
    return number("HOMEWORK_COST_LIMIT", LIMIT), number("HOMEWORK_COST_HOURS", HOURS)


def add(checkout, common, files, may_cue=True, now=None):
    """Add a stop's new spend to the repository's ledger and say whether a cost report is due: (spent, limit, due).

    Each transcript file, the session's and its subagents', is read from where the last stop left it, so a stop with no new reply adds nothing. A report kept
    since the ledger's start begins the count again. Only a stop that MAY_CUE, one that can ask, starts the hours again, so a cue no one
    saw is not lost."""
    now = time.time() if now is None else now
    prices = table()
    path = ledger_path(checkout)
    path.parent.mkdir(parents=True, exist_ok=True)
    exclude(common)
    with open(str(path) + ".lock", "ab") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            ledger = json.loads(path.read_text())
        except (OSError, ValueError):
            ledger = {}
        ledger = {"spent": 0.0, "since": now, "cued": 0.0, "offsets": {}, **(ledger if isinstance(ledger, dict) else {})}
        kept = sorted(reports(checkout).glob("**/*.json"), key=lambda report: report.stat().st_mtime)
        if kept and kept[-1].stat().st_mtime > ledger["since"]:
            ledger.update(spent=0.0, since=kept[-1].stat().st_mtime)
        entries = []
        for file in files:
            start = ledger["offsets"].get(str(file), 0)
            try:
                with open(file, "rb") as handle:
                    handle.seek(start)
                    chunk = handle.read()
            except OSError:
                continue
            # a line still being written waits for the next stop
            whole = chunk[:chunk.rfind(b"\n") + 1]
            ledger["offsets"][str(file)] = start + len(whole)
            for line in whole.splitlines():
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                # a file first seen now, such as a session older than the ledger, counts only what came after the count began
                if start or (seconds(entry.get("timestamp")) or now) >= ledger["since"]:
                    entries.append(entry)
        # the newest offsets only, so the ledger stays small
        ledger["offsets"] = dict(list(ledger["offsets"].items())[-OFFSETS_KEPT:])
        ledger["spent"] += spend(entries, prices)
        limit, hours = limits()
        due = may_cue and ledger["spent"] >= limit and now - max(ledger["since"], ledger["cued"]) >= hours * 3600
        if due:
            ledger["cued"] = now
        written = str(path) + ".new"
        pathlib.Path(written).write_text(json.dumps(ledger))
        os.replace(written, path)
    return ledger["spent"], limit, due
