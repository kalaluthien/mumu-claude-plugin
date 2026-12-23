import glob
import json
import os
import re
from datetime import datetime

import claude_config

SIGNAL = "Wrap-up signal:"
# what Claude Code, its auto mode classifier and the hooks and scripts here print when they refuse a step
REFUSED_BY_CODE = re.compile(r"hook error|<tool_use_error>Blocked|denied by (?:the )?(?:Claude Code )?auto mode|denied by a built-in"
                             r"|Blocked by classifier|classifier denied|Permission (?:to use \w+|for this \w+)\b.{0,300}? has been denied"
                             r"|requested permissions|contains multiple operations|requires approval|nothing in this command ran|nothing posted")

# no word boundary before a prefix, since a token glued to Hangul has none
SECRET = re.compile(r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|github_pat_\w{20,}|glpat-[\w-]{20,}|npm_[A-Za-z0-9]{30,}"
                    r"|sk-[\w-]{20,}|sk_(?:live|test)_\w{16,}|AKIA[0-9A-Z]{16}|AIza[\w-]{35}|xox[abprs]-[\w-]{10,}"
                    r"|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"
                    r"|(?i:bearer\s+|authorization:\s*\w+\s+)[\w.~+/-]{8,}=*|(?<![\w.-])[\w.-]+:[^/\s@:]+(?=@[\w-])"
                    # a count of tokens is no secret
                    r"|(?i:(?![\w-]*tokens\W{1,4}(?:\d[\d,.]*[km]?|none|null)(?![\w-]))(?:--?[\w-]*(?:password|passwd|secret|api[_-]?key|token)[\w-]*[\s=]+"
                    r"|[\w-]*(?:password|passwd|secret|api[_-]?key|token)[\w-]*(?:\\*[\"'])?\s*[=:]\s*))"
                    # a list of quoted values, a quoted one to its closing quote, whose escapes a command within a command repeats, or a bare
                    # word; a quote before a space or punctuation closes the string that holds the name, and opens no value
                    r"(?:\[\s*\\*[\"'][^\]\n]*\]?|(?P<quote>\\*[\"'])(?![\s,;:.&|)\]}]|(?P=quote))[^\n]+?(?P=quote)|[\"']?[^\s\"',}]+)")


def masked(value):
    """A value as text with its secrets masked, each string before JSON escapes the quotes that show where a secret starts."""
    def inside(part):
        if isinstance(part, dict):
            return {key: inside(held) for key, held in part.items()}
        if isinstance(part, list):
            return [inside(held) for held in part]
        return SECRET.sub("<secret>", part) if isinstance(part, str) else part
    done = inside(value)
    return done if isinstance(value, str) else SECRET.sub("<secret>", json.dumps(done, ensure_ascii=False))


def entries_of(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            lines = handle.readlines()
    except OSError:
        return None
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def blocks_of(entry, kind):
    # Claude Code also records each request, which repeats the blocks of earlier entries
    if entry.get("type", "user") not in ("assistant", "user"):
        return []
    body = (entry.get("message") or {}).get("content")
    return [block for block in body if isinstance(block, dict) and block.get("type") == kind] if isinstance(body, list) else []


def text_of(block):
    body = block.get("content")
    return body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)


def loaded(entries):
    attachments = [entry.get("attachment") or {} for entry in entries]
    return list(dict.fromkeys(file["path"] for attachment in attachments if attachment.get("type") == "instructions"
                              for file in attachment.get("files") or [] if isinstance(file, dict) and file.get("path")))


def seconds(stamp):
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def message_in(entry):
    """The sender's kind and the text of a message sent to the agent; one that came while it worked is an attachment, not a user entry."""
    attachment = entry.get("attachment") or {}
    if attachment.get("type") == "queued_command":
        origin, body = attachment.get("origin"), attachment.get("prompt")
    elif entry.get("type") == "user":
        origin, body = entry.get("origin"), (entry.get("message") or {}).get("content")
    else:
        return None, ""
    if isinstance(body, list):
        body = " ".join(str(block.get("text", "")) for block in body if isinstance(block, dict) and block.get("type") == "text")
    return (origin or {}).get("kind"), body or ""


def starts_turn(entry):
    """Whether a message woke the agent; a tool's result, a skill's text and a compaction carry no origin."""
    return entry.get("type") == "user" and bool(entry.get("origin"))


def is_stop(entry):
    return entry.get("subtype") == "stop_hook_summary"


def asked_at(entry, source):
    said = " ".join(entry.get("hookErrors") or [])
    return is_stop(entry) and SIGNAL in said and f"{source} due" in said


def find(session):
    if os.path.exists(session):
        return session
    found = glob.glob(os.path.join(glob.escape(str(claude_config.folder())), "projects", "*", f"{glob.escape(session)}.jsonl"))
    return found[0] if found else None
