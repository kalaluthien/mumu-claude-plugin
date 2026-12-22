#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List the places in reach that shape what a later agent does, with when each loads and how it takes a change.

usage: list-places.py [<folder>...]   the project at each folder, the current one by default

A place is a file this session's transcript (CLAUDE_CODE_SESSION_ID) records as loaded at its start, an auto-memory
folder of the first project, or the prose a project tracks, folded by folder. One line each:
`place <path>: <when it loads>, <n> files, <w> words; change it <way>`, and one `code <folder>: change it <way>` per project.
The way is `in place`, `by its repository`, or `never: <reason>` for a read-only file, a folder in no repository or ignored by
one, such as an installed plugin's copy, and a repository whose origin is not the account's `gh` is signed in to.
It ends with each tactic of references/tactics/ by its `Use when` line, since a step that names them can be skipped and this output cannot.
"""
import functools
import os
import pathlib
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import memory_home  # noqa: E402
import transcript  # noqa: E402

TACTICS = pathlib.Path(__file__).resolve().parents[1] / "references/tactics"
PROSE = (".md", ".mdx", ".rst", ".adoc")
MOST_FOLDERS = 40  # past this a project's folders fold one level higher, so the list stays readable


@functools.cache
def login():
    """The account `gh` is signed in to, empty when it cannot tell."""
    try:
        run = subprocess.run(["gh", "api", "user", "-q", ".login"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return run.stdout.strip() if run.returncode == 0 else ""


def way(path, loaded=False):
    """How a change lands at path; a file that loads at start and that no repository tracks is the session's own."""
    path = path.resolve()  # a link's change lands where it points
    folder = path if path.is_dir() else path.parent
    if not os.access(path, os.W_OK):
        return "never: read-only"
    top = memory_home.git(folder, "rev-parse", "--show-toplevel")
    ignored = top and memory_home.git(top, "check-ignore", str(path))
    if not top or ignored:
        return "in place" if loaded else f"never: ignored by {top}" if top else "never: in no repository"
    url = memory_home.git(top, "remote", "get-url", "origin")
    if url and (memory_home.owner(url) or "?").lower() != login().lower():
        return f"never: origin {url} is not {login() or 'known to be'} yours"
    return "by its repository"


def words(paths):
    return sum(len(path.read_text(encoding="utf-8", errors="replace").split()) for path in paths if path.is_file())


def prose(folder):
    return [path for path in sorted(folder.iterdir()) if path.suffix in PROSE and path.is_file()] if folder.is_dir() else []


def tracked(top, skip):
    """The prose a project tracks by place: a file at its root or a read-only one alone, any other by the first two folders of its path; one reached
    through a link, its own or a folder's above it, is no place, since its target is one where it is tracked."""
    top = top.resolve()
    paths = [pathlib.PurePath(name) for name in memory_home.git(top, "ls-files", "-z").split("\0") if name.endswith(PROSE)]
    paths = [path for path in paths if (top / path).is_file() and (top / path).resolve() == top / path and top / path not in skip]
    for depth in (2, 1):
        places = defaultdict(list)
        for path in paths:
            alone = len(path.parts) == 1 or not os.access(top / path, os.W_OK)
            places[str(path) if alone else "/".join(path.parts[:-1][:depth])].append(top / path)
        if len(places) <= MOST_FOLDERS:
            break
    return places


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    folders = [pathlib.Path(arg).resolve() for arg in args or ["."]]
    missing = [str(folder) for folder in folders if not folder.is_dir()]
    if missing:
        print(f"no folder: {' '.join(missing)}", file=sys.stderr)
        return 1
    found = 0

    def show(path, when, files, how):
        nonlocal found
        found += 1
        print(f"place {path}: {when}, {len(files)} files, {words(files)} words; change it {how}")

    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    entries = transcript.entries_of(transcript.find(session) or "") if session else None
    loaded = [path for path in map(pathlib.Path, transcript.loaded(entries or [])) if path.is_file()]
    for path in loaded:
        show(path, "loads at start", [path], way(path, loaded=True))
    for folder in memory_home.folders(folders[0]):
        files = [path for path in prose(folder) if path not in loaded]
        show(folder, "read on demand", files, way(folder, loaded=True) if folder.is_dir() else "in place, making it")
    for folder in folders:
        top = memory_home.git(folder, "rev-parse", "--show-toplevel")
        how = way(folder)
        for name, files in tracked(pathlib.Path(top), {path.resolve() for path in loaded}).items() if top and not how.startswith("never: ignored") else ():
            show(pathlib.Path(top) / name, "read on demand", files, how if os.access(files[0], os.W_OK) else "never: read-only")
        print(f"code {folder}: change it {how}")
    if entries is None:
        print("no transcript of this session: what loads at start is what your context opened with")
    print(f"{found} places: a place these files name elsewhere, such as a wiki's clone, is listed by naming its folder")
    print("before each place you change, a second one too, Read the one tactic that fits it, and no other:")
    for tactic in sorted(TACTICS.glob("*.md")):
        print(f"tactic {tactic}: {next((line for line in tactic.read_text().splitlines() if line.startswith('Use when')), 'no `Use when` line')}")
    print("a change that lets through what a guard or a permission stops is registered with its reason, never made")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
