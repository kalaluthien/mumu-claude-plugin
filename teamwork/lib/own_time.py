"""The time a run had, which every limit on a run counts: the wall time, less what the machine kept its processes ready with no core, less its wait for a turn or a place, less the time all of it stood suspended.
So a limit follows the load through the whole run: work that is only held up is not cut, and one that sleeps, polls or computes for ever is ended within its limit of this time.
Where the system does not tell how long a process was ready, the clock counts the wall."""
import contextlib
import ctypes
import dataclasses
import subprocess
import sys
import time

LOOK = 0.2  # seconds between two looks, since a process that begins and ends between them is not seen
WAITS = 5  # looks between two readings of the lines of turns and places, each of which opens files
GAP = 5.0  # the most one look counts, since a longer one says that the watcher itself was held up or suspended
SUSPENDED = 4  # relies on macOS: SSTOP of <sys/proc.h>


class Usage(ctypes.Structure):  # relies on macOS: rusage_info_v4 of <sys/resource.h>
    _fields_ = [("uuid", ctypes.c_uint8 * 16), ("user", ctypes.c_uint64), ("system", ctypes.c_uint64), ("idle", ctypes.c_uint64 * 5), ("footprint", ctypes.c_uint64), ("between", ctypes.c_uint64 * 26), ("runnable", ctypes.c_uint64)]


class Timebase(ctypes.Structure):
    _fields_ = [("numerator", ctypes.c_uint32), ("denominator", ctypes.c_uint32)]


class Task(ctypes.Structure):  # relies on macOS: proc_taskinfo of <sys/proc_info.h>, of which only the threads that run or want a core are read
    _fields_ = [("times", ctypes.c_uint64 * 6), ("counts", ctypes.c_int32 * 10), ("running", ctypes.c_int32), ("priority", ctypes.c_int32)]


class Process(ctypes.Structure):  # relies on macOS: proc_bsdinfo of <sys/proc_info.h>, of which only the state is read
    _fields_ = [("flags", ctypes.c_uint32), ("status", ctypes.c_uint32), ("rest", ctypes.c_uint8 * 128)]


if sys.platform == "darwin":
    system = ctypes.CDLL(None)
    base = Timebase()
    system.mach_timebase_info(ctypes.byref(base))
    TICK = base.numerator / base.denominator / 1e9


@dataclasses.dataclass(frozen=True)
class Reading:
    """What the system tells of one process since it began: the seconds it was `ready`, on a core or not, the seconds it `ran` on one, whether it is `suspended` now, how many of its threads `want` a core now, whether or not they have one, and the bytes of `memory` it holds, the compressed part included, as `top` counts them."""
    ready: float
    ran: float
    suspended: bool = False
    want: int = 0
    memory: int = 0


def reading(pid):
    """The `Reading` of PID, None when it is gone, ended and not yet reaped, or not this user's."""
    used, process, task = Usage(), Process(), Task()
    if system.proc_pid_rusage(pid, 4, ctypes.byref(used)):
        return None
    if not system.proc_pidinfo(pid, 3, ctypes.c_uint64(0), ctypes.byref(process), ctypes.sizeof(process)):  # an ended one has none
        return None
    system.proc_pidinfo(pid, 4, ctypes.c_uint64(0), ctypes.byref(task), ctypes.sizeof(task))
    return Reading(used.runnable * TICK, (used.user + used.system) * TICK, process.status == SUSPENDED, task.running, used.footprint)


def tree(pid):
    """The `Reading` of PID and of each process below it, by process id."""
    found, new, buffer = {}, [pid], (ctypes.c_int * 4096)()
    if sys.platform != "darwin":
        return found
    while new:
        each = new.pop()
        if each not in found and (told := reading(each)):
            found[each] = told
            new += buffer[:max(0, system.proc_listchildpids(each, buffer, ctypes.sizeof(buffer)))]
    return found


def group(leader):
    """The `Reading` of each process in the group of LEADER, by process id, so also of one whose starter ended, which `tree` finds no more."""
    buffer = (ctypes.c_int * 4096)()
    pids = buffer[:max(0, system.proc_listpgrppids(leader, buffer, ctypes.sizeof(buffer)))] if sys.platform == "darwin" else []
    return {pid: told for pid in pids if (told := reading(pid))}


class Clock:
    """The time a tree of processes had since the first look: `own`, beside the `wall`, what it was `held` up and what it `waited` in a line. WAITING tells of a set of process ids whether one waits there."""

    def __init__(self, pid, waiting=lambda pids: False):
        self.pid, self.waiting, self.looks, self.waits = pid, waiting, 0, False
        self.own = self.wall = self.held = self.waited = 0.0
        self.ahead, self.missed = {}, 0.0  # seconds a process waited, counted before the system told of them, by process id; and those counted as own that a later word may still claim
        self.seen, self.at = tree(pid), time.monotonic()

    def look(self):
        now, found = time.monotonic(), tree(self.pid)
        span, self.at = now - self.at, now
        if self.looks % WAITS == 0:
            self.waits = self.waiting(found.keys())
        self.count(found, span)

    def count(self, found, span):
        """Counts SPAN seconds, at whose end the tree gave the readings FOUND."""
        self.looks += 1
        self.wall += span
        counted = min(span, GAP)
        lost = counted if self.waits else self.lost(found, counted)
        if self.waits:
            self.waited += lost
        else:
            self.held += lost + span - counted
        self.own += counted - lost
        self.seen = found

    def lost(self, found, span):
        """The seconds in which the tree was held up, by its readings FOUND, SPAN after those seen last: all of SPAN while each process of it is suspended, else the share of its processes' ready time in which none ran.
        macOS may tell of a wait for a core only once it is over, which takes seconds for a process that all others go before. So one that wanted a core at both looks and of which nothing was told between them waited all of SPAN, and what is told later is first set against that.
        What an earlier look counted as own beside a wait told in part is given back once told, so the answer may pass SPAN."""
        if found and all(one.suspended for one in found.values()):  # one that stops alone never goes on by itself, so a run that waits for it hangs
            return span
        ready = ran = short = late = 0.0
        for pid, one in found.items():
            last = self.seen.get(pid, Reading(0.0, 0.0))  # one not seen before began since
            told = max(0.0, one.ready - last.ready)
            paid = min(self.ahead.get(pid, 0.0), told)
            since = told - paid
            self.ahead[pid] = self.ahead.get(pid, 0.0) - paid
            if last.want and one.want:  # one look alone may meet a process that polls just as it wakes
                if not told:
                    since = span
                    self.ahead[pid] += span
                short = max(short, span - since)
            if last.want:  # a wait told late had begun by the last look; threads that are ready together are each told of, which is not late
                late = max(late, since - span * max(last.want, one.want))
            ready += since
            ran += max(0.0, one.ran - last.ran)
        claimed = min(self.missed, late)
        lost = min(span + claimed, ready) * max(0.0, 1 - ran / ready) if ready else 0.0
        self.missed += min(short, max(0.0, span - lost)) - claimed
        return lost

    def end(self):
        """Counts what passed since the last look at a run that ended."""
        self.waits = False
        self.count({}, time.monotonic() - self.at)

    def told(self):
        return f"it had {self.own:.0f} s of its own in {self.wall:.0f} s, was held up {self.held:.0f} s and waited in line {self.waited:.0f} s"


class Spent(subprocess.TimeoutExpired):
    """A run that had all the time its limit gives."""

    def __init__(self, command, limit, clock):
        super().__init__(command, limit)
        self.clock = clock

    def __str__(self):
        return f"{super().__str__()} of its own time: {self.clock.told()}"


def finish(process, limit, sent=None, waiting=lambda pids: False, looked=lambda clock: None):
    """What `communicate` of PROCESS gives, SENT being its input; a `Spent` once it had LIMIT seconds of its own, which leaves it running. LOOKED is told the clock at each look and at the end, and ends a run that goes on too by answering true."""
    clock, given = Clock(process.pid, waiting), {"input": sent}
    while True:
        with contextlib.suppress(subprocess.TimeoutExpired):
            said = process.communicate(**given, timeout=LOOK)
            clock.end()
            looked(clock)
            return said
        given = {}  # a second call may give no input
        clock.look()
        if looked(clock) or clock.own >= limit:
            raise Spent(process.args, limit, clock)
