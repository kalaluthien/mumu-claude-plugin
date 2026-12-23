"""What a long run did so far, kept in a file of its own while it goes, so a run stopped at any moment leaves each result it finished and anyone reads how far it
is without asking it. A file is there only until its run ends, so whatever a file holds is partial, and it is running only while the run's own process
holds the file's lock, which no child of it inherits.

Each line is one JSON record: `run`, what runs, with its `root`, `pid`, `at` in epoch seconds, what starting it `again` does and its `inputs`, which opens each start
of the run; `left`, items it will do, `more` when others may follow; `start` and `done`, an item, with what it `said` and a `detail`; `kept`, the key of a verdict a
later start may take, with what it `said`; `begun`, a check whose runs are counted; `refs`, the refs it saw; `stopped`, a signal ended it. Every tool that writes
such files in a `runs` folder below the git common dir is read here."""
import contextlib
import dataclasses
import fcntl
import hashlib
import json
import os
import time

import shell
import store

FOLDER = "runs"
KEPT_SECONDS = 86400  # a stopped run nobody started again within a day is of no use
UNSURE_SECONDS = 2  # what ends a run, such as a shutdown, may end its checks' programs first, so a fail this fresh when the signal came may be that of a cut check; none passes
LOCK_TRIES = 20  # a reader holds the lock for a moment, so a writer asks again before it takes the file for another run's


@dataclasses.dataclass
class State:
    """What a run's records say: `head` its newest opening record, `done` each item with its record, `running` each item with its start, `left` the items
    neither done nor running, `kept` each key with its verdict, `begun` how often each check ran over every start."""
    head: dict = dataclasses.field(default_factory=dict)
    planned: dict = dataclasses.field(default_factory=dict)
    done: dict = dataclasses.field(default_factory=dict)
    running: dict = dataclasses.field(default_factory=dict)
    kept: dict = dataclasses.field(default_factory=dict)
    begun: dict = dataclasses.field(default_factory=dict)
    more: bool = False
    refs: str = ""
    last: float = 0
    live: bool = False

    @property
    def left(self):
        return [item for item in self.planned if item not in self.done and item not in self.running]


def state(text):
    """The State the records in TEXT add up to; a line cut short by the end of its writer, or no record, is passed over."""
    found, times = State(), {}
    for line in text.splitlines():
        try:
            record = json.loads(line)
            at = record["at"]
        except (ValueError, KeyError, TypeError):
            continue
        found.last = at
        if "run" in record:
            found.head, found.planned, found.done, found.running = record, {}, {}, {}
        elif "left" in record:
            found.planned.update(dict.fromkeys(record["left"]))
            found.more = record.get("more", False)
        elif "start" in record:
            found.running[record["start"]] = at
        elif "done" in record:
            found.running.pop(record["done"], None)
            found.done[record["done"]] = record
        elif "kept" in record:
            found.kept[record["kept"]], times[record["kept"]] = record["said"], at
        elif "begun" in record:
            found.begun[record["begun"]] = found.begun.get(record["begun"], 0) + 1
        elif "refs" in record:
            found.refs = record["refs"]
        elif "stopped" in record:
            for key in [key for key, said in times.items() if said > at - UNSURE_SECONDS and found.kept.get(key) == "fail"]:
                del found.kept[key]
            found.done = {item: said for item, said in found.done.items() if said["at"] <= at - UNSURE_SECONDS or said.get("said") == "pass"}
    return found


class Run:
    """The file of the run WHAT in the checkout ROOT, which this process holds. `was` is the State a stopped run of the same INPUTS left, empty for none, for
    other inputs or for INPUTS None. Where nothing can be kept, outside a repository or in a folder it cannot write, every call does nothing."""

    def __init__(self, what, root, again, inputs=None):
        self.head = {"run": what, "root": str(root), "pid": os.getpid(), "again": again, "inputs": json.loads(json.dumps(inputs))}
        self.handle, self.was = None, State()
        with contextlib.suppress(OSError):
            folder = store.data_folder(FOLDER)
            if folder is None:
                return
            folder.mkdir(parents=True, exist_ok=True)
            prune(folder)
            name = hashlib.sha256(json.dumps([what, str(root)]).encode()).hexdigest()[:16]
            self.path = folder / f"{name}.jsonl"
            if (handle := locked(self.path)) is None:  # the same run goes on in another process
                self.path = folder / f"{name}-{os.getpid()}.jsonl"
                handle = locked(self.path)
            self.handle = handle
            text = os.pread(handle, os.fstat(handle).st_size, 0).decode(errors="replace")
            was = state(text)
            if inputs is not None and was.head.get("inputs") == self.head["inputs"]:
                self.was = was
                self.note(**self.head)
            else:
                self.restart()

    def restart(self):
        """Forgets what a stopped run left."""
        self.was = State()
        if self.handle is not None:
            os.ftruncate(self.handle, 0)
            self.note(**self.head)

    def note(self, **record):
        """Adds one record, in one write, so records of several threads never mix; a line before it that its writer's end cut short is closed first."""
        if self.handle is not None:
            with contextlib.suppress(OSError):  # a full disk is no reason to lose the run
                os.write(self.handle, (("\n" if "run" in record else "") + json.dumps({**record, "at": time.time()}) + "\n").encode())

    def plan(self, items, more=False):
        self.note(left=list(items), more=more)

    @contextlib.contextmanager
    def item(self, name):
        """The item NAME, started, and done with what the block puts in the list it is given, a result and a detail at most; a block that raises leaves it undone."""
        said = []
        self.note(start=name)
        yield said
        self.note(done=name, said=said[0], **({"detail": said[1]} if said[1:] else {}))

    def stop(self, number):
        """The signal NUMBER ends the run, which then kills its checks, so nothing they say from here on is kept."""
        self.note(stopped=number)
        self.handle = None

    def end(self):
        """The run is whole: its answer is its caller's now, and the file goes."""
        if self.handle is not None:
            with contextlib.suppress(OSError):
                self.path.unlink(missing_ok=True)
            os.close(self.handle)
            self.handle = None


def locked(path):
    """A handle that alone holds PATH, made when missing, or None while another process holds it."""
    for _ in range(LOCK_TRIES):
        handle = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if os.fstat(handle).st_nlink:  # else the run that held it ended meanwhile and removed it
                return handle
        except BlockingIOError:
            time.sleep(0.01)
        os.close(handle)
    return None


def alive(handle):
    try:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    return False


def prune(folder):
    """Removes the files of FOLDER whose run stopped more than KEPT_SECONDS ago."""
    for path in folder.glob("*.jsonl"):
        with contextlib.suppress(FileNotFoundError), path.open() as handle:
            if time.time() - path.stat().st_mtime > KEPT_SECONDS and not alive(handle):
                path.unlink()


def runs():
    """The State of each run under way or stopped in this repository, the oldest start first; reading writes nothing and waits for nobody."""
    common, found = shell.common_folder(), []
    if common is None:
        raise LookupError("run it inside the repository")
    for path in common.glob(f"*/{FOLDER}/*.jsonl"):
        with contextlib.suppress(FileNotFoundError), path.open(errors="replace") as handle:  # a run that ends removes its file
            live = alive(handle)  # asked before the read, so a run that ends between them reads as running, never one still going as stopped
            one = state(handle.read())
            if one.head and path.exists():
                one.live = live
                found.append(one)
    return sorted(found, key=lambda one: one.head["at"])


def lasted(seconds):
    return f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.0f} min"


def lines(one, now):
    """The lines that show the State ONE at the time NOW."""
    head, left = one.head, f"{len(one.left)} left{', more may follow' if one.more else ''}"
    where = f"{head['run']} in {head['root']}"
    if one.live:
        yield f"{where}: running for {lasted(now - head['at'])}: {len(one.done)} done, {len(one.running)} running, {left}"
    else:
        yield f"{where}: stopped {lasted(now - one.last)} ago, so partial and no verdict: {len(one.done)} done, {len(one.running)} cut short, {left}; {head.get('again', '')}"
    said = {}
    for item, record in one.done.items():
        said.setdefault(record.get("said"), []).append(item)
    for verdict, items in said.items():
        yield f"- {verdict}: {', '.join(items)}"
    for record in one.done.values():
        if record.get("detail") and record["said"] != "pass":
            yield "\n".join(f"  {line}" for line in record["detail"].splitlines())
    if one.running:
        yield f"- {'running' if one.live else 'cut short'}: " + ", ".join(f"{item} ({lasted((now if one.live else one.last) - at)})" for item, at in one.running.items())
    if one.left:
        yield f"- left: {', '.join(one.left)}"
