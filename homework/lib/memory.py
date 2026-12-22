"""Read a memory file's frontmatter, the header Claude Code reads, and an index's lines; and say how large a folder of files may grow."""
import json
import os
import re

BUDGET = 40_000  # bytes of files a folder holds: on 17 replayed days under a tenth of later opens met a sleeping file
INDEX_LINES = 100  # of files, awake or asleep; half of what Claude Code loads of an index


def split(text):
    """(frontmatter, body), frontmatter None when the file has none."""
    found = re.match(r"---\n(.*?\n)?---\n", text, re.S)
    return (found.group(1) or "", text[found.end():]) if found else (None, text)


TYPES = ("user", "feedback", "project", "reference")
# a block of indented lines under a top-level `metadata:`, where Claude Code reads `type`
METADATA = re.compile(r"^metadata:[ \t]*\n((?:[ \t]+.*\n?|\n)*)", re.M)
TYPE = re.compile(r"^[ \t]+type:[ \t]*(.*)$", re.M)


def value(text):
    """A YAML scalar of a header line: its trailing ` # comment` and its quotes cut."""
    return re.split(r"\s#", text, maxsplit=1)[0].strip().strip("\"'")


def header_problems(path, text):
    """What is wrong with the header Claude Code reads, one phrase each; empty when the header is whole."""
    front, _ = split(text)
    if front is None:
        return ["no frontmatter"]
    found = []
    name = re.search(r"^name:[ \t]*(.*)$", front, re.M)
    stem = os.path.basename(path)[:-len(".md")]
    if not name or value(name.group(1)) != stem:
        found.append(f"name is not {stem}")
    description = re.search(r"^description:[ \t]*(.*)$", front, re.M)
    if not description or not value(description.group(1)):
        found.append("no description")
    block = METADATA.search(front)
    kind = TYPE.search(block.group(1)) if block else None
    if not kind or value(kind.group(1)) not in TYPES:
        found.append(f"metadata.type is not {', '.join(TYPES[:-1])} or {TYPES[-1]}")
    return found


def description(text):
    """A file's `description`, its quotes cut; empty when it has none."""
    front, _ = split(text)
    found = re.search(r"^description:[ \t]*(.*)$", front or "", re.M)
    if not found:
        return ""
    raw = found.group(1).strip()
    if raw.startswith('"'):
        try:
            # a double-quoted YAML scalar escapes its quotes as JSON does
            return json.loads(raw)
        except ValueError:
            pass
    return value(raw)


def index_line(file):
    """The pattern of a file's index line, `- [<title>](<file>) — <when it applies>`, for a pattern of its name."""
    return rf"- \[(?P<title>[^\]]*)\]\((?P<file>{file})\)\s*—\s*(?P<when>.*)$"


INDEX_LINE = re.compile("^" + index_line(r"[^)]+\.md"), re.M)
# `- <title> — <when it applies>; asleep: `<git command> show <commit>:<path>``, whose file only the history holds
SLEEPING = re.compile(r"^- (?P<title>.+?) — (?P<when>.*); asleep: `(?P<command>git .+)`$")


def index_words(text):
    """Each file an index links, with the words its line gives after the dash."""
    return {match["file"]: match["when"].strip() for match in INDEX_LINE.finditer(text)}


def same_words(first, second):
    return " ".join(first.split()) == " ".join(second.split())
