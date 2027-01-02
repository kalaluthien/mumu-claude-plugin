#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check every tracked file: Python compiles, manifests parse, Markdown links resolve, to an anchor where they name one (only an unquoted ATX heading gives one: a quoted heading, a setext heading, one on a list marker's line and an HTML `id` or `name` give none, one in an HTML comment still gives one, and a reference link or a combining mark in a heading is not slugged as GitHub does; emphasis around a code span, a double-backtick code span, an HTML comment inside a heading and a heading indented four spaces under a list item are not slugged as GitHub does either), each plugin's manifest names its folder and the marketplace lists it, each hook, monitor and module path a manifest names exists, a command's file executable, each skill or `.github` script answers an unknown flag with exit 2, `usage:` on stderr and nothing on stdout, and `--help` with exit 0, `usage:` on stdout and nothing on stderr, no plugin file, function or import is unreached, no plugin file names another plugin's file or skill or is a symlink resolving outside its plugin, no skill file sits outside the skill folder hierarchy, no plugin file name or environment variable it reads breaks its kind's form, no plugin holds a change its `version` does not cover, no script a plugin replays takes an unknown option as data, and every fixture runner passes: each `replay-*.py` or `replay-*.ts` directly in a `fixtures/` folder, each run with no argument, each `scripts/` script whose usage lists a `fixtures` call, run with it, and each step a skill script lists by a `steps` call in its usage, one per line, run as its own call with that step's word and replayed while its skill's folder and its plugin's `lib/` stay the same, one at a time and more while the machine's 1-minute load is below its CPU count, each start waiting for a fixture job's end on the machine, as LoadGate says, and each run holding one of the machine's job slots, half the CPU count of them or the number in `check-job-slots/count` under `CLAUDE_CONFIG_DIR`, else under `~/.claude`, but for the copies `--only` runs at once, with stand-in `claude` and `herdr` first on PATH so none starts a live session. A `fixtures/replay-option-calls.py` calls each script of its part with `--help` and an unknown option at each word position and must exit 0 and print a summary line, its run holding a job slot too.

usage: check-repository.py [--skip-fixtures] [--fresh [runner]...] [root]   (--skip-fixtures: no fixture runner, for a runner that checks a copy; --fresh: run each runner named, or every runner when none is named, even when it passed on the same files; a runner is its path from root, or its path and step, as a `fixture` line prints it)
usage: check-repository.py --only <runner>... [root]   (no other check: each runner named alone, then, if it passed, many times at once, to tell a fault that shows only under load; each copy is told by CHECK_CASES how many of its cases to run at once, so that all together stay within a few a core)
With MACHINE_HELD set, as a turn at the machine sets it, runners start as fast as the machine's job slots let them, whatever the load of others.
Each runner of a whole check, other than a step, is told by CHECK_CASES how many of its cases to run at once: the number the caller set, else the cores over the job slots, about a case a core in all.

Prints one failure per line as `<kind> <path>: <detail>`, `unreached` lines being list-unreached.py's, `shared` lines
list-cross-plugin-names.py's, `unreleased` lines list-unreleased.py's, `unpublished` lines list-unpublished.py's and `misplaced` lines list-misplaced-references.py's, `misnamed` lines list-misnamed.py's, `python` lines a file that names the old interpreter, `call` lines a file that runs a script through the python3 command, `mode` lines a shebang script that is not executable, `header` lines a script that lacks the uv header, `lone` lines list-lone-parts.py's, `invalid` lines list-invalid-plugins.py's, which runs Claude Code's own `claude plugin validate` on each plugin, and `fixture <path>: exit <n>, <last line>` a runner's that failed, each of its other `FAIL` and `option` lines indented beneath, the runners that took longest at their last pass started first, and `note` lines, which fail nothing, compare-tool-versions.py's and `note <path>: skip…`, what a runner that passed, now or in the pass replayed, said it left out, then a summary line, and exits 0 only when nothing failed. A fixture runner, other than a step, runs offline: its home a new empty folder, no Claude config named, each proxy a closed local port with the loopback address left direct, `git` taking only `file` urls, and a `curl`, `wget`, `gh`, `claude` and `herdr` first on PATH that refuse. A Python fixture runner that passed is not run again by any session of the repository while each file under the root it, or a Python process it started, opened or imported has the same bytes and mode, each folder it listed or opened the same names of the same kind and each path it statted, entered or changed the same kind, size and mode, none of them now a link, as a `sitecustomize` the check puts first on `PYTHONPATH` traces, the import system's own listings aside, so a module an import failed to find, a file's times, a read by C code that raises no audit event, such as `sqlite3`'s or the `stat` of a listing's entry, or a read a process made before it replaced itself with a traced Python, as a version manager's wrapper named `python…` or a Python run with `-I` may, is not seen; a read whose note the trace cannot write fails with that error; a run whose read path changed after it began keeps no record, and a record another version of this check wrote is not read; a run the trace cannot see whole (a process that wrote no start line of its own, as a Python one does without the trace, with `-I` or behind another `sitecustomize`, any program other than Python, such as a shell, `git`, `nice` or `cat`, or a script whose first line passes Python an option, an `os` call the trace does not know, such as `os.system`, a read through a link of the root, a listing given no path, a path relative to a folder since removed or to a `dir_fd` that `os.open` did not give) and a TypeScript runner are not run again while their files stay the same: their plugin's folder, `.github/`, `.claude-plugin/` and the root files (every file for one in `.github/` or whose source names `.github`). The summary counts each as replayed; a failed runner always runs. While it goes, a file in `check-repository-passes/runs/` of the git common dir says what it did, one JSON record a line, each with its time `at`: `run`, what runs, with its `root` and `pid`; `left`, the parts it will do, `more` when others may follow; `start` and `done`, a part, with what it `said` and its failure as `detail`. The run alone holds the file's lock, no child of it does, and removes the file at its end, so a file no process locks is what a stopped check left, a partial one, whose passes the next check replays; one a day old goes. Standard library only, Python 3.14.
"""

import collections
import concurrent.futures
import contextlib
import fcntl
import functools
import hashlib
import html
import json
import math
import os
import pathlib
import pwd
import re
import select
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parents[1]

MANIFEST_NAMES = {"plugin.json", "hooks.json", "monitors.json"}
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE_LINK = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+)(?:\s+[\"'(][^)]*)?\)")
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(\S+)")
COMMAND_PATH = re.compile(r'^"\$\{CLAUDE_PLUGIN_ROOT\}"/(\S+)')
UNKNOWN_FLAG = "--no-such-flag"
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)(?:\s+#+)?\s*$")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINKED_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")
TAG = re.compile(r"(?<!\\)</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>")  # an autolink or an escaped bracket is text, so no tag
EMPHASIS = re.compile(r"(?<!\w)(_{1,2})(?=\S)(.+?)(?<=\S)\1(?!\w)")
LINE_ANCHOR = re.compile(r"L\d+(?:-L\d+)?")
ROOT_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([A-Za-z0-9_./-]+)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
PLACEHOLDER = set("<*{")
RUNNER = re.compile(r"(?:^|/)fixtures/replay-[^/]+\.(?:py|ts)$")
FIXTURES_CALL = re.compile(r"^(?:usage:)? *\S+\.py fixtures\b", re.M)  # a skill script that checks the fixtures beside it
STEPS_CALL = re.compile(r"^(?://|#)? *usage: *\S+ steps\b", re.M)  # a skill script whose steps run one by one, each on its skill's files
INTERPRETERS = {".py": [sys.executable], ".ts": ["bun"], ".cjs": ["node"]}
# `uv run --script` starts the check from a new temporary environment each run, so a pass is kept under the interpreter behind it
INTERPRETER = "{} {}".format(os.path.realpath(sys.executable), sys.version)
STEPS_SECONDS = 60  # a `steps` call only prints its words
RUNNER_SECONDS = 1200  # how long a runner may start and end no process, not how long it runs, since on a busy machine a sound one runs for hours
LOOK_SECONDS = 5  # between two looks at the processes below a runner
STAND_IN = "#!/bin/sh\necho 'a fixture runner may not start a live session' >&2\nexit 1\n"
NETWORK_STAND_IN = "#!/bin/sh\necho 'a fixture runner may not reach the network' >&2\nexit 1\n"
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
TRACE = "CHECK_REPOSITORY_TRACE"
OWN_SOURCE = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
# a `sitecustomize` every Python process a runner starts loads first, writing to TRACE's files its own start, each path it opens, lists, stats or changes and each program it starts
TRACER = """# check-repository trace
import os, sys


def _tracer(folder):
    try:
        with open(os.path.join(folder or ".", "sitecustomize.py")) as handle:
            return handle.readline() == "# check-repository trace\\n"
    except OSError:
        return False


_logs = [] if hasattr(sys, "check_repository_trace") else [log for log in os.environ.get("CHECK_REPOSITORY_TRACE", "").split(os.pathsep) if log]
sys.check_repository_trace = True
if _logs:
    import json
    from _frozen_importlib_external import source_from_cache as _source_from_cache
    _getcwd, _getpid, _open, _write, _close, _fstat, _join = os.getcwd, os.getpid, os.open, os.write, os.close, os.fstat, os.path.join

    def _full(path):
        # None for a path the record could not name, as a relative one cannot be once its folder is removed
        try:
            path = os.fsdecode(path)
            return path if path.startswith(os.sep) else _join(_getcwd(), path)
        except Exception:
            return None

    def _source(path):
        # None unless PATH is a compiled module's bytecode, which an import opens alone, kept beside its source or under `sys.pycache_prefix`
        try:
            return _source_from_cache(_full(path)) if os.fsdecode(path).endswith(".pyc") else None
        except Exception:
            return None

    def _note(kind, path=os.sep, extra=None):
        if isinstance(path, int):
            return
        path = _full(path)
        line = (json.dumps([_getpid(), "unseen" if path is None else kind, path, extra]) + "\\n").encode()
        for log in _logs:
            # opened for each note, since a runner may close or reuse a descriptor kept; a note that fails stops the call it is for
            handle = _open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                _write(handle, line)
            finally:
                _close(handle)

    def _hook(event, args):
        if event == "open":
            if args[0] in _logs:
                return
            # a file opened only to write is what the run made, though whether that worked hangs on the file, or on its folder when made
            if not (isinstance(args[2], int) and args[2] & 3 == os.O_WRONLY):
                _note("file", args[0])
                source = _source(args[0])
                if source:
                    _note("file", source)
            elif args[2] & os.O_CREAT and not args[2] & os.O_EXCL and not isinstance(args[0], int):
                _note("stat", os.path.dirname(os.fsdecode(args[0])))
            else:
                _note("stat", args[0])
        elif event in ("os.listdir", "os.scandir"):
            # the import system lists each folder it searches, and the file it then opens is what the import read; a module it runs lists its own
            if not sys._getframe(1).f_code.co_filename.startswith("<frozen importlib"):
                _note("list", args[0])
        elif event in ("os.posix_spawn", "os.exec"):
            _note("spawn" if event == "os.posix_spawn" else "exec", ".", os.fsdecode(args[0]))
        elif event in ("os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.link", "os.symlink", "os.chmod", "os.utime", "os.chown"):
            # whether a change to a path works hangs on what was there; the last arguments are the `dir_fd`s, -1 or None for none
            paths = args[1:2] if event == "os.symlink" else args[:2] if event in ("os.rename", "os.link") else args[:1]
            folders = args[2:] if event in ("os.rename", "os.link") else args[-1:] * len(paths)
            for path, folder in zip(paths, folders):
                if folder in (None, -1) or isinstance(path, int):
                    _note("stat", path)
                elif _folder(folder) is not None:
                    _note("stat", _join(_folder(folder), os.fsdecode(path)))
                else:
                    _note("unseen")
        elif event in ("os.chdir", "os.truncate", "os.chflags"):
            _note("stat", args[0])
        elif event.startswith("os.") and event not in ("os.fork", "os.kill", "os.killpg", "os.putenv", "os.unsetenv", "os.walk"):
            # `os.system` runs a shell, and a call unknown here may hang on a path in a way no note tells
            _note("unseen")

    sys.addaudithook(_hook)
    import _posixsubprocess
    _fork_exec = _posixsubprocess.fork_exec

    def _forked(*args):
        # `subprocess` and `multiprocessing` start a child here with no event; the arguments are argv, the programs tried, a flag, the
        # descriptors kept and the folder
        _note("spawn", "." if args[4] is None else args[4], os.fsdecode(args[1][0]))
        return _fork_exec(*args)

    # a module loaded before this one holds the function under its own name, as `subprocess` does
    for _module in [module for module in sys.modules.values() if module is not sys.modules[__name__]]:
        for _name, _value in list(getattr(_module, "__dict__", {}).items()):
            if _value is _fork_exec:
                setattr(_module, _name, _forked)

    class _Watched:
        # a class, since a function stored as a class attribute, as Python 3.14's pathlib stores `os.stat`, binds as a method
        def __init__(self, original, kind):
            self.original, self.kind = original, kind

        def __call__(self, path, *args, **options):
            folder = options.get("dir_fd")
            # a path relative to `dir_fd` joins the folder `os.open` gave that descriptor for, and one of no known folder names nothing the record could keep
            full = path if folder is None or isinstance(path, int) else _join(_folder(folder), os.fsdecode(path)) if _folder(folder) is not None else None
            if full is None:
                _note("unseen")
            elif self.kind or folder is not None:
                _note(self.kind or "file", full)
            done = self.original(path, *args, **options)
            if self.kind is None and isinstance(full, (str, os.PathLike)):
                status = _fstat(done)
                _folders[done] = (_full(full), status.st_dev, status.st_ino)
            return done

    _folders = {}

    def _folder(handle):
        # a descriptor number closed and given again names another file, which its device and inode tell
        try:
            path, device, inode = _folders[handle]
            status = _fstat(handle)
        except (KeyError, OSError):
            return None
        return path if (status.st_dev, status.st_ino) == (device, inode) else None

    def _watch(original, kind="stat"):
        watched = _Watched(original, kind)
        for support in ("supports_fd", "supports_dir_fd", "supports_follow_symlinks", "supports_effective_ids"):
            if original in getattr(os, support, ()):
                getattr(os, support).add(watched)
        return watched

    # no audit event marks a stat, and a runner that asks whether a file exists reads it as surely as one that opens it
    # a link `os.readlink` reads is one of the root the record would keep only by what it pointed at
    os.stat, os.lstat, os.access, os.readlink = _watch(os.stat), _watch(os.lstat), _watch(os.access), _watch(os.readlink)
    # the `open` audit event leaves out `dir_fd`, so `os.open` is watched for it
    os.open = _watch(os.open, None)
    # the check trusts a process only by this line, written once the process is watched, since no parent can tell what its child will load
    _note("start", extra=os.getppid())
import importlib.machinery, importlib.util

# a nested check puts its own copy first, and each copy loads the first `sitecustomize` that is no copy
_next = importlib.machinery.PathFinder.find_spec("sitecustomize", [path for path in sys.path if not _tracer(path)])
if _next:
    _module = importlib.util.module_from_spec(_next)
    _next.loader.exec_module(_module)
"""
PROGRESS_SECONDS = 86400  # how long the progress of a stopped check is kept
TRACE_KEPT = 8  # pass records kept per runner, one per set of files it read, so each branch a session checks keeps its own
# a check that serves every plugin sits in .github/, names no plugin and is listed here
LISTERS = (  # each lister's script, the failure lines it prints and its summary line; without the summary a lister that printed nothing would pass
    ("list-unreached.py", "unreached ", re.compile(r"^\d+ files, \d+ unreached$", re.M)),
    ("list-cross-plugin-names.py", "shared ", re.compile(r"^\d+ files, \d+ naming another plugin$", re.M)),
    ("list-unreleased.py", "unreleased ", re.compile(r"^\d+ plugins, \d+ unreleased$", re.M)),
    ("list-unpublished.py", "unpublished ", re.compile(r"^\d+ tags, \d+ unpublished$", re.M)),
    ("list-misplaced-references.py", "misplaced ", re.compile(r"^\d+ skill files, \d+ misplaced$", re.M)),
    ("list-misnamed.py", "misnamed ", re.compile(r"^\d+ files, \d+ misnamed$", re.M)),
    ("list-lone-parts.py", "lone ", re.compile(r"^\d+ plugins, \d+ lone$", re.M)),
    ("list-invalid-plugins.py", "invalid ", re.compile(r"^\d+ plugins, \d+ invalid\b", re.M)),
)


INTERPRETER_CALL = re.compile(rb"python" + rb"3 (?:[^\s`'\"|;)]*\.py\b|[{<$])|spawn(?:Sync)?\(\"python" + rb"3\", \[(?!\"-)")  # uv runs a script by its path under the Python its header pins, which a call through python3 skips, written out, as a placeholder or spawned
SCRIPT_HEADER = b'#!/usr/bin/env -S uv run --script\n# /// script\n# requires-python = ">=3.14"\n# ///\n'  # a script runs by uv under the Python the users have

def list_files(root):
    """Tracked files when root is a git top level, otherwise every file under it."""
    try:
        top = subprocess.run(
            ["git", "-C", root, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        if os.path.realpath(top) == os.path.realpath(root):
            listing = subprocess.run(
                ["git", "-C", root, "ls-files", "-z"],
                capture_output=True, text=True, check=True,
            ).stdout
            return sorted(path for path in listing.split("\0") if path)
    except (OSError, subprocess.CalledProcessError):
        pass
    files = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [name for name in subfolders if name != ".git"]
        for name in names:
            files.append(os.path.relpath(os.path.join(folder, name), root))
    return sorted(name.replace(os.sep, "/") for name in files)


def is_manifest(path):
    name = path.rsplit("/", 1)[-1]
    return path == ".claude-plugin/marketplace.json" or name in MANIFEST_NAMES


def plugin_root(root, path):
    """The nearest folder above path that holds .claude-plugin/plugin.json."""
    parts = path.split("/")[:-1]
    while parts:
        if os.path.isfile(os.path.join(root, *parts, ".claude-plugin", "plugin.json")):
            return os.path.join(root, *parts)
        parts.pop()
    return None


def prose_lines(text):
    """The lines outside fenced code."""
    fence = None
    for line in text.splitlines():
        mark = FENCE.match(line)
        if fence:
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence):
                fence = None
            continue
        if mark:
            fence = mark.group(1)
            continue
        yield line


def anchors(text):
    """The anchors GitHub makes of the unquoted ATX headings, a repeat numbered."""
    found, seen = set(), {}
    for line in prose_lines(text):
        heading = HEADING.match(line)
        title = heading.group(1) if heading else ""
        if not title:
            continue
        # tags, entities and emphasis are markup outside a code span only
        parts = LINKED_TEXT.sub(r"\1", IMAGE.sub("", title)).split("`")
        parts[::2] = [EMPHASIS.sub(r"\2", html.unescape(TAG.sub("", part))) for part in parts[::2]]
        slug = base = "".join(letter for letter in "".join(parts).lower() if letter.isalnum() or letter in " -_").replace(" ", "-")
        while slug in seen:
            seen[base] += 1
            slug = f"{base}-{seen[base]}"
        seen[slug] = 0
        found.add(slug)
    return found


def markdown_targets(text):
    """Link targets outside fenced and inline code."""
    for line in prose_lines(text):
        line = INLINE_CODE.sub("", line)
        for match in INLINE_LINK.finditer(line):
            yield match.group(1)
        reference = REFERENCE_LINK.match(line)
        if reference:
            yield reference.group(1)


def check_markdown(root, path, text, failures):
    """Return the number of links and root paths checked in one file."""
    checked = 0
    folder = os.path.dirname(os.path.join(root, path))
    for target in markdown_targets(text):
        target = target.strip("<>")
        if SCHEME.match(target) or PLACEHOLDER & set(target):
            continue
        local, _, anchor = target.partition("#")
        local = unquote(local.split("?")[0])
        if not local and not anchor:
            continue
        checked += 1
        base = root if local.startswith("/") else folder
        named = os.path.join(base, local.lstrip("/")) if local else os.path.join(root, path)
        if not os.path.exists(named):
            failures.append("link {}: {} does not resolve".format(path, target))
        elif anchor and named.endswith(".md") and not LINE_ANCHOR.fullmatch(anchor):
            with open(named, encoding="utf-8", errors="replace") as handle:
                if unquote(anchor) not in anchors(handle.read()):
                    failures.append("link {}: {} names no heading".format(path, target))
    # A root path is a command or file the skill runs, usually inside code, so code is not skipped.
    for match in ROOT_PATH.finditer(text):
        relative = match.group(1).rstrip(".")
        if PLACEHOLDER & set(relative):
            continue
        checked += 1
        plugin = plugin_root(root, path)
        if plugin is None:
            failures.append("root-path {}: no plugin holds this file".format(path))
        elif not os.path.exists(os.path.join(plugin, relative)):
            failures.append("root-path {}: ${{CLAUDE_PLUGIN_ROOT}}/{} does not exist".format(path, relative))
    return checked


def manifest_paths(name, data):
    """[(path, is_command)] a hooks.json or monitors.json names, the path as written; a TypeError when its shape is not the one Claude Code reads."""
    if name == "monitors.json":
        expect(isinstance(data, list) and all(isinstance(monitor, dict) for monitor in data))
        found = [(monitor.get("command", ""), True) for monitor in data]
    else:
        expect(isinstance(data, dict) and set(data) <= {"description", "hooks", "modules"})
        events, modules = data.get("hooks", {}), data.get("modules", [])
        expect(isinstance(events, dict) and isinstance(modules, list) and all(isinstance(entries, list) for entries in events.values()))
        entries = [entry for listed in events.values() for entry in listed]
        expect(all(isinstance(entry, dict) and isinstance(entry.get("hooks"), list) for entry in entries))
        hooks = [hook for entry in entries for hook in entry["hooks"]]
        expect(all(isinstance(hook, dict) and isinstance(hook.get("type"), str) for hook in hooks))
        found = [(hook.get("command", ""), True) for hook in hooks if hook["type"] == "command"] + [(module, False) for module in modules]
    expect(all(isinstance(path, str) for path, _ in found))
    return found


def expect(holds):
    """A TypeError, which read_shaped names as a wrong shape, unless HOLDS."""
    if not holds:
        raise TypeError("a shape Claude Code does not read")


def string(value):
    """VALUE when it is a string, else a TypeError, which read_shaped names as a wrong shape."""
    if not isinstance(value, str):
        raise TypeError("no string")
    return value


def climbs_out(depth, written):
    """Whether WRITTEN, read from a folder DEPTH levels inside its plugin, steps above the plugin folder at any segment."""
    for segment in written.split("/"):
        depth += -1 if segment == ".." else 0 if segment in ("", ".") else 1
        if depth < 0:
            return True
    return False


def read_shaped(root, path, read, failures):
    """READ applied to the JSON at PATH; None when it does not parse, which the manifest parse names, or, with a line naming PATH, when its shape is not one READ takes."""
    try:
        with open(os.path.join(root, path), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    try:
        return read(data)
    except (AttributeError, TypeError, KeyError):
        failures.append("manifest {}: its shape is not the one Claude Code reads".format(path))
        return None


def check_plugins(root, files, failures):
    """Fail each plugin whose manifest names another folder or the marketplace leaves out, and each hook, monitor or module path that
    names no listed file in its plugin, or a command file that cannot run; returns how many paths it checked."""
    marketplace = ".claude-plugin/marketplace.json"
    # a local plugin's source is a "./<folder>" string; an external one's is an object, which names no folder here
    listed = read_shaped(root, marketplace, lambda data: {(plugin.get("name"), plugin.get("source")) for plugin in data["plugins"]
                                                          if isinstance(plugin.get("source"), str)}, failures)
    if listed is None and not os.path.isfile(os.path.join(root, marketplace)):
        listed = set()
    tracked, checked = set(files), 0
    for path in files:
        parts = path.split("/")
        if parts[1:] == [".claude-plugin", "plugin.json"]:
            name = read_shaped(root, path, lambda data: string(data["name"]), failures)
            if name is None:
                continue
            if name != parts[0]:
                failures.append("manifest {}: name {!r} is not its folder {!r}".format(path, name, parts[0]))
            # a marketplace that does not parse or has the wrong shape is named once already, so it fails no plugin again
            if listed is not None and (parts[0], "./" + parts[0]) not in listed:
                failures.append("manifest {}: lists no plugin {!r} with source ./{}".format(marketplace, parts[0], parts[0]))
        elif len(parts) == 3 and parts[1:] in (["hooks", "hooks.json"], ["monitors", "monitors.json"]):
            for written, is_command in read_shaped(root, path, lambda data: manifest_paths(parts[2], data), failures) or []:
                checked += 1
                command = COMMAND_PATH.match(written)
                if is_command and not command:
                    failures.append('hook {}: command {!r} is not "${{CLAUDE_PLUGIN_ROOT}}"/<path>, written in JSON as "\\"${{CLAUDE_PLUGIN_ROOT}}\\"/<path>"'.format(path, written))
                    continue
                # matched against the listed names, since a case-insensitive disk finds a path whose case differs and a case-sensitive one does not,
                # and walked on disk as written, since normpath drops a trailing slash or a "x/.." the OS walks and refuses
                joined = os.path.join(parts[0], command.group(1)) if is_command else os.path.join(parts[0], parts[1], written)
                target = os.path.normpath(joined)
                if climbs_out(0 if is_command else 1, command.group(1) if is_command else written):
                    failures.append("hook {}: {} leaves its plugin folder, which an installed plugin holds alone".format(path, written))
                elif target not in tracked or not os.path.isfile(os.path.join(root, joined)):
                    failures.append("hook {}: {} names no file".format(path, written))
                elif is_command and not os.access(os.path.join(root, target), os.X_OK):
                    failures.append("hook {}: {} is not executable".format(target, written))
    return checked


def check_scripts(root, files, failures):
    """Call each skill and `.github` script from an empty folder with an unknown flag and with `--help`, and fail each that does not answer
    the first with exit 2, `usage:` on stderr and nothing on stdout, and the second with exit 0, `usage:` on stdout and nothing on stderr;
    returns how many it called."""
    scripts = [path for path in files if path.endswith(".py")
               and (path.count("/") == 1 and path.startswith(".github/") or "/skills/" in path and path.split("/")[-2] == "scripts")]
    with tempfile.TemporaryDirectory() as empty:
        environment = {"PATH": os.environ.get("PATH", ""), "HOME": empty, "PYTHONDONTWRITEBYTECODE": "1"}  # a call leaves no __pycache__ in a root with no .gitignore
        for path in scripts:
            for flag, code, said, silent, rule in ((UNKNOWN_FLAG, 2, "stderr", "stdout", "print the docstring on stderr and exit 2"),
                                                   ("--help", 0, "stdout", "stderr", "print the docstring on stdout and exit 0")):
                try:
                    called = subprocess.run([sys.executable, os.path.join(root, path), flag], cwd=empty, env=environment,
                                            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=30)
                    answer = "exit {}, {} {!r}".format(called.returncode, silent, getattr(called, silent)[:80])
                    wrong = called.returncode != code or "usage:" not in getattr(called, said) or getattr(called, silent)
                except subprocess.TimeoutExpired:
                    answer, wrong = "no answer in 30 s", True
                if wrong:
                    failures.append("usage {}: {} gave {}; {}".format(path, flag, answer, rule))
    return len(scripts)


def files_digest(root, files, folders, with_root_files):
    """A sha-256 of the path, bytes and mode of each file of FILES under one of FOLDERS, or at the root of ROOT when WITH_ROOT_FILES, in order."""
    digest = hashlib.sha256()
    for path in files:
        if any(path.startswith(folder) for folder in folders) or (with_root_files and "/" not in path):
            try:
                with open(os.path.join(root, path), "rb") as handle:
                    digest.update(path.encode() + b"\0" + handle.read() + b"\0" + str(os.access(os.path.join(root, path), os.X_OK)).encode() + b"\0")
            except OSError:
                digest.update(path.encode() + b"\0missing\0")
    return digest.hexdigest()


class Progress:
    """The file that says how far this check of ROOT is; without one, where ROOT is no git checkout or its git dir cannot be written, every call does nothing."""

    def __init__(self, root):
        self.handle, self.under_way, folder = None, None, passes_folder(root)
        with contextlib.suppress(OSError):
            if folder is None:
                return
            folder = folder / "runs"
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.jsonl"):
                with contextlib.suppress(OSError), old.open() as handle:
                    if time.time() - old.stat().st_mtime > PROGRESS_SECONDS:
                        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)  # refused while its run still goes
                        old.unlink()
            self.path = folder / "{}-{}.jsonl".format(time.time_ns(), os.getpid())
            self.handle = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_EXCL, 0o600)
            fcntl.flock(self.handle, fcntl.LOCK_EX)
            self.note(run="whole check", root=str(root), pid=os.getpid(), again="the next check replays each runner that passed")

    def note(self, **record):
        if self.handle is not None:
            with contextlib.suppress(OSError):  # a full disk is no reason to lose the verdict
                os.write(self.handle, (json.dumps({**record, "at": time.time()}) + "\n").encode())  # one write, so records of two threads never mix

    def turn(self, name, failures):
        """The part under way is done, failed when FAILURES grew since it began, and the part NAME starts, or none for None."""
        if self.under_way:
            before, begun = self.under_way
            self.note(done=begun, said="fail" if failures[before:] else "pass", detail="\n".join(failures[before:]))
        self.under_way = name and (len(failures), name)
        if name:
            self.note(start=name)

    def end(self):
        if self.handle is not None:
            with contextlib.suppress(OSError):
                self.path.unlink(missing_ok=True)
            os.close(self.handle)
            self.handle = None


def passes_folder(root):
    """The folder in the git common dir that keeps one marker per runner pass, or None when ROOT is no git checkout."""
    common = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    return pathlib.Path(common.stdout.strip(), "check-repository-passes") if common.returncode == 0 and common.stdout.strip() else None


def pass_key(argv):
    """ARGV as a pass is kept under it."""
    return [INTERPRETER if word == sys.executable else word for word in argv]


def runner_marker(root, files, folder, path, argv, step=False):
    """The marker file of a pass of runner PATH on its files: those of its plugin's folder, `.github/`, `.claude-plugin/` and the root, or all of them for a runner of `.github/` or one whose source names `.github`, since it reads other plugins; for a STEP of a skill script, those of its skill's folder and its plugin's `lib/`, since a step reads only them, so a change elsewhere in its plugin replays it."""
    if step:
        parts = path.split("/")
        own = ("/".join(parts[:3]) + "/", parts[0] + "/lib/")
        return folder / hashlib.sha256("\0".join([files_digest(root, files, own, False), *pass_key(argv)]).encode()).hexdigest()[:32]
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as handle:
        wide = path.startswith(".github/") or ".github" in handle.read()
    folders = ("",) if wide else (path.split("/")[0] + "/", ".github/", ".claude-plugin/")
    digest = hashlib.sha256("\0".join([files_digest(root, files, folders, not wide), *pass_key(argv)]).encode()).hexdigest()[:32]
    return folder / digest


def runner_steps(root, path, environment):
    """The calls of each step skill script PATH lists by its `steps` call, one per line, or a failure line when it lists none."""
    interpreter = INTERPRETERS[os.path.splitext(path)[1]]
    try:
        listed = subprocess.run([*interpreter, path, "steps"], cwd=root, env=environment, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=STEPS_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        return [], "fixture {} steps: {}".format(path, error)
    steps = listed.stdout.split()
    if listed.returncode or not steps:
        return [], "fixture {} steps: exit {}, no step listed".format(path, listed.returncode)
    return [(path, [*interpreter, path, step], step) for step in steps], None


def under(root, path):
    """PATH's path from ROOT, `.` for ROOT itself, or None when PATH resolves outside it."""
    top, full = os.path.realpath(root), os.path.realpath(path)
    return "." if full == top else os.path.relpath(full, top) if full.startswith(top + os.sep) else None


def python_program(path):
    """Whether PATH is named as Python is, or is a file whose first line runs Python with no option."""
    if re.fullmatch(r"python[\w.-]*", os.path.basename(path)):
        return True
    try:
        with open(path, "rb") as handle:
            return bool(re.fullmatch(rb"#! *(?:/usr/bin/env +)?\S*python[\w.-]*\s*", handle.readline()))
    except OSError:
        return False


def traced_reads(root, log):
    """{path from ROOT: `file`, `list` or `stat`} of what the processes LOG traced read under ROOT: a file's bytes, a folder's names, or
    whether a path exists; or None when the runner or a process it started wrote no `start` line of its own, one of them ran a program
    other than Python, which reads ROOT unseen, or noted a call as unseen, or LOG is torn."""
    strength = {"stat": 0, "list": 1, "file": 2}
    reads = {}
    # a `start` answers the `exec` its own process noted, else one `spawn` of its parent, and the runner's answers this process
    awaited, replaced = collections.Counter({os.getpid(): 1}), set()

    try:
        with open(log, "rb") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            process, kind, path, extra = json.loads(line)
        except ValueError:
            return None
        if kind == "start":
            if process in replaced:
                replaced.remove(process)
            else:
                awaited[extra] -= 1
        elif kind in ("spawn", "exec"):
            # any other program, a shell, `git`, `cat` or a script of its own, may read or run a file it is not named
            if not python_program(os.path.join(path, extra)):
                return None
            if kind == "exec":
                # `os.execvp` notes each program it tries, and the one that runs starts once
                replaced.add(process)
            else:
                awaited[process] += 1
        elif kind in ("file", "list", "stat"):
            found = under(root, path)
            # a link of the root may point elsewhere later, and the record keeps only what it pointed at
            if found is not None and os.path.realpath(path) != os.path.normpath(path):
                return None
            # a compiled module's bytecode changes with its source, which its process notes beside it
            if found is not None and "__pycache__" not in found.split(os.sep) and strength[kind] > strength.get(reads.get(found), -1):
                reads[found] = kind
        else:
            return None
    return None if replaced or any(awaited.values()) else reads


def stat_digest(full):
    # a stat also tells a file's size and whether it runs, which a runner may check
    return "folder" if os.path.isdir(full) else "file {} {}".format(os.path.getsize(full), os.access(full, os.X_OK)) if os.path.exists(full) else "missing"


def list_digest(full):
    entries = (name + os.sep * os.path.isdir(os.path.join(full, name)) + "@" * os.path.islink(os.path.join(full, name)) for name in os.listdir(full) if name != "__pycache__")
    return hashlib.sha256("\0".join(sorted(entries)).encode()).hexdigest()


def file_digest(full):
    # a folder opened is read by its names, which its descriptor lists
    if os.path.isdir(full):
        return list_digest(full)
    with open(full, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest() + " " + str(os.access(full, os.X_OK))


DIGESTS = {"stat": stat_digest, "list": list_digest, "file": file_digest}


def changed_since(path, moment):
    """Whether PATH's bytes, names or being changed at or after MOMENT, a time.time()."""
    try:
        status = os.lstat(path)
    except OSError:
        return False
    return max(status.st_mtime, status.st_ctime) >= moment


def read_digest(root, path, kind):
    """What a runner read of PATH from ROOT as KIND: the sha-256 of its bytes or of its folder's names, or whether it exists; `link` once
    it is a link, which no record keeps."""
    try:
        return "link" if os.path.islink(os.path.join(root, path)) else DIGESTS[kind](os.path.join(root, path))
    except OSError:
        return "missing"


# a job's end on any check of the machine touches this file, so a pool waiting on the load wakes at once to measure it again
# the account's home, not HOME, since a fixture that points HOME into the root it checks would find the file there as a change
JOB_ENDS = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".claude"), "check-job-ends")
JOB_WAKE_SECONDS = 30  # the longest a waiting pool sleeps without a job end, as where kqueue is missing
JOB_SPACING = 1  # seconds between one pool's starts once the load reaches half the CPU count, since the 1-minute load lags the jobs just started
# a heavy job holds one of the machine's slots while it runs: a lock on one numbered file there, which the kernel frees when its holder dies
JOB_SLOTS = os.path.join(os.path.dirname(JOB_ENDS), "check-job-slots")
CASES_A_CORE = 4  # how many cases a core the copies of `--only` may run at once, all together: about what the runner of the most cases starts alone in a whole check
SLOT_SECONDS = 1  # how long a job waiting for a slot sleeps before it tries each again


class LoadGate:
    """Paces a pool's jobs by the machine's load, as `make -l` does: a job starts while the 1-minute load average is below the CPU
    count, or when none of the pool's jobs runs, so every run yields to the others and none waits forever; a job already running
    is never stopped. A waiting start blocks on JOB_ENDS, which every job's end touches."""

    def __init__(self):
        self.lock, self.running, self.started = threading.Lock(), 0, 0.0

    def run(self, job, *args):
        """JOB(*ARGS)'s result, started once the load lets it, touching JOB_ENDS when it ends."""
        while True:
            seen = job_end_stamp()
            with self.lock:
                load, cpus = os.getloadavg()[0], os.cpu_count() or 1
                spaced = load < cpus / 2 or time.monotonic() - self.started >= JOB_SPACING
                if not self.running or spaced and load < cpus:
                    self.running += 1
                    self.started = time.monotonic()
                    break
            wait_for_job_end(JOB_SPACING if not spaced else JOB_WAKE_SECONDS, seen)
        try:
            return job(*args)
        finally:
            with self.lock:
                self.running -= 1
            try:
                os.makedirs(os.path.dirname(JOB_ENDS), exist_ok=True)
                pathlib.Path(JOB_ENDS).touch()
            except OSError:
                pass  # a folder the run cannot write leaves the waiting pools to their timer


def slot_count():
    """How many heavy jobs may run on the machine at once: the number in JOB_SLOTS/count, else half the CPU count, since a job runs more than one process; at least 1."""
    try:
        return max(1, int(pathlib.Path(JOB_SLOTS, "count").read_text()))
    except (OSError, ValueError):
        return max(1, os.cpu_count() // 2)


def parents():
    """{pid: its parent's} of every process on the machine."""
    listed = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, check=True).stdout
    return dict(tuple(map(int, line.split())) for line in listed.splitlines())


def tree_of(process):
    """The pids of PROCESS and of every process below it; PROCESS alone where the system lists none."""
    children = collections.defaultdict(list)
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        for pid, parent in parents().items():
            children[parent].append(pid)
    found = [process]
    for pid in found:
        found += children[pid]
    return found


def run_watched(argv, **options):
    """`subprocess.run` of ARGV with its output kept, ended with all below it by a TimeoutExpired once RUNNER_SECONDS passed in which no process below it started or ended."""
    with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options) as process:
        tree, moved = [], time.monotonic()
        while True:
            try:
                out, err = process.communicate(timeout=LOOK_SECONDS)
                return subprocess.CompletedProcess(argv, process.returncode, out, err)
            except subprocess.TimeoutExpired:
                if (now := sorted(tree_of(process.pid))) != tree:
                    tree, moved = now, time.monotonic()
                elif time.monotonic() - moved >= RUNNER_SECONDS:
                    for pid in tree:
                        with contextlib.suppress(ProcessLookupError, PermissionError):
                            os.kill(pid, signal.SIGKILL)
                    raise subprocess.TimeoutExpired(argv, RUNNER_SECONDS) from None
            except BaseException:  # a stopped check ends its runner, as `subprocess.run` does
                process.kill()
                raise


@functools.cache
def ancestors():
    """The pid of every process above this one."""
    above = parents()
    found, process = set(), os.getpid()
    while process in above:
        process = above[process]
        found.add(str(process).encode())
    return found


def lock_slot(name):
    """(the descriptor that locks the slot file NAME, None), or (None, the pid its holder wrote) while another holds it."""
    handle = os.open(os.path.join(JOB_SLOTS, name), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        holder = os.pread(handle, 20, 0).partition(b"\n")[0]
        os.close(handle)
        return None, holder
    return handle, None


def keep_slot(handle):
    """What frees the slot HANDLE locks, once this process's pid is written in it."""
    os.pwrite(handle, f"{os.getpid()}\n".encode(), 0)  # the line end cuts off what a longer pid left
    return functools.partial(os.close, handle)


def claim_slot(turn):
    """What frees the slot just claimed for a job, or None. A numbered slot goes only to a job whose TURN it is. A job below a process that
    holds a slot may instead claim that slot's `+` file, which one job on the machine holds at a time, and one below that file's holder the next `+`,
    since each holder waits for the job below it and every numbered slot may be held by such a holder."""
    held = {}
    for number in range(slot_count()):
        handle, holder = lock_slot(str(number))
        if handle is None:
            held[str(number)] = holder
        elif turn:
            return keep_slot(handle)
        else:
            os.close(handle)
    for name, holder in held.items():
        while holder in ancestors():
            name += "+"
            handle, holder = lock_slot(name)
            if handle is not None:
                return keep_slot(handle)
    return None


def take_place():
    """(the descriptor that locks this job's ticket in JOB_SLOTS/queue, its name), the name ordering it after every ticket taken before it.
    The ticket is locked before it gets its name, so no job finds it unlocked and removes it as a dead holder's."""
    queue = os.path.join(JOB_SLOTS, "queue")
    os.makedirs(queue, exist_ok=True)
    name = f"{time.time_ns():020d}-{os.getpid()}-{threading.get_ident()}"
    handle = os.open(os.path.join(queue, "." + name), os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(handle, fcntl.LOCK_EX)
    os.rename(os.path.join(queue, "." + name), os.path.join(queue, name))
    return handle, name


def first_in_queue(name):
    """Whether no live ticket in JOB_SLOTS/queue was taken before the ticket NAME; one no process locks is a dead holder's, and goes."""
    queue = os.path.join(JOB_SLOTS, "queue")
    for other in sorted(os.listdir(queue)):
        if other.startswith("."):
            continue  # a ticket still being made, not yet locked, so no sign of a dead holder
        if other >= name:
            return True
        try:
            handle = os.open(os.path.join(queue, other), os.O_RDONLY)
        except FileNotFoundError:
            continue  # its holder took a slot since the listing
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        else:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(os.path.join(queue, other))
        finally:
            os.close(handle)
    return True


# one job of a check stands in the machine's queue at a time, so a check of many jobs takes one turn in it, not one per job
QUEUE_PLACE = threading.Lock()


@contextlib.contextmanager
def job_slot():
    """Hold a slot for the block, once one is free; a run that cannot write JOB_SLOTS holds none. A waiting job keeps a ticket in the
    queue until it has a slot, and a numbered slot goes to the job of the oldest ticket, so each waiting check gets a slot in the order it asked."""
    with QUEUE_PLACE:
        place = None
        try:
            while True:
                try:
                    if place is None:
                        place = take_place()
                    free = claim_slot(first_in_queue(place[1]))
                except OSError:
                    free = lambda: None
                if free:
                    break
                time.sleep(SLOT_SECONDS)
        finally:
            if place is not None:
                with contextlib.suppress(OSError):
                    os.unlink(os.path.join(JOB_SLOTS, "queue", place[1]))
                os.close(place[0])
    try:
        yield
    finally:
        free()


def job_end_stamp():
    """When JOB_ENDS last changed, in nanoseconds; 0 when it is missing."""
    try:
        return os.stat(JOB_ENDS).st_mtime_ns
    except OSError:
        return 0


def wait_for_job_end(seconds, seen):
    """Return once JOB_ENDS changes from its stamp SEEN or SECONDS pass."""
    if not hasattr(select, "kqueue"):
        time.sleep(seconds)
        return
    try:
        os.makedirs(os.path.dirname(JOB_ENDS), exist_ok=True)
        handle = os.open(JOB_ENDS, os.O_RDONLY | os.O_CREAT, 0o600)  # opened, not touched, so no other pool wakes
    except OSError:
        time.sleep(seconds)
        return
    queue = select.kqueue()
    try:
        events = select.KQ_NOTE_WRITE | select.KQ_NOTE_ATTRIB | select.KQ_NOTE_DELETE | select.KQ_NOTE_RENAME
        queue.control([select.kevent(handle, select.KQ_FILTER_VNODE, select.KQ_EV_ADD | select.KQ_EV_CLEAR, events)], 0)
        # a job that ended after SEEN was measured and before the watch began left only its stamp
        if job_end_stamp() == seen:
            queue.control(None, 1, seconds)
    finally:
        queue.close()
        os.close(handle)


def run_fixtures(root, files, failures, fresh, only=None, progress=None, own=False, notes=None):
    """Run each fixture runner from ROOT, one at a time and more while the machine's 1-minute load is below its CPU count, each start waiting for a fixture job's end on the machine, as LoadGate says, with stand-in `claude` and `herdr` first on PATH so none starts a live session, each but a step offline as the module's text says, and
    fail each that exits non-zero or that `run_watched` ends, each step a skill script lists as its own runner, unless it passed on the same files before, unless FRESH is True (every runner) or holds its path; with ONLY, a list of labels, just these, once per mention, no pass kept or replayed; with OWN, the caller holds the machine, so only the job slots bound them; told to PROGRESS when given; returns (how many, how many replayed)."""
    calls, stepped = [], []

    def label_of(path, step):
        return path + " " + step if step else path
    note = progress.note if progress else lambda **_: None
    for path in files:
        if RUNNER.search(path):
            calls.append((path, [*INTERPRETERS[os.path.splitext(path)[1]], path], None))
        elif re.search(r"(?:^|/)skills/[^/]+/scripts/[^/]+$", path) and os.path.splitext(path)[1] in INTERPRETERS:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as handle:
                source = handle.read()
            if FIXTURES_CALL.search(source):
                calls.append((path, [*INTERPRETERS[os.path.splitext(path)[1]], path, "fixtures"], None))
            if STEPS_CALL.search(source):
                stepped.append(path)
    # a process a runner left behind may still write its trace here, and what that keeps from being removed is no fault of the files checked
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as stand_ins:
        for name in ("claude", "herdr"):
            with open(os.path.join(stand_ins, name), "w") as handle:
                handle.write(STAND_IN)
            os.chmod(os.path.join(stand_ins, name), 0o755)
        environment = {**os.environ, "PATH": stand_ins + os.pathsep + os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1",
                       "CHECK_RUNNER": "1"}  # a runner that knows it need not wait for another bound on the machine: this check's slots bound it, and it would hold one idle
        refusing = os.path.join(stand_ins, "refusing")
        os.mkdir(refusing)
        for name in ("curl", "wget", "gh"):
            with open(os.path.join(refusing, name), "w") as handle:
                handle.write(NETWORK_STAND_IN)
            os.chmod(os.path.join(refusing, name), 0o755)
        with socket.socket() as probe:
            # a port nothing listens on, so a proxied request fails at once
            probe.bind(("127.0.0.1", 0))
            proxy = "http://127.0.0.1:{}".format(probe.getsockname()[1])
        # a runner's own server on the loopback address is no way out
        offline = {**{key: value for key, value in environment.items() if key not in ("CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME")}, "PATH": refusing + os.pathsep + environment["PATH"],
                   "GIT_ALLOW_PROTOCOL": "file", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost", **{key: proxy for key in PROXIES}}
        for path in stepped:
            listed, failure = runner_steps(root, path, environment)
            calls += listed
            failures += [failure] if failure else []

        folder = passes_folder(root) if only is None else None
        if only is not None:
            named = {" ".join(filter(None, [path, step])): (path, argv, step) for path, argv, step in calls}
            calls = [named[label] for label in only if label in named]

        def seconds_file(label):
            return folder / "seconds" / hashlib.sha256(label.encode()).hexdigest()[:32]

        def seconds_of(call):
            """What the runner of CALL took at its last pass; endless without one, since a new runner may be the longest."""
            try:
                return float(seconds_file(label_of(call[0], call[2])).read_text())
            except (OSError, ValueError):
                return float("inf")
        if folder:
            calls.sort(key=seconds_of, reverse=True)  # else one that starts late keeps the whole check waiting for it alone
        crowd = only is not None and len(only) > 1  # its copies are the load, so none waits for the machine's
        if crowd:
            offline["CHECK_CASES"] = str(max(1, CASES_A_CORE * (os.cpu_count() or 1) // len(only)))
        elif only is None:  # a job slot counts a runner, whatever number of cases it starts, so the slots alone let the load reach many times the cores
            offline.setdefault("CHECK_CASES", str(math.ceil((os.cpu_count() or 1) / slot_count())))
        replayed = []
        # a runner reads the folder as it is, so a file not yet added counts
        untracked = subprocess.run(["git", "-C", root, "ls-files", "-z", "--others", "--exclude-standard"], capture_output=True, text=True).stdout.split("\0")
        readable = sorted({*files, *(path for path in untracked if path)})

        with open(os.path.join(stand_ins, "sitecustomize.py"), "w") as handle:
            handle.write(TRACER)
        digest = functools.lru_cache(maxsize=None)(functools.partial(read_digest, root))

        def matches(record):
            return all(digest(path, kind) == kept for path, (kind, kept) in record.items())

        def surroundings(index, step):
            if step:
                # a step keeps the home its browser lives under
                return environment
            home = os.path.join(stand_ins, "home-{}".format(index))
            os.mkdir(home)
            return {**offline, "HOME": home}

        def said_skipped(label, lines):
            if notes is not None:
                notes.extend("note {}: {}".format(label, line) for line in lines)

        def run(index_call):
            index, (path, argv, step) = index_call
            label = label_of(path, step)
            line = verdict(index, path, argv, step, label)
            note(done=label, said="fail" if line else "replayed" if label in replayed else "pass", detail=line or "")
            return line

        def verdict(index, path, argv, step, label):
            marker = runner_marker(root, readable, folder, path, argv, bool(step)) if folder else None
            traced = argv[0] == sys.executable and not step
            # an interpreter of other version may fail where this one passed, so each keeps its own records, and a record another
            # version of this check wrote may miss a read this one sees
            records = folder / "read-records" / (hashlib.sha256(json.dumps([OWN_SOURCE, pass_key(argv)]).encode()).hexdigest()[:32] + ".json") if folder and traced else None
            try:
                kept = json.loads(records.read_text()) if records else []
            except (OSError, ValueError):
                kept = []
            # what a runner that passed said it left out, kept beside its pass, since a replay leaves it out too
            skipped = folder / "skips" / hashlib.sha256(json.dumps(pass_key(argv)).encode()).hexdigest()[:32] if folder else None
            if marker and not (fresh is True or path in fresh or label in fresh) and (marker.exists() or any(matches(record) for record in kept)):
                replayed.append(label)
                with contextlib.suppress(OSError):
                    said_skipped(label, skipped.read_text().splitlines())
                return None
            log = os.path.join(stand_ins, "trace-{}.log".format(index))
            environment = surroundings(index, step)
            own = {**environment, TRACE: os.pathsep.join(filter(None, [environment.get(TRACE), log])), "PYTHONPATH": os.pathsep.join(filter(None, [stand_ins, environment.get("PYTHONPATH")]))} if traced else environment
            started = time.time()
            try:
                with contextlib.nullcontext() if crowd else job_slot():
                    note(start=label)
                    under_way[index].set()
                    if folder:
                        marker = runner_marker(root, readable, folder, path, argv, bool(step))  # of the files as they are once the wait ends
                    began = time.monotonic()
                    done = run_watched(argv, cwd=root, env=own, text=True, errors="replace")
            except subprocess.TimeoutExpired as error:
                return "fixture {}: ended after {:g} s in which it started and ended no process".format(label, error.timeout)
            except OSError as error:
                return "fixture {}: {}".format(label, error)
            lines = (done.stdout.strip() or done.stderr.strip()).splitlines() or [""]
            # a runner's last line is only its verdict, so the lines naming each fault, and the error a crash ended with, go with it, for a reader of the check's output
            faults = ["    " + line[:200] for line in lines[:-1] if line.startswith(("FAIL", "fail ", "option "))]
            if done.returncode:
                errors = done.stderr.strip().splitlines() if done.stdout.strip() else []  # a crash after a case line leaves its error on stderr
                faults += ["    " + errors[-1][:200]] if errors else []
                return "\n".join(["fixture {}: exit {}, {}".format(label, done.returncode, lines[-1][:200])] + faults)
            took = time.monotonic() - began
            skips = [line[:200] for line in lines if re.match(r"skip[: ]", line)]
            said_skipped(label, skips)
            with contextlib.suppress(OSError):
                if skipped and skips:
                    skipped.parent.mkdir(parents=True, exist_ok=True)
                    skipped.write_text("\n".join(skips))
                elif skipped:
                    skipped.unlink(missing_ok=True)
            reads = traced_reads(root, log) if records else None
            try:
                if folder:
                    seconds_file(label).parent.mkdir(parents=True, exist_ok=True)
                    seconds_file(label).write_text(f"{took:.1f}")
                # a path changed since the run began may hold other bytes than the run read, so such a run keeps no record
                if reads and not any(changed_since(os.path.join(root, read), started) for read in reads):
                    record = {read: [kind, read_digest(root, read, kind)] for read, kind in reads.items()}
                    records.parent.mkdir(parents=True, exist_ok=True)
                    kept = ([record] + [other for other in kept if other != record])[:TRACE_KEPT]
                    records.with_suffix(".tmp{}".format(os.getpid())).write_text(json.dumps(kept))
                    records.with_suffix(".tmp{}".format(os.getpid())).replace(records)
                # a traced run is replayed by its record alone, since the marker would replay it past a change to a file outside its plugin it read
                if marker and reads is None:
                    folder.mkdir(parents=True, exist_ok=True)
                    marker.write_text(path + "\n")
            except OSError:
                pass  # a git dir the run cannot write is no reason to lose the verdict
            return None

        paced = run if crowd or own else functools.partial(LoadGate().run, run)
        under_way = [threading.Event() for _ in calls]

        def start(index_call):
            index = index_call[0]
            if index:  # so the pool's threads ask for a slot in the order of CALLS, not in a race for it
                under_way[index - 1].wait()
            try:
                return paced(index_call)
            finally:
                under_way[index].set()  # one that was replayed, too

        with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 1) as pool:
            note(left=[label_of(path, step) for path, _, step in calls])
            failures += [line for line in pool.map(start, enumerate(calls)) if line]
    return len(calls), len(replayed)


def check_only(root, runners):
    """Prints the `fixture` line of each of RUNNERS that fails, run alone or, where it passes so, as many times at once as the machine has slots, since a fault that shows only
    under a whole check's load is still one, each distinct failure of it; one the root lacks, and another's failure, as to list its steps, is left out."""
    files, failures, failed = list_files(root), {}, 0
    for runner in runners:
        for crowd in 1, slot_count():
            found = []
            run_fixtures(root, files, found, True, [runner] * crowd)
            if own := dict.fromkeys(line for line in found if line.startswith("fixture {}: ".format(runner))):
                failures |= own
                failed += 1
                break
    for line in failures:
        print(line)
    print("{} runners, {} failed".format(len(runners), failed))
    return 1 if failures else 0


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    own = os.environ.pop("MACHINE_HELD", None)  # popped, since a check that a runner starts is not the one the machine was given to
    if args[:1] == ["--only"] and not any(arg.startswith("-") for arg in args[1:]):
        root = args.pop() if os.path.isdir(args[-1]) else ROOT
        if args[1:]:
            return check_only(os.path.abspath(root), args[1:])
    skip_fixtures, fresh, named = False, set(), False
    while args[:1] in (["--skip-fixtures"], ["--fresh"]):
        skip_fixtures, named = skip_fixtures or args[0] == "--skip-fixtures", named or args[0] == "--fresh"
        args = args[1:]
        while named and args and not args[0].startswith("-") and not os.path.isdir(args[0]):
            fresh.add(args[0])
            args = args[1:]
    if named and not fresh:
        fresh = True
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__, file=sys.stderr)
        return 2
    root = os.path.abspath(args[0] if args else ROOT)
    if not os.path.isdir(root):
        print(__doc__, file=sys.stderr)
        return 2
    failures, notes, progress = [], [], Progress(root)
    # beside the other checks, since a new version of Claude Code costs one pass over its program; its notes are no failures, as an update is nobody's change
    versions = subprocess.Popen([sys.executable, str(pathlib.Path(__file__).with_name("compare-tool-versions.py")), root], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    compiled = manifests = links = docs = 0
    files = list_files(root)
    owners = {".github"} | {path.split("/")[0] for path in files if path.endswith("/.claude-plugin/plugin.json")}  # a script of a plugin or of this repository's checks
    listers = [(str(pathlib.Path(__file__).with_name(name)), kind, summary) for name, kind, summary in LISTERS]
    progress.note(left=["each file", "script calls", *(os.path.relpath(script, root) for script, *_ in listers)], more=not skip_fixtures)
    progress.turn("each file", failures)
    for path in files:
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            continue
        if path.endswith((".py", ".md")) and "/fixtures/" not in path and b"Python 3." + b"9" in open(full, "rb").read():
            failures.append("python {}: names the old interpreter, but every script needs uv with Python 3.14".format(path))
        if path.endswith((".py", ".md", ".json", ".js", ".cjs", ".html", ".yml")) and "/fixtures/" not in path and INTERPRETER_CALL.search(open(full, "rb").read()):
            failures.append("call {}: a script runs by its path, never through the python3 command, since uv runs it under the Python its header pins".format(path))
        if path.endswith(".py"):
            compiled += 1
            try:
                with open(full, "rb") as handle:
                    source = handle.read()
                compile(source, path, "exec", dont_inherit=True)
                if source.startswith(b"#!") and not os.access(full, os.X_OK):
                    failures.append("mode {}: a script with a shebang is executable, so its path runs it".format(path))
                if path.split("/")[0] in owners and (source.startswith(b"#!") or os.access(full, os.X_OK)) and not source.startswith(SCRIPT_HEADER):
                    failures.append("header {}: a script opens with the uv shebang and a `requires-python = \">=3.14\"` block, as .github/script-template.py does".format(path))
            except (SyntaxError, ValueError) as error:
                failures.append("compile {}: {}".format(path, error))
        elif path.endswith(".json") and is_manifest(path):
            manifests += 1
            try:
                with open(full, encoding="utf-8") as handle:
                    json.load(handle)
            except (ValueError, UnicodeDecodeError) as error:
                failures.append("json {}: {}".format(path, error))
        elif path.endswith(".md"):
            docs += 1
            with open(full, encoding="utf-8", errors="replace") as handle:
                links += check_markdown(root, path, handle.read(), failures)
    paths = check_plugins(root, files, failures)
    progress.turn("script calls", failures)
    scripts = check_scripts(root, files, failures)
    for script, kind, summary in listers:
        progress.turn(os.path.relpath(script, root), failures)
        # no bytecode, since list-cross-plugin-names.py loads list-unreached.py, which would leave __pycache__ in a checked root
        listed = subprocess.run([sys.executable, script, root], capture_output=True, text=True, errors="replace", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if listed.returncode or not summary.search(listed.stdout):
            lines = [line for line in listed.stdout.splitlines() if line.startswith(kind)]
            failures += lines or ["{}{}: exit {}, no summary line: {}".format(kind, os.path.basename(script), listed.returncode, listed.stderr.strip())]
    progress.turn(None, failures)
    runners, replayed = (0, 0) if skip_fixtures else run_fixtures(root, files, failures, fresh, progress=progress, own=own, notes=notes)
    told = versions.communicate()[0].splitlines()
    notes += told[:-1] if versions.returncode == 0 else ["note compare-tool-versions.py: exit {}: {}".format(versions.returncode, " ".join(told[-1:]))]
    for line in [*sorted(notes), *failures]:
        print(line)
    counts = "{} py compiled, {} manifests parsed, {} hook paths found, {} scripts called, {} fixture runners passed ({} replayed), {} links in {} md resolved, {} failures".format(
        compiled, manifests, paths, scripts, runners - sum(line.startswith("fixture ") for line in failures), replayed, links, docs, len(failures))
    print(("FAIL: " if failures else "ok: ") + counts)
    progress.end()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
