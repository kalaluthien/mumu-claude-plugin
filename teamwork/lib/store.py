"""The one folder teamwork keeps a repository's data in, `<git common dir>/teamwork/`, so deleting it removes all of it: the bare repository `store.git`, whose
refs hold the board and the change records, a commit per write, beside the plain files a part writes under `data_folder`. The first write makes it.
A repository an older teamwork wrote, with its board in the repository's own refs and the rest in `<main checkout>/.teamwork`, moves over whole on first use
(`settle`). Its old places then stay readable but refuse a write for GRACE seconds, so a session still running the older code fails by name and never starts
a second board; the first use after that removes them."""
import contextlib
import fcntl
import functools
import hashlib
import json
import os
import random
import shutil
import threading
import time

import model
import shell

NAME, GIT = shell.STORE
BOARD, CHANGES = model.REF, "refs/teamwork-changes"
TRIES = 100  # 40 writers racing gc on one task needed at most 34 in the probes
WRITER = {"GIT_AUTHOR_EMAIL": "teamwork@localhost", "GIT_COMMITTER_NAME": "teamwork", "GIT_COMMITTER_EMAIL": "teamwork@localhost"}
BACKUPS = BOARD + "-backup"  # copies of the board an older teamwork left beside it
GRACE = 86400  # seconds; an older command waits an hour at most, but a worker's worktree may hold the older code for a day
NOTE = "moved.json"  # what a move copied, there until the old places are gone; its time is when the day began
MOVED = "teamwork moved this board to "  # opens the lock file that is this module's, never git's own
STRAY = ("an older teamwork wrote {} after this repository's records moved to {}: end the session that runs the older code, write each record found only "
         "there again by this one, then remove what it wrote")
PLAIN = ("succession", "close-session")  # the older data folders of plain files
CACHES = ("board-projection", "heartbeat", "criteria-progress", "own-reports")  # what still older versions rebuilt at will, read by nothing now
LOOSE = ("teamwork-tasks-changed", "teamwork-live", "teamwork-live-runs", "teamwork-clone-sweeps", "teamwork-passes", "teamwork-sweeps")


class GitFailed(Exception):
    pass


def git(folder, *args, data=None, env=None, check=True):
    done = shell.run(["git", f"--git-dir={folder}", *args], capture_output=True, input=data, env={**os.environ, **(env or {})})
    if check and done.returncode:
        raise GitFailed(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done


# --- the folder


def home():
    """`<git common dir>/teamwork` of the current folder's repository, an older layout moved into it first; None outside a repository, or with no git."""
    common = shell.common_folder()
    if common is None:
        return None
    settle(common)
    return common / NAME


def data_folder(name):
    """The folder NAME in it, where a part keeps its plain files, the same for every worktree; None outside a repository. Its writer makes it."""
    return (folder := home()) and folder / name


def create(folder):
    """Makes the store in FOLDER unless another process does first; aside and renamed, so no one meets half a store."""
    draft = begin(folder)
    try:
        os.rename(draft, folder / GIT)
    except OSError:
        shutil.rmtree(draft)
        if not (folder / GIT).is_dir():
            raise


def begin(folder):
    draft = folder / f"{GIT}.{os.getpid()}"
    shutil.rmtree(draft, ignore_errors=True)  # a killed process of the same id left it
    draft.mkdir(parents=True)
    git(draft, "init", "--quiet", "--bare", "--template=")
    return draft


# --- one ref of the store


class Ref:
    """The files of the commit the ref NAME of the store names, read whole once per commit, with the writes the running change staged, which its reads see first."""
    pending = None
    author = None

    def __init__(self, name):
        self.name, self.folder, self.tip, self.files, self.memo = name, None, None, {}, {}
        self.loaded()

    def loaded(self):
        """Derives what a subclass keeps beside `files`, which just changed."""

    def derived(self, key, build):
        """BUILD's result, kept per KEY until the files change or the running change stages one, so it always sees what is staged."""
        memo = self.staged_memo if self.pending else self.memo
        if key not in memo:
            memo[key] = build()
        return memo[key]

    def read(self, path):
        if self.pending is not None and path in self.pending:
            return self.pending[path]
        if path not in self.files:
            raise FileNotFoundError(f"{self.name}:{path}")
        return self.files[path]

    def stage(self, path, text):
        self.pending[path] = text
        self.staged_memo = {}  # read only once a file is staged

    def write(self, change):
        """CHANGE's result, its staged files kept as one commit; a change made inside another joins it."""
        if self.pending is not None:
            return change()
        result = self.keep(change)
        shell.touch()  # the task pane and the heartbeat wake on it
        return result

    def view(self):
        if self.pending is None:
            self.refresh()

    def git(self, *args, **options):
        return git(self.folder, *args, **options)

    def refresh(self):
        if (found := home()) is None:
            raise LookupError("teamwork keeps its data in a git repository: run this inside a project's checkout")
        self.folder = found / GIT
        tip = self.newest() if self.folder.is_dir() else ""  # with no store, as in a repository teamwork never wrote, there is nothing to read
        if tip == self.tip:
            return
        self.tip, self.files, self.memo = tip, contents(self.folder, tip) if tip else {}, {}
        self.loaded()

    def newest(self):
        """The commit the ref names, "" while nothing wrote it; a LookupError when git cannot read a ref that is there, since a damaged store is no empty one."""
        for _ in range(3):  # another writer may make the ref between the two reads
            if tip := self.git("rev-parse", "-q", "--verify", f"{self.name}^{{commit}}", check=False).stdout.decode().strip():
                return tip
            if (asked := self.git("show-ref", "--exists", self.name, check=False)).returncode == 2:
                return ""
        raise LookupError(f"{self.folder} is damaged, git cannot read {self.name}: {asked.stderr.decode(errors='replace').strip() or 'its commit is missing'}")

    def commit(self, staged, message):
        """A commit on the read tip with STAGED over its tree, built in an index of its own, since several writers may build at once."""
        index = self.folder / f"index-{os.getpid()}-{threading.get_ident()}"
        env = {"GIT_INDEX_FILE": str(index), **WRITER, "GIT_AUTHOR_NAME": self.author or NAME}
        try:
            self.git("read-tree", *([self.tip] if self.tip else ["--empty"]), env=env)
            listing = "".join(f"100644 {self.git('hash-object', '-w', '--stdin', data=text.encode()).stdout.decode().strip()}\t{path}\n" for path, text in staged.items())
            self.git("update-index", "--index-info", data=listing.encode(), env=env)
            tree = self.git("write-tree", env=env).stdout.decode().strip()
            return self.git("commit-tree", tree, *(["-p", self.tip] if self.tip else []), "-m", message, env=env).stdout.decode().strip()
        finally:
            index.unlink(missing_ok=True)

    def keep(self, change):
        """Runs CHANGE on the newest files and swaps its commit in, again from the newer files on any git failure, since a lost race and gc both surface as one."""
        failure = None
        for _ in range(TRIES):
            self.refresh()
            self.pending = {}
            try:
                result = change()
                staged = self.pending
            finally:
                self.pending = None
            if not staged:
                return result
            message = "write " + ", ".join(staged)
            try:
                if not self.folder.is_dir():
                    create(self.folder.parent)
                self.git("update-ref", "--create-reflog", "-m", message, self.name, self.commit(staged, message), self.tip or "")
                self.git("gc", "--auto", "--quiet", check=False)  # nothing else ever packs this repository
                return result
            except GitFailed as e:
                failure = e
            threading.Event().wait(random.uniform(0, 0.02))
        raise LookupError(f"the write to {self.name} failed {TRIES} times; the last failure: {failure}")


def contents(folder, commit):
    """{path: text} of COMMIT's tree in the git folder FOLDER, read by one batch call."""
    entries = [line.split("\t", 1) for line in git(folder, "ls-tree", "-r", "-z", commit).stdout.decode().split("\0") if line]
    output = git(folder, "cat-file", "--batch", data="".join(f"{head.split()[2]}\n" for head, _ in entries).encode()).stdout if entries else b""
    files, at = {}, 0
    for _, path in entries:
        end = output.index(b"\n", at)
        size = int(output[at:end].split()[2])
        files[path], at = output[end + 1:end + 1 + size].decode(), end + 2 + size
    return files


# --- the move from the older layout


@functools.cache  # once per process and repository, before it takes any lock of its own
def settle(common):
    """Moves an older layout of the repository at COMMON into its folder, or, GRACE after a move, removes the old places; LookupError when an older teamwork
    wrote one again after that, or when COMMON is itself a store, whose live board a move would lock and copy into itself."""
    shell.refuse_store(common)
    folder = common / NAME
    if not (folder / GIT).is_dir():
        if old_folder(common, "changes").is_dir() or old_refs(common):
            move(common, folder)
    elif (folder / NOTE).exists():  # until the last old place is gone, so a clearing under way or broken off is never taken for an older session's write
        with contextlib.suppress(FileNotFoundError):  # another process ended the clearing just now
            began, changes = (folder / NOTE).stat().st_mtime, old_folder(common, "changes")
            if changes.parent == folder and not changes.is_file():
                shut_again(common, folder, changes)
            if time.time() - began > GRACE:
                clear(common, folder)
    elif stray := [name for name, found in ((f"{BOARD} of {common}", old_refs(common)), (str(old_folder(common, "changes")), old_folder(common, "changes").exists())) if found]:
        raise LookupError(STRAY.format(" and ".join(stray), folder))


def old_refs(common, form="%(objectname) %(refname)"):
    """A line per ref an older teamwork keeps in the repository's own git, asked of git, since a packed ref has no file."""
    return git(common, "for-each-ref", f"--format={form}", BOARD, BACKUPS).stdout


def old_folder(common, name):
    """Where an older teamwork kept the data NAME: a common folder that is no `.git`, as a bare repository's, held it inside itself."""
    return (common.parent / ".teamwork" if common.name == ".git" else common / NAME) / name


@contextlib.contextmanager
def alone(folder):
    """Held by one process at a time; released as the folder closes, also by a killed process."""
    folder.mkdir(parents=True, exist_ok=True)
    handle = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        os.close(handle)


def freeze(common, folder):
    """Takes git's own lock file of the old board's ref and leaves it, so git refuses every later write to that ref and still reads it."""
    lock, end = common / f"{BOARD}.lock", time.monotonic() + 10
    lock.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            with open(lock, "x") as made:  # as git takes it, so a write in flight ends first
                made.write(f"{MOVED}{folder}; do not remove this file\n")
            return
        except FileExistsError:
            with contextlib.suppress(OSError):
                if lock.read_text().startswith(MOVED):  # a move broken off left it
                    return
            if time.monotonic() > end:
                raise LookupError(f"{lock} stays taken: when no git command is running there, remove it and run this again") from None
            time.sleep(0.05)


@contextlib.contextmanager
def shut(changes, inside):
    """Held while the records of the old folder CHANGES are copied, one an older save has in flight ended first; from then on every older save fails at its file,
    also where no change was filed yet. A read-only folder would keep the one folder from being deleted, so INSIDE that a file takes its place at the end."""
    changes.parent.mkdir(exist_ok=True)
    with contextlib.suppress(FileExistsError):
        changes.mkdir(0o755 if inside else 0o555)
    if not os.access(changes, os.W_OK):  # made just now, or closed by a move broken off
        yield
        return
    with open(changes / ".lock", "a") as saving:
        fcntl.flock(saving, fcntl.LOCK_EX)
        if not inside:
            changes.chmod(0o555)
        yield
        if inside:
            shutil.rmtree(changes)
            block(changes)


def block(changes):
    changes.write_text(f"{MOVED}{changes.parent / GIT}\n")  # fails where an older save just made the folder again, which the next call names


def shut_again(common, folder, changes):
    """Ends what a move killed after it named the store left of `shut`; LookupError when an older session saved a record there meanwhile."""
    with alone(folder), open(changes / ".lock", "a") if changes.is_dir() else contextlib.nullcontext() as saving:
        if saving:
            fcntl.flock(saving, fcntl.LOCK_EX)
        if changes.is_file() or not (folder / NOTE).exists():  # another process did it while this one waited
            return
        if records := late_records(common, changes, json.loads((folder / NOTE).read_text())):
            raise LookupError(STRAY.format(" and ".join(records), folder))
        if saving:
            shutil.rmtree(changes)
        block(changes)


def late_records(common, changes, marks):
    """The path of each record in the old folder CHANGES that is not as the move, whose MARKS these are, copied it."""
    return [str(path) for path in changes.glob("[0-9]*.json") if marks.get(os.path.relpath(path, common)) != mark(path.read_bytes())]


def mark(data):
    """What tells the bytes DATA of an old file from any other: their length and hash."""
    return [len(data), hashlib.sha256(data).hexdigest()]


def note_down(folder, marks):
    """Keeps in FOLDER the MARKS of what was copied, by each old file's path from the git folder; the day starts again."""
    draft = folder / f"{NOTE}.draft"
    draft.write_text(json.dumps(marks))
    os.replace(draft, folder / NOTE)


def move(common, folder):
    """Copies the older layout into the folder and names the store last, so a killed move starts over; the old places stay, refusing writes."""
    changes = old_folder(common, "changes")
    with alone(folder):
        if (folder / GIT).is_dir():  # another process moved it while this one waited
            return
        freeze(common, folder)
        with shut(changes, changes.parent == folder):
            copy(common, folder, changes)


def copy(common, folder, changes):
    """The copying of `move`, up to the store's name."""
    draft, refs, kept, marks = begin(folder), old_refs(common), {}, {}
    if refs:
        git(draft, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", str(common), f"+{BOARD}*:{BOARD}*")
    for path in changes.glob("[0-9]*.json"):
        data = path.read_bytes()
        kept[path.name], marks[os.path.relpath(path, common)] = data.decode(), mark(data)
    if kept:
        ledger = Ref(CHANGES)
        ledger.folder = draft
        git(draft, "update-ref", CHANGES, ledger.commit(kept, f"move {len(kept)} change records from {changes}"), "")
    # a commit's id covers all it holds, so equal ids with every object present read back equal
    if old_refs(draft) != refs or kept and contents(draft, CHANGES) != kept:
        raise LookupError(f"the copy of the board in {draft} differs from {common}; nothing moved")
    git(draft, "fsck", "--connectivity-only", "--no-dangling")
    for source, target in plain_files(common):
        data = source.read_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        marks[os.path.relpath(source, common)] = mark(data)
    note_down(folder, marks)
    os.rename(draft, folder / GIT)


def plain_files(common):
    """(old path, new path) of each plain file an older teamwork kept: hand-offs, the close log and the live runs' transcripts and counts."""
    folders = [(old_folder(common, name), common / NAME / name) for name in PLAIN] + [(common / "teamwork-live", common / NAME / "live")]
    pairs = [(path, to / path.relative_to(old)) for old, to in folders if old != to for path in old.rglob("*") if path.is_file()]
    counts = [common / "teamwork-live-runs", *common.glob("worktrees/*/teamwork-live-runs")]
    return pairs + [(path, common / NAME / "live-runs" / path.parent.name) for path in counts if path.is_file()]


def clear(common, folder):
    """Removes the old places, or nothing when an older session wrote there since the move: a plain file's late text is appended to its copy and the day
    starts again; a late record is named by a LookupError, since only a person can say how two boards join. A killed clearing goes on at the next call."""
    with alone(folder):
        if not (folder / NOTE).exists():  # another process cleared them while this one waited
            return
        marks, late = json.loads((folder / NOTE).read_text()), False
        records = late_records(common, old_folder(common, "changes"), marks)
        for line in old_refs(common).decode().splitlines():
            sha, name = line.split(" ", 1)
            if git(folder / GIT, "cat-file", "-e", sha, check=False).returncode:  # a commit the move did not copy
                records.append(f"{name} of {common}")
        if records:
            raise LookupError(STRAY.format(" and ".join(records), folder))
        pairs = plain_files(common)
        for source, target in pairs:
            data, name = source.read_bytes(), os.path.relpath(source, common)
            copied = marks.get(name, mark(b""))
            if text := data[copied[0]:] if mark(data[:copied[0]]) == copied else data:  # a file written anew comes whole
                late = True
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, "ab") as kept:
                    kept.write(text)
                note_down(folder, marks := {**marks, name: mark(data)})
        if late:
            return
        for source, _ in pairs:
            source.unlink()
        folders = [old for name in ("changes", *PLAIN, *CACHES) if (old := old_folder(common, name)) != folder / name or name == "changes"]
        for path in [*folders, *(common / name for name in LOOSE), *common.glob("teamwork-board-index-*")]:
            if path.is_dir():
                path.chmod(0o755)
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        exclude = (common / "info" / "exclude").resolve()
        if exclude.is_file():
            names = {f"/.teamwork/{name}/".encode() for name in ("board", "changes", *PLAIN, *CACHES)}
            kept = b"".join(line for line in exclude.read_bytes().splitlines(keepends=True) if line.strip() not in names)
            draft = exclude.with_name("exclude.teamwork")
            draft.write_bytes(kept)
            shutil.copymode(exclude, draft)
            os.replace(draft, exclude)  # whole or not at all, since the person's lines are in it
        refs = old_refs(common, "delete %(refname) %(objectname)")
        (common / f"{BOARD}.lock").unlink(missing_ok=True)  # git takes it to delete the ref, only while the ref still names what moved
        git(common, "update-ref", "--stdin", data=refs)
        for path in (old_folder(common, "board"), old_folder(common, "board").parent, common / BACKUPS, common / "logs" / BACKUPS):
            with contextlib.suppress(OSError):  # gone already, or kept for a file that is not teamwork's
                path.rmdir()
        (folder / NOTE).unlink()
