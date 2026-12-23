import json
import re

BUDGET = 40_000  # bytes of files a folder holds: on 17 replayed days under a tenth of later opens met a sleeping file
INDEX_LINES = 100  # of files, awake or asleep; half of what Claude Code loads of an index
# `- <title> — <when it applies>; asleep: `<git command> show <commit>:<path>``, whose file only the history holds
SLEEPING = re.compile(r"^- (?P<title>.+?) — (?P<when>.*); asleep: `(?P<command>git .+)`$")


HEADER = re.compile(r"\A---\n(.*?\n)??---\n", re.S)


def field(text, name):
    header = HEADER.match(text)
    line = header and re.search(rf"^{name}:[ \t]*(.*?)[ \t]*$", header[1] or "", re.M)
    value = line[1] if line else ""
    try:
        # a double-quoted YAML scalar escapes its quotes as JSON does
        return json.loads(value) if value.startswith('"') else value.strip("'")
    except ValueError:
        return value


def index_line(file):
    """The pattern of `- [<title>](<file>) — <when it applies>`, for a pattern of the file's name."""
    return rf"- \[(?P<title>[^\]]*)\]\((?P<file>{file})\)\s*—\s*(?P<when>.*)$"
