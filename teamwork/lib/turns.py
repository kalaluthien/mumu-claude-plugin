"""Lines in which processes wait for one thing at a time, each a folder of tickets: the merges of one base, and what `use-landing.py turn` shares out.
A ticket is a numbered file under a lock that dies with its process, so a killed one or a restart frees its place; a turn's command inherits the lock.
A plain resource name is the whole machine's, its line in `<Claude config>/teamwork/turns/`; `repo:<name>` is this repository's, kept beside the merge queue.
The machine's line sits there and not in `${CLAUDE_PLUGIN_DATA}`, since a worker's command gets no such variable.
Every turn also takes a ticket of the machine, which bars nobody but a turn that asked for it alone. LOG keeps what each turn and each place cost, and how its command ended.
A run outside a whole check's turn, such as a fixture runner or a command its caller calls light, takes one of a few places over the machine instead and runs behind that check."""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import pwd
import re
import resource as usage
import subprocess
import sys
import time

import agent
import model
import own_time
import policy
import shell
import store

FOLDER, MACHINE, LOG = "turns", ".machine", ".log.jsonl"  # a resource's name opens with no dot, so neither is one
RESOURCE = re.compile(r"(repo:)?([A-Za-z0-9][\w.-]*)")
HELD = "TEAMWORK_TURN"  # the turn a command runs in: ALONE or SHARED, a space, and the folder of the line, since two repositories may name a `repo:` resource alike
ALONE, SHARED = "alone", "shared"
CHECK_RUNNER = "CHECK_RUNNER"  # set by a repository's whole check for its runners, which hold one of its job slots each
PLACE = "TEAMWORK_PLACE"  # set for what a run with a place starts, or it could wait for the place that run holds; and for all the whole check runs
CALLER_VENV = "TEAMWORK_CALLER_VENV"  # the VIRTUAL_ENV `take-turn` was called with, which uv replaces with its own
MARKS = 5  # seconds of the run between two marks of what a turn's command was held up
GRACE = 30  # seconds past the limit in which a turn ends its own command; one that has not is frozen, and the next passes it
STOPPED = 124  # the exit code of a command stopped at the limit, as `timeout` gives
WHY_LINES, WHY_LETTERS = 5, 600  # how much of a failed check's output the log keeps


def tickets(folder):
    """The live tickets of the line FOLDER, first come first, each as a dict with `path`."""
    found = []
    for path in sorted(folder.glob("*.json")):
        with contextlib.suppress(FileNotFoundError), path.open() as handle:  # a new ticket may remove a dead one meanwhile
            if store.locked(handle):
                found.append({**json.load(handle), "path": path})
    return found


def write(handle, ticket):
    """TICKET over what HANDLE holds, in one call, since another session may read it now, and no shorter than what it covers."""
    os.pwrite(handle.fileno(), json.dumps(ticket).ljust(4000).encode(), 0)


@contextlib.contextmanager
def ticket(folder, fields, cut=None):
    """Takes a ticket holding FIELDS in the line FOLDER and keeps the place inside; yields a function that starts the turn's time anew, writes the fields it is given and returns the ticket, and the ticket's path;
    its `hold` writes the seconds that time was held up, which `outlasted` leaves out.
    With CUT, a child started with `close_fds=False` holds the place too, and keeps it past the inside when CUT says that its command was cut off."""
    def start(**changed):
        held = {**json.loads(path.read_text()), "turn": time.time(), "clock": time.monotonic(), "held": 0, **changed}  # read anew, since another process may have marked it
        write(handle, held)
        return {**held, "path": path}
    start.hold = lambda seconds: write(handle, {**json.loads(path.read_text()), "held": seconds})
    with store.alone(folder):  # so no ticket appears ahead of one that already looked, and no number is taken while its old ticket goes
        for old in list(folder.iterdir()):
            with old.open() as handle:
                if not store.locked(handle):
                    old.unlink()
        path = folder / f"{max((int(old.stem) for old in folder.glob('*.json')), default=0) + 1:09d}.json"
        draft = path.with_suffix(".new")
        handle = draft.open("w")
        fcntl.flock(handle, fcntl.LOCK_EX)
        write(handle, {**fields, "at": shell.stamp(), "turn": None})
        draft.rename(path)
    with handle:  # closing it ends the ticket, unless a child holds it
        os.set_inheritable(handle.fileno(), cut is not None)
        try:
            yield start, path
        finally:
            if not (cut and cut()):
                fcntl.flock(handle, fcntl.LOCK_UN)  # so what a finished command left behind, such as a build's server, keeps no place


@contextlib.contextmanager
def wait(folder, fields, bars, say, cut):
    """A `ticket` with CUT, held inside once no earlier one BARS it, telling SAY each new list of those; yields the function that starts its time."""
    with ticket(folder, fields, cut) as (start, path):
        shown = []
        while ahead := [one for one in tickets(folder) if one["path"] < path and bars(one)]:
            if (seen := [one["path"] for one in ahead]) != shown:
                say(ahead)
                shown = seen
            time.sleep(0.5)
        yield start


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
    """Whether the turn of TICKET had its limit of its own time, or its keeper is frozen, which then marks no more of what it was held up."""
    # `clock` is the same for each process of the machine and stands still while it sleeps, unlike the time of `turn`, which a ticket of an older session has alone
    ran = time.monotonic() - ticket["clock"] if ticket.get("clock") else time.time() - (ticket["turn"] or 0)
    return bool(ticket["turn"]) and ran - ticket.get("held", 0) > ticket["limit"]


def waits(pids, roots=None, places=None):
    """Whether a process of PIDS waits now for a turn or a place that this account's sessions share, or in a line of the folders ROOTS and PLACES."""
    roots = [root for root in (machine_folder(), store.data_folder(FOLDER)) if root] if roots is None else roots
    lines = [*(folder for root in roots if root.is_dir() for folder in root.iterdir() if folder.is_dir()), places or places_folder()]
    return any(one.get("pid") in pids and not one["turn"] for folder in lines for one in tickets(folder))


def most():  # not at import, since a hook imports this file and must outlive a broken policy file
    # kept TEAMWORK_TURN_LIMIT as a seam: a replay waits seconds on a turn past its limit
    return float(os.environ.get("TEAMWORK_TURN_LIMIT") or policy.TURN_SECONDS)


class Turn:
    """A turn at RESOURCE held by this process: `run` hands a command, given way to the person's own work, and its environment to a caller's function, which starts it with `close_fds=False`, and logs what it cost."""

    def __init__(self, resource, alone, limit, begin, asked):
        self.resource, self.limit, self.begin, self.asked, self.begun, self.since, self.cut = resource, limit, begin, asked, None, None, False
        self.clock = None  # its command's, which says at the end what time it had
        self.lost_time, self.holds = 0.0, [begin.hold]  # what the command was held up, and who is told it, such as a merge's own ticket
        self.nice, self.about = policy.TURN_NICE, {}  # `about`: what else the log keeps of its commands, such as the changes a check is for
        self.environment = {**os.environ, HELD: f"{ALONE if alone else SHARED} {folder_of(resource)}"} | ({PLACE: "1", "MACHINE_HELD": "1"} if resource == policy.WHOLE_MACHINE else {})

    def lost(self):
        """Whether the next in line passed this turn, be it in a command or idle between two."""
        return outlasted({"turn": self.begun, "clock": self.since, "limit": self.limit, "held": self.lost_time})

    def mark(self):
        self.begin()
        self.begun, self.since, self.lost_time = time.time(), time.monotonic(), 0.0

    def looked(self, clock):
        """Marks what CLOCK, the running command's, was held up, so the next in line passes no turn that only the machine kept from its end; whether the next passed this
        one already, as it does while this process is frozen, whose command must then end."""
        self.clock, passed = clock, self.lost()
        if not passed and clock.held + clock.waited - self.lost_time >= MARKS:
            self.lost_time = clock.held + clock.waited
            for hold in self.holds:
                hold(round(self.lost_time, 1))
        return passed

    def run(self, command, started):
        if self.lost():
            raise shell.NoAnswer(f"the turn at {self.resource} went to the next in line, since this process outlasted it; ask for it again")
        self.mark()
        began, used, load, stopped, gave, code, why = time.time(), cpu_seconds(), os.getloadavg()[0], False, False, None, None
        # the tree is read before the command, which may change the folder; of the folder and the arguments only a hash, which tells `test` from `lint` and keeps what is private
        about = {"tree": tree(), "args": hashed(os.getcwd(), *command)} | self.about
        try:
            self.cut = True  # until its command is seen to end
            with shell.stoppable():
                done = started(["nice", "-n", str(self.nice), *command], self.environment)
            self.cut = False
            code = done if isinstance(done, int) else getattr(done, "returncode", None)
            if code and isinstance(getattr(done, "stdout", None), str):  # a check whose caller kept its output: the lines that say why it failed
                why = "\n".join((done.stdout + (done.stderr or "")).strip().splitlines()[-WHY_LINES:])[-WHY_LETTERS:]
            return done
        except shell.NoAnswer as e:
            stopped, gave = True, bool(getattr(e, "gave_way", False))  # stopped for another's sake, which no limit did
            raise
        except SystemExit as e:  # a signal from outside ended it, as a caller's own limit does
            code = e.code
            raise
        finally:
            ran = time.time() - began
            log({"at": shell.stamp(), "resource": self.resource, "repository": repository(), "command": name_in(command), "waited": round(began - self.asked, 1),
                 "ran": round(ran, 1), "own": round(self.clock.own if self.clock else ran, 1), "cpu": round(cpu_seconds() - used, 1), "load": round(load, 1), "stopped": stopped, "exit": code, **({"gave": True} if gave else {}), **({"why": why} if why else {}), **about})
            self.asked = time.time()
            if not self.lost():
                self.mark()  # so the next does not pass it between two commands


def places_folder():
    """The line of the places, one for the account: a check gives its runners an empty home, and a judge its runs a Claude config of their own, yet all share the machine."""
    return pathlib.Path(os.environ.get("TEAMWORK_PLACES") or pathlib.Path(pwd.getpwuid(os.getuid()).pw_dir, ".claude", "teamwork", "places"))


def one_each():
    """Whether a turn at the whole machine runs now, beside which a session holds one place: it is read beside the places, since a judge's runs have another Claude config."""
    return any(one["turn"] and not outlasted(one) for one in tickets(places_folder().parent / FOLDER / policy.WHOLE_MACHINE))


def session():
    """The process id of the session above this process; None outside one, or where the system tells no process, which costs a run no place."""
    try:
        return agent.nearest()[0]
    except (OSError, shell.NoAnswer):
        return None


def admitted(path, line, alone):
    """Whether the ticket at PATH may run now, by the places' LINE, first come first: each before it that runs or may run takes a place, and with ALONE a session's second waits, keeping nobody behind it."""
    taken = sum(bool(one["turn"]) for one in line)
    holders = {one["session"] for one in line if one["turn"] and one.get("session")} if alone else set()
    for one in line:
        may = not one["turn"] and one.get("session") not in holders
        if one["path"] == path:
            return may and taken < policy.RUNNER_PLACES
        if may:
            taken += 1
            holders |= {one["session"]} if alone and one.get("session") else set()
    return True  # its file is gone, as with the folder, so nothing is left to wait in


@contextlib.contextmanager
def place(name, stopped=lambda: False, cut=None, limit=None, silent=False):
    """One of the `policy.RUNNER_PLACES` places over the machine for the run NAME, held inside, first come first served; yields the environment that spares what it starts a place of its own.
    While a turn at the whole machine runs, a session, its judges and other subagents with it, holds one place, so that none fills them all. CUT is as `ticket` takes it, and past LIMIT seconds the place is another's.
    A running whole check never stops it, since checks may follow each other for hours; the run gives way by its nice value instead.
    A run of the whole check, and one of the session that mends a fault of the base, waits for none; a wait ends early, with no place, once STOPPED.
    Its wait and its run go to the log as a turn's do, marked `place`, and `inside` where a turn holds it, whose own line counts those seconds of the run; not with SILENT, for a caller
    that logs the wait itself, nor for a run of the whole check, whose turn is logged."""
    if PLACE in os.environ:
        yield {PLACE: "1"}
        return
    os.setpriority(os.PRIO_PROCESS, 0, max(policy.RUNNER_NICE, os.getpriority(os.PRIO_PROCESS, 0)))
    folder, asked = places_folder(), time.time()
    with contextlib.ExitStack() as holding:
        try:
            start, path = holding.enter_context(ticket(folder, {"run": name, "pid": os.getpid(), "session": session(), "limit": limit}, cut))
        except OSError:  # a sandbox that may not write there: its run is worth more than its place
            start = path = None
        looks = 0
        while path and CHECK_RUNNER not in os.environ and not stopped():
            with store.alone(folder):  # so no two take the last place at once
                if admitted(path, line := [one for one in tickets(folder) if not (one.get("limit") and outlasted(one))], one_each()):
                    start()
                    break
            if looks % 10 == 0 and mends():  # asked again, since the mend may be named while its runs wait
                start()
                break
            if not looks:
                running = [one for one in line if one["turn"]]
                holders = ", ".join(f"{one['run']} (pid {one['pid']})" for one in running)
                print(f"{name} waits for one of the machine's {policy.RUNNER_PLACES} places for runs, one a session while a whole check runs, held by {holders or 'those just started'}; "
                      f"{sum(one['path'] < path and not one['turn'] for one in line)} wait before it", file=sys.stderr, flush=True)
            looks += 1
            time.sleep(0.5)
        else:
            if path and not stopped():
                start()  # let in without a wait, it still counts for those after it
        began, load = time.time(), os.getloadavg()[0]
        try:
            yield {PLACE: "1"}
        finally:
            if path and not silent and CHECK_RUNNER not in os.environ:
                with contextlib.suppress(OSError):  # as for the ticket: a sandbox that may not write there
                    log({"at": shell.stamp(), "resource": "place", "repository": repository(), "command": name, "waited": round(began - asked, 1), "ran": round(time.time() - began, 1),
                         "load": round(load, 1), "place": True, **({"inside": True} if HELD in os.environ else {})})


def mends():
    """Whether the session above this process named the open mend of a fault of the base, which every merge waits for."""
    import landing  # here, since it imports this module
    kept = landing.faults() if store.data_folder(landing.FAULTS) else {"mend": None}
    return bool(kept["mend"]) and kept["session"] is not None and kept["session"] == agent.nearest()[0]


def hashed(*words):
    """A short hash of WORDS, by which the log tells two commands or trees apart and keeps what neither says."""
    return hashlib.sha256("\0".join(map(str, words)).encode(errors="surrogateescape")).hexdigest()[:12]  # an argument may be no text


def tree():
    """What code this process's repository holds, so that two runs on the same code can be told: the head's sha, with a mark of what is not committed, which is what `git diff HEAD` prints
    and the name, size and time of each file git does not track, all from the repository's top; None outside a repository."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD", "--show-toplevel"], capture_output=True, text=True, errors="replace", timeout=GRACE)
        if head.returncode:
            return None
        sha, top = head.stdout.splitlines()
        changed, loose = (subprocess.run(["git", *argv], cwd=top, capture_output=True, text=True, errors="replace", timeout=GRACE) for argv in (("diff", "HEAD"), ("ls-files", "--others", "--exclude-standard", "-z")))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    marks = [changed.stdout]
    for path in filter(None, loose.stdout.split("\0")):
        with contextlib.suppress(OSError):
            marks.append(f"{path} {(found := os.stat(os.path.join(top, path))).st_size} {found.st_mtime_ns}")
    return sha + (f"+{hashed(*marks)}" if any(marks) else "")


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


def logged(since):
    """The lines `log` kept of turns and places that ended at or after SINCE, seconds since the epoch, of every repository; none where no turn was logged."""
    try:
        rows = [json.loads(line) for line in (machine_folder() / LOG).read_text().splitlines() if line.strip()]
    except OSError:
        return []
    return [row for row in rows if datetime.datetime.fromisoformat(row["at"].replace("Z", "+00:00")).timestamp() >= since]


@contextlib.contextmanager
def hold(resource, by, command, limit, alone=False, hint=""):
    """The `Turn` at RESOURCE of the session BY, held inside, once no turn asked before is under way there, nor one on the machine that bars it;
    the next passes it LIMIT seconds after its command began, as a frozen process's must be. HINT, of a way beside the turns, ends the line that tells its wait while no turn asked alone bars that way too."""
    fields = {"resource": resource, "by": by, "alone": alone, "limit": limit, "command": name_in(command), "pid": os.getpid()}
    asked = time.time()

    def say(ahead):
        lone = any(one["alone"] and not outlasted(one) for one in tickets(machine_folder() / MACHINE))
        print(f"turn at {resource} waits for {', '.join(map(name_of, ahead))}{'' if lone else hint}", file=sys.stderr, flush=True)
    turn = None

    def cut():
        return turn is not None and turn.cut
    with wait(folder_of(resource), fields, lambda one: not outlasted(one), say, cut) as begin, \
         wait(machine_folder() / MACHINE, fields, lambda one: (alone or one["alone"]) and not outlasted(one), say, cut) as begin_machine:
        def start():
            begin()
            begin_machine()
        start.hold = lambda seconds: (begin.hold(seconds), begin_machine.hold(seconds))
        turn = Turn(resource, alone, limit, start, asked)
        yield turn


@contextlib.contextmanager
def beside(resource, by, command, limit):
    """The `Turn` of a light COMMAND of the session BY, held inside: a place at the whole machine in place of its line, so that a turn there bars it only when that one asked to be alone.
    It asks for its place once none does, or those that wait would hold the places that a run in the lone turn needs."""
    fields = {"resource": resource, "by": by, "alone": False, "limit": limit, "command": name_in(command), "pid": os.getpid()}
    asked, turn = time.time(), None

    def cut():
        return turn is not None and turn.cut
    with wait(machine_folder() / MACHINE, fields, lambda one: one["alone"] and not outlasted(one),
              lambda ahead: print(f"a light command waits for {', '.join(map(name_of, ahead))}", file=sys.stderr, flush=True), cut) as begin, \
         place(name_in(command), cut=cut, limit=limit, silent=True) as spared:  # the turn's line holds this wait
        turn = Turn(resource, False, limit, begin, asked)
        turn.nice, turn.about = 0, {"light": True}  # `place` lowered this process already
        turn.environment = {**os.environ, **spared, HELD: turn.environment[HELD]}  # so a turn asked for inside cannot wait for this one
        yield turn


def run(resource, command, alone, light=False):
    """Runs COMMAND once the turn at RESOURCE is this session's, with the machine to itself when ALONE, or in a place beside that turn when LIGHT; its exit code."""
    if light and (alone or resource != policy.WHOLE_MACHINE):
        raise model.Refused(f"`--light` is for a command beside the turn at {policy.WHOLE_MACHINE}, so it goes with no other resource and not with `--alone`")
    folder = folder_of(resource)
    kept, _, held = os.environ.get(HELD, "").partition(" ")
    if held:  # a command waiting inside its own turn for another would let two of them wait on each other for ever
        if held != str(folder) or alone and kept != ALONE:
            raise model.Refused(f"this command runs in a turn at {pathlib.Path(held).name}, so it can take no other: end that turn first, or ask for both under one name")
        with shell.stoppable():
            return start(["nice", "-n", "0", *command], callers(os.environ))  # lowered already, and `nice` gives its codes here too
    hint = "; one that keeps at most two cores busy and is no timing goes beside it by `--light`" if resource == policy.WHOLE_MACHINE and not alone else ""
    try:
        with beside(resource, agent.writer().name, command, most() + GRACE) if light else hold(resource, agent.writer().name, command, most() + GRACE, alone, hint) as turn:
            return turn.run(command, lambda argv, environment: start(argv, callers(environment), most(), turn.looked))
    except shell.NoAnswer as e:
        print(e, file=sys.stderr, flush=True)
        return STOPPED


def callers(environment):
    """ENVIRONMENT as the caller had it: uv runs this script in an environment of its own, whose Python a command would else find first."""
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


def start(command, environment, limit=float("inf"), looked=lambda clock: None):
    """COMMAND's exit code, 128 and the signal's number when one ended it, a NoAnswer once it had LIMIT seconds of its own; LOOKED is told its clock."""
    with subprocess.Popen(command, env=environment, close_fds=False) as process:  # it keeps the turn's place by the inherited lock
        try:
            own_time.finish(process, limit, waiting=waits, looked=looked)
            code = process.returncode
        except own_time.Spent as e:
            shell.stop_all(process)
            raise shell.NoAnswer(f"the turn's limit of {limit:g} seconds passed, so its command was stopped: {e.clock.told()}") from e
    return code if code >= 0 else 128 - code
