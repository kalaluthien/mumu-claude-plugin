"""Lines in which processes wait for one thing at a time, each a folder of tickets a live process holds open: the merges of one base, and what
`use-landing.py turn` shares out. A ticket is a numbered file under a lock that dies with its process, so a killed one or a restart frees its place.
A turn's command inherits the lock, so the system frees the place once the last process that holds it ends, however the turn itself ended.
A plain resource name is the whole machine's, its line kept for the person in `<Claude config>/teamwork/turns/`, one for every repository; `repo:<name>` is
this repository's, kept beside the merge queue. Every turn also takes a ticket of the machine, which bars nobody but a turn that asked for it alone. LOG keeps what each turn cost."""
import contextlib
import fcntl
import json
import os
import pathlib
import re
import resource as usage
import subprocess
import sys
import time

import agent
import model
import policy
import shell
import store

FOLDER, MACHINE, LOG = "turns", ".machine", ".log.jsonl"  # a resource's name opens with no dot, so neither is one
RESOURCE = re.compile(r"(repo:)?([A-Za-z0-9][\w.-]*)")
HELD = "TEAMWORK_TURN"  # the turn a command runs in, set for it: ALONE or SHARED, a space, and the folder of the line, since two repositories may name a `repo:` resource alike
ALONE, SHARED = "alone", "shared"
CALLER_VENV = "TEAMWORK_CALLER_VENV"  # the VIRTUAL_ENV `take-turn` was called with, which uv replaces with its own
GRACE = 30  # seconds past the limit in which a turn ends its own command; one that has not is frozen, and the next passes it
STOPPED = 124  # the exit code of a command stopped at the limit, as `timeout` gives


def alive(handle):
    try:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    return False


def tickets(folder):
    """The live tickets of the line FOLDER, first come first, each as a dict with `path`; a dead process's lock died with it, so its ticket is left out."""
    found = []
    for path in sorted(folder.glob("*.json")):
        with contextlib.suppress(FileNotFoundError), path.open() as handle:  # a new ticket may remove a dead one meanwhile
            if alive(handle):
                found.append({**json.load(handle), "path": path})
    return found


def write(handle, ticket):
    """TICKET over what HANDLE holds, in one call, since another session may read it now, and no shorter than what it covers."""
    os.pwrite(handle.fileno(), json.dumps(ticket).ljust(4000).encode(), 0)


@contextlib.contextmanager
def ticket(folder, fields, inherited=False):
    """Takes a ticket holding FIELDS in the line FOLDER and keeps the place inside; yields its path and, before it, a function that starts the turn's time anew, writes the fields it is
    given and returns the ticket. INHERITED lets a child started with `close_fds=False` keep the place too, until the inside ends without an exception."""
    def start(**changed):
        held = {**json.loads(path.read_text()), "turn": time.time(), **changed}  # read anew, since another process may have marked it
        write(handle, held)
        return {**held, "path": path}
    with store.alone(folder):  # one at a time, so no ticket appears ahead of one that already looked, and no number is taken while its old ticket goes
        for old in list(folder.iterdir()):
            with old.open() as handle:
                if not alive(handle):
                    old.unlink()
        path = folder / f"{max((int(old.stem) for old in folder.glob('*.json')), default=0) + 1:09d}.json"
        draft = path.with_suffix(".new")
        handle = draft.open("w")
        fcntl.flock(handle, fcntl.LOCK_EX)
        write(handle, {**fields, "at": shell.stamp(), "turn": None})
        draft.rename(path)
    with handle:  # closing it ends the ticket, unless a child holds it
        os.set_inheritable(handle.fileno(), inherited)
        yield start, path
        fcntl.flock(handle, fcntl.LOCK_UN)  # so what a finished command left behind, such as a build's server, keeps no place


@contextlib.contextmanager
def wait(folder, fields, bars, say):
    """A `ticket` its command inherits, held inside once no earlier one BARS it, telling SAY each new list of those; yields the function that starts its time."""
    with ticket(folder, fields, inherited=True) as (start, path):
        shown = []
        while ahead := [one for one in tickets(folder) if one["path"] < path and bars(one)]:
            if (seen := [one["path"] for one in ahead]) != shown:
                say(ahead)
                shown = seen
            time.sleep(0.5)
        yield start


# --- the turns at a resource


def machine_folder():
    return shell.config_folder() / "teamwork" / FOLDER


def folder_of(resource):
    """The line of RESOURCE; a Refused for a name of another form, LookupError for a `repo:` one outside a repository."""
    found = RESOURCE.fullmatch(resource)
    if not found:
        raise model.Refused(f"{resource}: a resource wants a name of letters, digits, `.`, `_` and `-`, a letter or digit first, after `repo:` for a thing of this repository alone")
    root = store.data_folder(FOLDER) if found[1] else machine_folder()
    if root is None:
        raise LookupError("run it inside the repository")
    return root / found[2]


def under_way():
    """Every ticket this repository and the machine hold for a resource, by line, first come first."""
    return [ticket for root in (machine_folder(), store.data_folder(FOLDER)) if root and root.is_dir()
            for folder in sorted(root.iterdir()) if folder.is_dir() and folder.name != MACHINE for ticket in tickets(folder)]


def name_of(ticket):
    return f"{ticket['resource']} by {ticket['by'] or 'a session with no name'}"


def outlasted(ticket):
    return bool(ticket["turn"]) and time.time() - ticket["turn"] > ticket["limit"]


def most():  # read at a turn, not at import, since a hook imports this file and must outlive a broken policy file
    # kept TEAMWORK_TURN_LIMIT as a seam: a replay waits seconds on a turn past its limit
    return float(os.environ.get("TEAMWORK_TURN_LIMIT") or policy.TURN_SECONDS)


class Turn:
    """A turn at RESOURCE held by this process: `run` hands a command, given way to the person's own work, and the environment that says so to a caller's function, which starts it with `close_fds=False`, and logs what it cost."""

    def __init__(self, resource, alone, limit, begin):
        self.resource, self.limit, self.begin, self.asked, self.begun = resource, limit, begin, time.time(), None
        self.environment = {**os.environ, HELD: f"{ALONE if alone else SHARED} {folder_of(resource)}"}

    def lost(self):
        """Whether the next in line passed this turn, as `outlasted` tells it, be it in a command or idle between two."""
        return self.begun is not None and time.time() - self.begun > self.limit

    def mark(self):
        self.begin()
        self.begun = time.time()

    def run(self, command, started):
        if self.lost():
            raise shell.NoAnswer(f"the turn at {self.resource} went to the next in line, since this process outlasted it; ask for it again")
        self.mark()
        began, used, load, stopped = time.time(), cpu_seconds(), os.getloadavg()[0], False
        try:
            with shell.stoppable():
                return started(["nice", "-n", str(policy.TURN_NICE), *command], self.environment)
        except shell.NoAnswer:
            stopped = True
            raise
        finally:
            log({"at": shell.stamp(), "resource": self.resource, "repository": repository(), "command": name_in(command), "waited": round(began - self.asked, 1),
                 "ran": round(time.time() - began, 1), "cpu": round(cpu_seconds() - used, 1), "load": round(load, 1), "stopped": stopped})
            self.asked = time.time()
            if not self.lost():
                self.mark()  # so the next does not pass it between two commands


def cpu_seconds():
    """The processor time of every child this process waited for, with those they waited for."""
    spent = usage.getrusage(usage.RUSAGE_CHILDREN)
    return spent.ru_utime + spent.ru_stime


def repository():
    """The main checkout this process works in; None outside a repository."""
    folder = store.data_folder(FOLDER)
    return next((str(above.parent) for above in folder.parents if above.name == ".git"), None) if folder else None


def name_in(command):
    """The file name of the program COMMAND runs, past an interpreter's, and never an argument, which may hold what is private."""
    names = [pathlib.Path(word).name for word in command[:2]]
    return names[1] if len(names) > 1 and re.fullmatch(r"python[\d.]*|(?:ba|z)?sh", names[0], re.IGNORECASE) and not command[1].startswith("-") else names[0]


def log(line):
    machine_folder().mkdir(parents=True, exist_ok=True)
    with (machine_folder() / LOG).open("a") as handle:  # one short write to a file opened to append, so lines of two turns never mix
        handle.write(json.dumps(line) + "\n")


@contextlib.contextmanager
def hold(resource, by, command, limit, alone=False):
    """The `Turn` at RESOURCE of the session BY, held inside, once no turn asked before is under way there, nor one on the machine that bars it;
    the next passes it LIMIT seconds after its command began, as a frozen process's must be."""
    fields = {"resource": resource, "by": by, "alone": alone, "limit": limit, "command": name_in(command)}
    asked = time.time()

    def say(ahead):
        print(f"turn at {resource} waits for {', '.join(map(name_of, ahead))}", file=sys.stderr, flush=True)
    with wait(folder_of(resource), fields, lambda one: not outlasted(one), say) as begin, \
         wait(machine_folder() / MACHINE, fields, lambda one: (alone or one["alone"]) and not outlasted(one), say) as begin_machine:
        def start():
            begin()
            begin_machine()
        turn = Turn(resource, alone, limit, start)
        turn.asked = asked
        yield turn


def run(resource, command, alone):
    """Runs COMMAND once the turn at RESOURCE is this session's, with the machine to itself when ALONE; its exit code."""
    folder = folder_of(resource)  # a wrong name told first
    kept, _, held = os.environ.get(HELD, "").partition(" ")
    if held:  # a command waiting inside its own turn for another would let two of them wait on each other for ever
        if held != str(folder) or alone and kept != ALONE:
            raise model.Refused(f"this command runs in a turn at {pathlib.Path(held).name}, so it can take no other: end that turn first, or ask for both under one name")
        with shell.stoppable():
            return start(["nice", "-n", "0", *command], callers(os.environ))  # lowered already, and `nice` gives its codes here too
    try:
        with hold(resource, agent.writer().name, command, most() + GRACE, alone) as turn:
            return turn.run(command, lambda argv, environment: start(argv, callers(environment), most()))
    except shell.NoAnswer as e:
        print(e, file=sys.stderr, flush=True)
        return STOPPED


def callers(environment):
    """ENVIRONMENT as the caller had it: uv runs this script in an environment of its own, whose Python a command would else find before the caller's."""
    own = environment.get("VIRTUAL_ENV")
    kept = {key: value for key, value in environment.items() if key != CALLER_VENV}
    if own and pathlib.Path(own).resolve() == pathlib.Path(sys.prefix).resolve():
        first, _, rest = kept.get("PATH", "").partition(os.pathsep)
        kept |= {"PATH": rest} if first == str(pathlib.Path(own, "bin")) else {}
        del kept["VIRTUAL_ENV"]
        lead = pathlib.Path(kept.get("PATH", "").partition(os.pathsep)[0]).parent  # an active one leads the PATH, for a call that did not come by `take-turn`
        venv = environment.get(CALLER_VENV, str(lead) if (lead / "pyvenv.cfg").is_file() else "")
        kept |= {"VIRTUAL_ENV": venv} if venv else {}
    return kept


def start(command, environment, limit=None):
    """COMMAND's exit code, 128 and the signal's number when one ended it, a NoAnswer past LIMIT seconds."""
    with subprocess.Popen(command, env=environment, close_fds=False) as process:  # it keeps the turn's place by the inherited lock
        try:
            code = process.wait(limit)
        except subprocess.TimeoutExpired as e:
            shell.stop_all(process)
            raise shell.NoAnswer(f"the turn's limit of {limit:g} seconds passed, so its command was stopped") from e
    return code if code >= 0 else 128 - code
