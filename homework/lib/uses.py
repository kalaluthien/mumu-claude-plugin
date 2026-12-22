"""Which files past sessions opened while they worked, read from the transcripts, the only record of it.

An open is a Read of the file, or a Bash command that names its path, its name after a `cd`, or `git … show <commit>:<path>`, the command a
sleeping file leaves. A wrap-up's own opens, its subagents' too, are left out, since they tidy a file and show no need of it."""
import concurrent.futures
import dataclasses
import functools
import glob
import json
import os
import re
import shlex
import time

import claude_config
import transcript

DAYS = 30  # what Claude Code keeps by default, so an older open cannot be counted anyway
WORKERS = 4
SIGNAL = transcript.SIGNAL.encode()
CALL, REQUEST = b'"type":"tool_use"', b'{"type":"api-request-blob"'  # a request repeats the calls before it
ENDINGS = (b".md", b".rst", b".adoc")
NAME = re.compile(r"[\w~$./{},+-]+\.(?:mdx?|rst|adoc)\b")
# a call of git up to the end of its own command, a separator inside quotes left in it
GIT = re.compile(r"""\bgit\s(?:'[^']*'|"[^"]*"|[^;&|\n'"])*""")
QUOTED = re.compile(r"""(["'])([^"'\n]+\.(?:mdx?|rst|adoc))\1""")  # one path that holds a space
FOLDER = re.compile(r"""\bcd\s+("[^"]+"|'[^']+'|[^\s"';&|]+)""")
# a background call's end names the call; a subagent's report, which comes first, only the agent its launch printed
LAUNCHED = re.compile(rb'"agentId":"([^"]+)"')
REPORTED = re.compile(rb'(?:<tool-use-id>|"senderTaskId":")([^<"]+)')
BRACES = re.compile(r"^(.*)\{([^{}]*)\}(.*)$")


@dataclasses.dataclass
class Session:
    """One session a person started: the top of its repository, when it began, and each file it opened, a sleeping one as `<commit>:<path>` too."""
    root: str
    start: float
    opened: set


def plain(path, folder="/"):
    """The one name of a path as a command wrote it, a worktree's file taken as its repository's; by its text alone, since a past command may name
    a folder this session must not touch."""
    path = os.path.join(folder, os.path.expanduser(path.replace("${HOME}", "~", 1).replace("$HOME", "~", 1)))
    return re.sub(r"/\.claude/worktrees/[^/]+", "", re.sub(r"^/private(?=/(?:tmp|var)/)", "", os.path.normpath(path)))


@functools.cache
def top(folder):
    """The top of the repository a session worked in, a worktree's own repository, else its folder; read from the disk, since git answers nothing in a removed worktree."""
    here = folder = plain(folder)
    while here != os.path.dirname(here):
        beside = os.path.join(here, ".git")
        if os.path.isfile(beside):  # a worktree's, which names its repository's own
            with open(beside, encoding="utf-8") as handle:
                return plain(handle.read().removeprefix("gitdir:").strip().split("/.git/worktrees/")[0], here)
        if os.path.exists(beside):
            return here
        here = os.path.dirname(here)
    return folder


def shown(command, cwd):
    """(repository's folder, `<commit>:<path>`) of each `git show <commit>:<path>` in a command."""
    for call in GIT.findall(command):
        try:
            words = shlex.split(call)
        except ValueError:  # an open quote, so no whole call
            continue
        if "show" not in words:
            continue
        options, rest = " ".join(words[:words.index("show")]), words[words.index("show") + 1:]
        at = next((word.rstrip(")`") for word in rest if ":" in word and not word.startswith("-")), None)
        if not at:
            continue
        beside, inside = re.search(r"--git-dir[ =](.+?)\.git(?![\w/])", options), re.search(r"\s-C (\S+)", options)
        yield plain(beside[1], cwd) if beside else plain(inside[1], cwd) if inside else top(cwd), at


def named(command, cwd):
    """The files a Bash command names, and each `<commit>:<path>` it shows."""
    found = set()
    for base, at in shown(command, cwd):
        found |= {plain(at.split(":", 1)[1], base), at}
    if found:
        command = GIT.sub("", command)
    moves = [(match.start(), plain(match[1].strip("\"'"), cwd)) for match in FOLDER.finditer(command)]
    for match in [*NAME.finditer(command), *QUOTED.finditer(command)]:
        written = match[match.lastindex or 0]
        braces = BRACES.match(written)
        folder = next((to for start, to in reversed(moves) if start < match.start()), cwd)
        for name in [braces[1] + part + braces[3] for part in braces[2].split(",")] if braces else [written]:
            found.add(plain(name, folder))
    return found


def read(path):
    """(working folder, start, opened, wrap-ups) of one transcript file, each wrap-up its start and end; None for one no person started.
    A wrap-up runs from the hook's signal or the skill's call to the next stop, and again when what it launched reports back."""
    cwd, start, now, opened, wraps, wrapping, launched = None, None, None, set(), [], False, set()
    with open(path, "rb") as handle:
        for line in handle:
            if line.startswith(REQUEST):
                continue
            # the cheap looks come first, on bytes, since the transcripts hold gigabytes and few lines count
            call = CALL in line and b'"type":"assistant"' in line and (wrapping or b"Skill" in line or any(ending in line for ending in ENDINGS))
            stop = b'"stop_hook_summary"' in line
            back = launched and b'"type":"user"' in line and (b"<tool-use-id>" in line or b'"senderTaskId"' in line)
            if wrapping and b'"async_launched"' in line:
                launched.update(LAUNCHED.findall(line))
            if cwd and start and not (call or stop or back):
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if str(entry.get("entrypoint", "")).startswith("sdk"):
                return None
            cwd = cwd or entry.get("cwd")
            now = transcript.seconds(entry.get("timestamp")) or now
            start = start or now
            calls = transcript.blocks_of(entry, "tool_use") if entry.get("type") == "assistant" else []
            was, reported = wrapping, REPORTED.findall(line) if back else ()
            if transcript.is_stop(entry):
                wrapping = SIGNAL in line
            elif not launched.isdisjoint(reported) or any(str((block.get("input") or {}).get("skill", "")).endswith("wrap-up") for block in calls):
                wrapping = True
            if wrapping and not was:
                wraps.append([now, float("inf")])
            elif was and not wrapping:
                wraps[-1][1] = now
            if wrapping:
                launched.update(str(block.get("id")).encode() for block in calls)
                continue
            for block in calls if cwd else ():
                given = block.get("input") or {}
                if block.get("name") == "Read":
                    opened.add(plain(str(given.get("file_path", "")), cwd))
                elif block.get("name") == "Bash":
                    opened |= named(str(given.get("command", "")), cwd)
    return (cwd, start, opened, wraps) if cwd and start else None


def sessions():
    """Every session of the last DAYS days, its subagents' opens counted as its own."""
    folder = os.path.join(glob.escape(str(claude_config.folder())), "projects", "*")
    oldest = time.time() - DAYS * 86400
    paths = [path for pattern in ("*.jsonl", "*/subagents/**/*.jsonl") for path in glob.glob(os.path.join(folder, pattern), recursive=True)
             if os.path.getmtime(path) >= oldest]
    found, wrapped = {}, {}
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        for path, result in zip(paths, pool.map(read, paths, chunksize=16)):
            if not result:
                continue
            session = path.split("/subagents/")[0].removesuffix(".jsonl")
            cwd, start, opened, wraps = result
            if "/subagents/" not in path:
                found[session], wrapped[session] = Session(top(cwd), start, opened), wraps
            elif session in found and not any(began <= start <= ended for began, ended in wrapped[session]):
                found[session].opened |= opened
    return list(found.values())
