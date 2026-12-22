#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List what came back across a project's sessions of the last 14 days: failures several sessions met, and what the owner said.

usage: list-repeats.py [<project folder>]   the current folder by default, its worktrees included

A failure is `failure <n> sessions, last <date>: <tool>: <its last line, variable parts masked>`, met in 3 or more sessions, `refused` in place of
`failure` when code refused each; its newest sightings follow as `<transcript>:<line>`. An owner line is `owner <date> <transcript>:<line>: <words>`,
a typed message or an answer to a question. Credentials are masked."""
import glob
import json
import os
import pathlib
import re
import sys
import time
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import claude_config  # noqa: E402
import credentials  # noqa: E402
import transcript  # noqa: E402
import uses  # noqa: E402

DAYS, SESSIONS, EXAMPLES, WIDTH = 14, 3, 3, 200
# urls before paths, so a url is masked whole
VARIABLE = [(re.compile(pattern), mask) for pattern, mask in [
    (r"https?://\S+", "<url>"), (r"/[\w.~@%+-]+(?:/[\w.~@%+-]+)+", "<path>"), (r"\b[0-9a-f]{7,40}\b", "<hash>"),
    (r"(['\"`]).*?\1", "<q>"), (r"\$\w+", "<name>"), (r"\d+", "<n>"), (r"\s+", " ")]]
NOISE = re.compile(r"^(Exit code <n>|<n>|\W+|ok\b.*|</?\w+>)$")
DENIED = re.compile(r"doesn't want to proceed|user denied|rejected by the user", re.I)
HIDDEN = re.compile(r"<(system-reminder|task-notification|pasted_content|command-name|command-message|local-command-\w+)\b.*?</\1[^>]*>|</?command-args>|^\s*Run the [\w:.-]+ skill\b.*", re.S)  # a launch line is no word of the owner


def signature(tool, text):
    """The tool and the last telling line of its error, None when it tells nothing or the owner refused the call."""
    if DENIED.search(text):
        return None
    telling = None
    for line in text.replace("</tool_use_error>", "").splitlines():
        for pattern, mask in VARIABLE:
            line = pattern.sub(mask, line)
        telling = telling if NOISE.match(line.strip()) or not line.strip() else line.strip()[:120]
    return telling and f"{tool}: {telling}"


def spoken(entry):
    """The owner's words in an entry: a message they typed, or each question they answered with the answer."""
    result = entry.get("toolUseResult")
    if isinstance(result, dict) and isinstance(result.get("answers"), dict):
        return [f"{question} -> {answer}" for question, answer in result["answers"].items()]
    if (entry.get("origin") or {}).get("kind") != "human":
        return []
    body = (entry.get("message") or {}).get("content")
    text = body if isinstance(body, str) else " ".join(block.get("text", "") for block in transcript.blocks_of(entry, "text"))
    return [text]


def read(path, top, oldest):
    """(failures, owner lines) of a transcript of the repository at top, None for another's or one no person started."""
    tools, failures, owner, cwd = {}, [], [], None
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for number, line in enumerate(handle, 1):
            if cwd and not any(mark in line for mark in ('"type":"tool_use"', '"is_error":true', '"kind":"human"', '"answers"')):
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if str(entry.get("entrypoint", "")).startswith("sdk"):
                return None
            if not cwd and entry.get("cwd"):
                cwd = entry["cwd"]
                if uses.top(cwd) != top:
                    return None
            when = transcript.seconds(entry.get("timestamp")) or 0
            if when < oldest:
                continue
            tools.update({block.get("id"): block.get("name") for block in transcript.blocks_of(entry, "tool_use")})
            for block in transcript.blocks_of(entry, "tool_result"):
                text = credentials.redact(transcript.text_of(block))[0]  # before a mask or a cut hides what a credential looks like
                key = block.get("is_error") and signature(tools.get(block.get("tool_use_id"), "?"), text)
                if key:
                    failures.append((key, when, number, bool(transcript.REFUSED_BY_CODE.search(text))))
            for text in spoken(entry):
                words = " ".join(HIDDEN.sub("", credentials.redact(text)[0]).split())
                if words and not words.startswith("[Request interrupted"):
                    owner.append((when, number, words[:WIDTH]))
    return failures, owner


def day(seconds):
    return time.strftime("%Y-%m-%d", time.localtime(seconds))


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) > 1 or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    top, oldest = uses.top(os.path.abspath(args[0] if args else ".")), time.time() - DAYS * 86400
    met, said, count = defaultdict(list), [], 0
    for path in glob.glob(os.path.join(glob.escape(str(claude_config.folder())), "projects", "*", "*.jsonl")):
        found = read(path, top, oldest) if os.path.getmtime(path) >= oldest else None
        if not found:
            continue
        count += 1
        for key, when, number, refused in found[0]:
            met[key].append((when, path, number, refused))
        said += [(when, f"{path}:{number}: {words}") for when, number, words in found[1]]
    lines = []
    sessions = {key: len({path for _, path, _, _ in sightings}) for key, sightings in met.items()}
    for key in sorted((key for key in met if sessions[key] >= SESSIONS), key=lambda key: -sessions[key]):
        newest = {path: (path, number) for _, path, number, _ in sorted(met[key])}
        lines.append(f"{'refused' if all(sighting[3] for sighting in met[key]) else 'failure'} {sessions[key]} sessions, last {day(max(met[key])[0])}: {key}")
        lines += [f"  {path}:{number}" for path, number in list(newest.values())[-EXAMPLES:]]
    lines += [f"owner {day(when)} {rest}" for when, rest in sorted(said)]
    print("\n".join([*lines, f"{count} sessions of {top} in {DAYS} days"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
