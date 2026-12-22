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


def entries_of(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            lines = handle.readlines()
    except OSError:
        return None
    entries = []
    for line in lines:
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            pass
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
