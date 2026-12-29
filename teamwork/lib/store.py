"""The one folder teamwork keeps a repository's data in, `<git common dir>/teamwork/`, so deleting it removes all of it: the bare repository `store.git`, whose
refs hold the board and the change records, a commit per write, beside the plain files a part writes under `data_folder`. The first write makes it."""
import contextlib
import fcntl
import functools
import json
import os
import pathlib
import random
import shutil
import sys
import tempfile
import threading

import compatibility
import model
import shell

NAME, GIT = shell.STORE
BOARD, CHANGES = model.REF, "refs/teamwork-changes"
TRIES = 100  # 40 writers racing gc on one task needed at most 34 in the probes
WRITER = {"GIT_AUTHOR_EMAIL": "teamwork@localhost", "GIT_COMMITTER_NAME": "teamwork", "GIT_COMMITTER_EMAIL": "teamwork@localhost"}


class GitFailed(Exception):
    pass


def git(folder, *args, data=None, env=None, check=True):
    done = shell.run(["git", f"--git-dir={folder}", *args], capture_output=True, input=data, env={**os.environ, **(env or {})})
    if check and done.returncode:
        raise GitFailed(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done


# --- the folder


def home():
    """`<git common dir>/teamwork` of the current folder's repository; None outside a repository, or with no git."""
    common = shell.common_folder()
    if common is None:
        return None
    shell.refuse_store(common)
    if not (common / NAME / GIT).is_dir():
        unheld(common)
    return common / NAME


unheld = functools.cache(compatibility.refuse_older)  # asked once a process, as each later look at the folder starts no git


def data_folder(name):
    """The folder NAME in it, where a part keeps its plain files, the same for every worktree; None outside a repository. Its writer makes it."""
    return (folder := home()) and folder / name


def locked(handle):
    """Whether another process holds the lock of the file HANDLE."""
    try:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    return False


def load(name, file, default):
    """The JSON in FILE of the data folder NAME; DEFAULT where nothing was kept."""
    try:
        return json.loads((data_folder(name) / file).read_text())
    except FileNotFoundError:
        return default


def keep(name, file, update):
    """Writes FILE of the data folder NAME whole as the JSON UPDATE gives, asked alone; None writes nothing."""
    with alone(folder := data_folder(name)):
        if (kept := update()) is not None:
            draft = folder / f"{file}.new"
            draft.write_text(json.dumps(kept))
            draft.rename(folder / file)


def create(folder):
    """Makes the store in FOLDER unless another process does first; aside and renamed, so no one meets half a store."""
    draft = folder / f"{GIT}.{os.getpid()}"
    shutil.rmtree(draft, ignore_errors=True)  # a killed process of the same id left it
    draft.mkdir(parents=True)
    git(draft, "init", "--quiet", "--bare", "--template=")
    try:
        os.rename(draft, folder / GIT)
    except OSError:
        shutil.rmtree(draft)
        if not (folder / GIT).is_dir():
            raise


@functools.cache
def look_over(folder):
    """Refuses a store with a ref in a later format before a process's first read, since a call may write one ref and then read the other; only then, since a merge it
    already pushed must still be recorded when a later version moves the board meanwhile."""
    for ref in (BOARD, CHANGES):
        compatibility.format_of(ref, mark(folder, ref))


def mark(folder, ref):
    """The text of the format file of REF in the git folder FOLDER; None where it has none."""
    shown = git(folder, "cat-file", "blob", f"{ref}:{compatibility.MARK}", check=False)
    return None if shown.returncode else shown.stdout.decode(errors=compatibility.codec(compatibility.MARK))


# --- one ref of the store


class Ref:
    """The files of the commit the ref NAME of the store names, read whole once per commit, with the writes the running change staged, which its reads see first."""
    pending = None
    author = None

    def __init__(self, name):
        self.name, self.folder, self.tip, self.files, self.memo, self.move = name, None, None, {}, {}, {}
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
        if found := self.folder.is_dir():
            look_over(self.folder)
        tip = self.newest() if found else ""  # with no store, as in a repository teamwork never wrote, there is nothing to read
        if tip == self.tip:
            return
        held = contents(self.folder, tip) if tip else {}
        files, older = compatibility.opened(self.name, held)
        self.tip, self.files, self.memo, self.move = tip, files, {}, compatibility.moved(held, files) if older else {}
        self.loaded()

    def newest(self):
        """The commit the ref names, "" while nothing wrote it; a LookupError when git cannot read a ref that is there, since a damaged store is no empty one."""
        for _ in range(3):  # another writer may make the ref between the two reads
            if tip := self.git("rev-parse", "-q", "--verify", f"{self.name}^{{commit}}", check=False).stdout.decode().strip():
                return tip
            if (asked := self.git("show-ref", "--exists", self.name, check=False)).returncode == 2:
                return ""
        raise LookupError(f"{self.folder} is damaged, git cannot read {self.name}: {asked.stderr.decode(errors='replace').strip() or 'its commit is missing'}")

    def commit(self, staged, message, tip):
        """A commit on TIP with STAGED, {path: its text, None to remove it}, over its tree, built in an index of its own, since several writers may build at once."""
        index = self.folder / f"index-{os.getpid()}-{threading.get_ident()}"
        env = {"GIT_INDEX_FILE": str(index), **WRITER, "GIT_AUTHOR_NAME": self.author or NAME}
        try:
            self.git("read-tree", *([tip] if tip else ["--empty"]), env=env)
            gone = "".join(f"0 {'0' * len(tip)}\t{path}\n" for path, text in staged.items() if text is None)  # first, since a new file may take a removed one's name for its folder
            self.git("update-index", "--index-info", data=(gone + self.hashed({path: text for path, text in staged.items() if text is not None})).encode(), env=env)
            tree = self.git("write-tree", env=env).stdout.decode().strip()
            return self.git("commit-tree", tree, *(["-p", tip] if tip else []), "-m", message, env=env).stdout.decode().strip()
        finally:
            index.unlink(missing_ok=True)

    def hashed(self, files):
        """The index lines of FILES, {path: text}, each kept as a blob, all by one git call, since a move may change thousands."""
        with tempfile.TemporaryDirectory() as folder:
            places = [pathlib.Path(folder, str(n)) for n in range(len(files))]
            for place, (path, text) in zip(places, files.items()):
                place.write_bytes(text.encode(errors=compatibility.codec(path)))
            blobs = self.git("hash-object", "-w", "--no-filters", "--stdin-paths", data="".join(f"{place}\n" for place in places).encode()).stdout.decode().split()
        return "".join(f"100644 {blob}\t{path}\n" for blob, path in zip(blobs, files, strict=True))

    def keep(self, change):
        """Runs CHANGE on the newest files and swaps its commit in, on one of the move where they were in an older format, again from the newer files on any git failure, since a lost race and gc both surface as one."""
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
                back = self.move and compatibility.way_back(self.folder, self.name, self.tip)
                base = self.commit(self.move, f"move to the newest format\n\n{back}", self.tip) if self.move else self.tip
                self.git("update-ref", "--create-reflog", "-m", message, self.name, self.commit(staged, message, base), self.tip or "")
                if self.move:
                    print(back, file=sys.stderr)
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
        files[path], at = output[end + 1:end + 1 + size].decode(errors=compatibility.codec(path)), end + 2 + size
    return files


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
