#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Keep a folder of lessons or documents within its budget: the least useful files fall asleep, and one opened since wakes.

usage: sleep-files.py show <folder>...   each file, the least useful first, with what counts for it; changes nothing
       sleep-files.py fit <folder>...    wake each sleeping file a session opened, then put files to sleep until the folder fits

A repository's top stands for every folder of that project: its memory folders, and each folder at the top that holds documents. `fit` puts no
document to sleep there, since no count tells whether people read it; name the folder itself for that.

Useful is `(uses + 1) / (chances + 2) / bytes`: a use is a session of the last 30 days that opened the file for work, a chance a session that
started in the folder's repository, any for the shared memory, since the file was first recorded. A file merged into another, told by a line
`Merged: <old path> -> <new path>` of a commit message, leaves it its uses.
A sleeping file is gone from the folder, and its line in the folder's index, `MEMORY.md` or `README.md`, ends with the git command that prints
it. An index past its own budget loses its oldest sleeping lines. A memory folder is recorded in its history before and after; a repository's
folder is only edited, for a branch to land, and `show` says why a file there `stays`."""
import functools
import pathlib
import re
import shlex
import subprocess
import sys
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import memory  # noqa: E402
import memory_history  # noqa: E402
import memory_home  # noqa: E402
import uses  # noqa: E402

KEPT = {"AGENTS.md", "CLAUDE.md", "README.md", "SKILL.md", "MEMORY.md"}
MERGED = re.compile(r"^Merged: (.+?) -> (.+)$", re.M)
DEFAULTS = ("refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master")
HEADING = re.compile(r"^#\s+(.+)$", re.M)

name_of = functools.cache(memory_home.repository)  # many sessions share one root


class Memory:
    index_name = "MEMORY.md"

    def __init__(self, folder):
        root = memory_home.home()
        self.folder = folder
        self.top = root if root and folder.is_relative_to(root) else folder
        self.known = uses.plain(str(self.top))  # the name past sessions opened it by
        self.history = memory_history.directory(self.top)
        self.files = [path for path in sorted(folder.glob("*.md")) if path.name not in KEPT]
        self.commit = None

    def git(self, *args):
        return memory_history.git(self.history, *args, check=False).stdout

    def record(self, when):
        self.commit = memory_history.snapshot(self.top, f"dream {time.strftime('%Y-%m-%d')}: {when} files sleep")[0][:10]

    def command(self, name):
        return f"git --git-dir {shlex.quote(str(self.history))} show {shlex.quote(f'{self.commit}:{name}')}"

    def stays(self, path):  # kept path as a seam: a repository's folder answers by it
        return None

    def ran_in(self, root):
        return self.folder == self.top or name_of(root) == self.folder.name


class Documents:
    index_name = "README.md"

    def __init__(self, folder):
        self.folder, self.top = folder, pathlib.Path(memory_home.git(folder, "rev-parse", "--show-toplevel"))
        self.known = uses.top(str(self.top))
        names = self.git("ls-files", "-z", "--", str(folder)).split("\0")
        self.files = [path for path in (self.top / name for name in names if name.endswith(".md")) if path.is_file() and path.name not in KEPT]
        # a commit the default branch holds whichever way this branch lands, and a new one after each landing, so an old open wakes nothing twice
        kept = next(filter(None, (self.git("rev-parse", "-q", "--verify", name).strip() for name in DEFAULTS)), None)
        self.commit = self.git("merge-base", "HEAD", kept).strip()[:12] if kept else ""

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.top), "-c", "core.quotePath=false", *args], capture_output=True, text=True, check=False).stdout

    def record(self, when):
        pass

    def command(self, name):
        return f"git show {shlex.quote(f'{self.commit}:{name}')}"

    def stays(self, path):
        name = str(path.relative_to(self.top))
        if name.startswith(".claude/"):
            return "an agent loads it by its name"
        # with no commit, git would show the staged file
        if not self.commit or self.git("show", f"{self.commit}:{name}") != path.read_text(encoding="utf-8"):
            return "the default branch does not hold it as it is, and another's commits may go"
        own_line = re.compile(memory.index_line(re.escape(str(path.relative_to(self.folder)))))
        index = str((self.folder / self.index_name).relative_to(self.top))
        # a link writes a space as %20
        for line in self.git("grep", "-nIwF", f"-e{path.name}", f"-e{name.removesuffix('.md')}", f"-e{urllib.parse.quote(path.name)}").splitlines():
            where, _, text = line.split(":", 2)
            if where != name and not (where == index and own_line.match(text)):
                return f"{where} names it"
        return None

    def ran_in(self, root):
        return root == self.known


def place(folder):
    """The folder as a Memory or a Documents, None when its changes would leave no history"""
    folder = pathlib.Path(folder).resolve()
    if not folder.is_dir():
        return None
    root = memory_home.home()
    if root and folder.is_relative_to(root.resolve()):
        return Memory(root / folder.relative_to(root.resolve()))
    if folder.name == "memory" and folder.parent.parent.name == "projects":
        return Memory(folder)
    return Documents(folder) if memory_home.git(folder, "rev-parse", "--show-toplevel") else None


def places(folder):
    """(place, whether it was named itself) of a folder, or of each place of the project at a repository's top"""
    here = place(folder)
    if not isinstance(here, Documents) or here.folder != here.top.resolve():
        return [(here, True)]
    names = {path.relative_to(here.top).parts[0] for path in here.files if path.parent != here.top}
    # a folder may hold nothing but its index, once every file of it sleeps
    names |= {str(pathlib.Path(name).parent) for name in here.git("grep", "-lIF", "; asleep: `git ", "--", f"*/{here.index_name}").splitlines()}
    memories = [place(path) for path in memory_home.folders(here.top) if any(path.glob("*.md"))]
    return [(one, True) for one in memories if one] + [(Documents(here.top / name), False) for name in sorted(names)]


def measure(here, sessions):
    """(value, uses, chances, bytes, path) per file, the least useful first"""
    merged = MERGED.findall(here.git("log", "--reverse", "--format=%B"))[::-1]
    ran = [session for session in sessions if here.ran_in(session.root)]
    rows = []
    for path in here.files:
        name = str(path.relative_to(here.top))
        names = [name]
        for old, new in merged:  # the last merge first, so a file merged twice is followed back to its first name
            if new in names:
                names.append(old)
        born = here.git("log", "--diff-filter=A", "--format=%at", "--", *names).split()
        used = sum(any(f"{here.known}/{one}" in session.opened for one in names) for session in sessions)
        chances = sum(session.start >= int(born[-1]) for session in ran) if born else 0
        size = max(1, path.stat().st_size)
        rows.append(((used + 1) / (chances + 2) / size, used, chances, size, path))
    return sorted(rows)


def size_of(here):
    return sum(path.stat().st_size for path in here.files)


def opened_asleep(line, sessions):
    """(title, when, `<commit>:<path>`) of a sleeping line whose command a session ran, else None"""
    asleep = memory.SLEEPING.match(line)
    at = asleep and next((at for _, at in uses.shown(asleep["command"], "/")), None)
    return (asleep["title"], asleep["when"], at) if any(at in session.opened for session in sessions) else None


def show(here, sessions, named):
    index = here.folder / here.index_name
    for line in index.read_text(encoding="utf-8").splitlines() if index.is_file() else ():
        if asleep := opened_asleep(line, sessions):
            print(f"{here.folder}: opened while asleep, so `fit` wakes it: {asleep[0]}")
    if not named and size_of(here) <= memory.BUDGET:
        print(f"{here.folder}: {size_of(here)} of {memory.BUDGET} bytes in {len(here.files)} files")
        return
    rows = measure(here, sessions)
    print(f"{here.folder}: {sum(row[3] for row in rows)} of {memory.BUDGET} bytes in {len(rows)} files")
    for _, used, chances, size, path in rows:
        why = here.stays(path)
        print(f"  {path.relative_to(here.folder)}: {used} uses in {chances} sessions, {size} bytes" + (f"; stays: {why}" if why else ""))


def moment(path):
    """(title, when to open it) of a file no index line tells of"""
    text = path.read_text(encoding="utf-8", errors="replace")
    body = memory.HEADER.sub("", text)
    title = HEADING.search(body)
    first = next((line.strip() for line in body.splitlines() if line.strip() and not line.startswith("#")), "")
    title = title.group(1).strip() if title else path.stem
    # an item of a list tells one thing of many, never what the whole file is for
    return title, memory.field(text, "description") or (first[:120] if first[:1].isalnum() else f"you need what {title} holds")


def wake(here, sessions):
    index = here.folder / here.index_name
    lines = index.read_text(encoding="utf-8").splitlines() if index.is_file() else []
    woken = False
    for number, line in enumerate(lines):
        asleep = opened_asleep(line, sessions)
        if not asleep:
            continue
        title, when, at = asleep
        path = here.top / at.split(":", 1)[1]
        if not path.is_relative_to(here.folder):  # the folder was renamed since
            path = here.folder / path.name
        text = here.git("show", at)
        if not text or path.exists():
            print(f"still asleep: {line}: {'a file of its name is there' if path.exists() else 'its command prints nothing'}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)  # git keeps no empty folder
        path.write_text(text, encoding="utf-8")
        lines[number] = f"- [{title}]({path.relative_to(here.folder)}) — {when}"
        here.files.append(path)
        print(f"woke {path.relative_to(here.folder)}")
        woken = True
    if woken:
        index.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fit(here, sessions, named):
    if not any(here.ran_in(session.root) for session in sessions):
        print(f"{here.folder}: no session worked here in {uses.DAYS} days, so nothing changes")
        return True
    index = here.folder / here.index_name
    here.record("before")
    wake(here, sessions)
    here.record("before")  # again, so a woken file can sleep too, else more useful ones would in its place
    before = index.read_text(encoding="utf-8") if index.is_file() else f"# {here.folder.name}\n\n"
    lines, slept = before.splitlines(), []

    def save():
        text = "\n".join(lines) + "\n"
        if text != before:
            index.write_text(text, encoding="utf-8")

    size = size_of(here)
    for *_, bytes_, path in measure(here, sessions) if named and size > memory.BUDGET else ():
        if size <= memory.BUDGET:
            break
        name, short = str(path.relative_to(here.top)), str(path.relative_to(here.folder))
        command, at = here.command(name), f"{here.commit}:{name}"
        # a document just woken, or a file another session wrote since the record, is not in that commit, so its command would not print it
        if here.stays(path) or here.git("show", at) != path.read_text(encoding="utf-8"):
            continue
        own = re.compile(memory.index_line(re.escape(short)))
        told = next(filter(None, map(own.match, lines)), None)
        title, when = told.group("title", "when") if told else moment(path)
        slept.append(f"- {title} — {when}; asleep: `{command}`")
        lines = [line for line in lines if not own.match(line)] + slept[-1:]
        save()  # the line first, so a stop between the two loses no file
        path.unlink()
        size -= bytes_
        print(f"asleep {short}: {command}")
    if named:
        # a line written now stays, since its reader has not yet seen it
        old = [line for line in lines if memory.SLEEPING.match(line) and line not in slept]
        listed = sum(line.startswith("- [") for line in lines) + len(old) + len(slept)
        for line in old[:max(0, listed - memory.INDEX_LINES)]:
            lines.remove(line)
            print(f"left the index: {line}")
        save()
    here.record("after")
    over = size - memory.BUDGET
    way = "the files left must stay, so shorten them" if named else f"run `fit {here.folder}` when only agents read it, else shorten it"
    print(f"{here.folder}: {size} of {memory.BUDGET} bytes, " + (f"over by {over}: {way}" if over > 0 else "fits"))
    return over <= 0


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) < 2 or args[0] not in ("show", "fit") or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    sessions, fits = uses.sessions(), True
    for folder, (here, named) in [(folder, found) for folder in args[1:] for found in places(folder)]:
        if not here:
            print(f"{folder}: no folder whose history keeps what sleeps, so nothing may sleep here", file=sys.stderr)
            fits = False
        elif args[0] == "show":
            show(here, sessions, named)
        else:
            try:
                fits = fit(here, sessions, named) and fits
            except (memory_history.Refused, OSError) as error:
                print(f"{folder}: not changed further: {error}", file=sys.stderr)
                fits = False
    return 0 if fits else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
