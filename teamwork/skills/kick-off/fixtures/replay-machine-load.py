#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay what a manager is told of a short machine and how a sweep gives way to its load, on readings written as the real ones are, and print `ok <case>` or `fail <case>: <what it saw>` per case,
then `PASS machine load` or `FAIL machine load`; exit 1 on any failure:
- `calm`: a machine that is short of nothing gives no line, at the last value below each limit too;
- `first`: one short of the processor gives two lines: what is short, for how long, and the state of the rest; then who uses most, in shares, with its task, its memory and how that grew;
- `once`: the same want gives none more, nor one that falls and comes back within the calm time; one that comes back after it does (`again`), and so does one twice as great (`worse`) or in another part (`other`);
- `lasting`: a part that stays short keeps no other from being told anew, and each has its own time; a `hole` in the readings ends both;
- `leap`: a memory or a count of processes that is short in one reading alone gives no line;
- `listless`: a reading whose list of programs did not come takes the names of the one before;
- `largest`: the program that holds most memory stands in the second line, however little of the processor it takes;
- `busy`: a program held a core since the first of the readings that all say so;
- `memory`, `system-program`, `disk`, `disk-falls`, `processes`, `battery`: each gives a line of its own, and names who uses most of just that, for the disk the largest folders; a full charge with the power off does not, yet stands in a line given for another want;
- `shares`: a small and a large machine at the same shares of their cores, memory and disk are short of the same parts in the same degree, and told so in the same shares (`same`), neither just short of a limit (`near`);
  a reading kept from before one told the memory of the machine is still read (`older`), and the counts of runs at once follow the cores, 4 and 2 on 10 (`counts`);
- `bars`: both lines of the alert read as the owner chose them, letter by letter, and so do what grows and what shrinks an hour (`rates`), there and in the lines of `use-session.py machine`, which leave out what a machine does not tell (`untold`);
- `users`: of a real shape of `ps -E`, each program goes to the session that started it, with what it does and on which task, one whose session ended is marked, a system program stands alone, a session
  without `--name` has the one Claude Code keeps, and no argument is kept;
- `read`: a reading of this very machine holds the load, the disk, the processes and this case's own program;
- `private`: nor is anything of the environment of a real program;
- `numbers`: a reading takes each number from what `top`, `ps`, `sysctl` and `pmset` print, and counts only this user's processes against the limit on one user's;
- `whose`: a program gets its session's team, and the task its command names, else the one its session works on;
- `renew`: a reading younger than its time is used again, an older one is followed by a new one, and one a day old goes;
- `teams`: a reading one team takes knows the tasks of the others, as each manager last told them;
- `folders`: `measure` keeps the size of a checkout, its records and its largest folders, names a build by its `tree` file or its tag and a scratch folder by its session, reads a folder below another with it,
  and reads no other folder of the home;
- `measured-once`: two heartbeats never measure at once, nor one right after the other;
- `at-hand`: a worker of one open task that waits on nothing works on it, one of two such tasks on neither;
- `heartbeat`: a manager's real heartbeat prints the two lines once over several polls, and once more when it is worse;
- `renewed`: a heartbeat that starts itself anew on a change of its code tells no second time what it told;
- `taken`, `sized`: a real heartbeat takes a reading that knows a program's team and task, and has the folders measured;
- `details`: `use-session.py machine` prints the state, each program, each turn and each folder, and says so when none was read;
- `pace`: a sweep starts with two at once, or one under a high load, takes one more at each look under a low one up to its most, one fewer under a high one down to one, and no two checks share a clone;
- `filling`: a check whose child takes memory without end is ended with that child at the bound, its row says fail and why, and the next row runs; one that holds less than the bound passes (`below`), as does one that maps a file larger than it, which costs no memory of its own (`mapped`);
  one whose starter ended and one in a session of its own are counted and ended too (`left-behind`, `apart`), the second at the time limit too (`slow-apart`), and two that hold more than it only together are ended (`together`),
  and in a sweep the hunk whose revert fills the memory is needed, with a line that says why, and the sweep goes on (`filled-sweep`);
- `paced-sweep`: a real sweep runs three checks at once under a low load and one under a high one.

usage: replay-machine-load.py [--case <name>]"""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import machine  # noqa: E402
import policy  # noqa: E402
import replay_probe  # noqa: E402
import turns  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
START = 1_800_000_000.0
CHECK = {"what": "whole check", "who": "a-worker", "task": "12", "team": "w-manager", "left": False, "cpu": 6.0, "memory": 3.0, "count": 40}
BUILD = {"what": "Rust build", "who": "b-worker", "task": "", "team": "w-manager", "left": False, "cpu": 3.0, "memory": 1.0, "count": 9}
SYSTEM = {"what": "fseventsd", "who": "", "task": "", "team": "", "left": False, "cpu": 1.0, "memory": 5.0, "count": 1}


def reading(minute=0, load=10.0, **more):
    """A reading MINUTE minutes after START, short of nothing but what LOAD and MORE say."""
    return {"at": START + 60 * minute, "load": [load, load, load], "cores": 10, "memory": 16.0, "system": 12.0, "pressure": 1, "free": 70, "swap": [0.0, 0.0], "disk": [150.0, 460.0], "battery": [100, False],
            "processes": [900, 2666], "busy": 10.0, "users": [CHECK, BUILD, SYSTEM], "teams": {"w-manager": 9.0}, **more}


FOLDERS = {"at": START, "folders": [{"path": "/x/builds", "size": 40 << 20, "largest": [{"path": "/x/builds/one", "size": 20 << 20, "note": "a build"}, {"path": "/x/builds/two", "size": 9 << 20, "note": ""}]}]}


def alerts(cases):
    def told(*kept):
        """What a manager is told at each of the readings KEPT, one after another."""
        memory = machine.Told()
        return [machine.alert(list(kept[:at + 1]), memory, FOLDERS) for at in range(len(kept))]
    near = reading(load=39.9, disk=[32.3, 460.0], battery=[31, True], processes=[2132, 2666], users=[CHECK, {**SYSTEM, "memory": 7.9}])
    plugged = reading(battery=[20, False], users=[{**CHECK, "memory": 9.0}])  # a session may hold much, a system program may not
    still = told(reading(), {**near, "at": START + 60}, {**near, "at": START + 120}, {**plugged, "at": START + 180}, {**plugged, "at": START + 240}, {**reading(5), "load": [99.0, 39.0, 20.0]})
    cases.step("calm", still == [None] * 6, still)
    grown = {**SYSTEM, "memory": 6.0}
    said = told(reading(0), reading(50, 98.0), reading(60, 98.0, users=[CHECK, BUILD, grown]))
    cases.step("first", said[0] is None and said[2] is None and said[1] == "machine short of CPU: CPU 980% of 10 cores | memory normal | disk 33% free (150 GB)\n"
               "  whole check (a-worker, #12) 60%, memory 19% (3 GB) | Rust build (b-worker) 30% | fseventsd 10%, memory 31% (5 GB)", said)
    late = machine.alert([reading(0), reading(50, 98.0), reading(60, 98.0, users=[CHECK, BUILD, grown])], machine.Told(), FOLDERS)
    cases.step("first", late.startswith("machine short of CPU for 10 minutes: ") and late.endswith("fseventsd 10%, memory 38% (6 GB), +6.2% (1.0 GB) an hour"), late)
    said = told(reading(0, 50.0), reading(2, 50.0), reading(10), reading(20, 45.0))
    cases.step("once", said[0] and said[1:] == [None] * 3, said)
    said = told(reading(0, 50.0), reading(20), reading(31), reading(40, 50.0))
    cases.step("again", said[0] and said[3] and said[1:3] == [None] * 2, said)
    said = told(reading(0, 50.0), reading(2, 79.0), reading(4, 81.0), reading(6, 50.0), reading(8, 90.0))
    cases.step("worse", said[2] and said[1] is said[3] is said[4] is None, said)
    said = told(reading(0, 81.0), reading(2, 50.0, pressure=2), reading(4, 50.0, pressure=2), reading(6, 81.0, pressure=2))
    cases.step("worse", said[0] and said[2] and said[1] is said[3] is None, said)
    low = {"disk": [20.0, 460.0]}
    said = told(reading(0, 50.0, **low), reading(10, **low), reading(25, **low), reading(35, 50.0, **low), reading(37, 50.0, **low))
    cases.step("lasting", said[0] and said[1] is said[2] is said[4] is None and said[3] and said[3].startswith("machine short of CPU and disk for 35 minutes: "), said)
    said = told(reading(0, 50.0), reading(480, 50.0))
    cases.step("hole", said[1] and said[1].startswith("machine short of CPU: "), said)
    said = told(reading(0, 50.0, users=[CHECK, BUILD, {**BUILD, "who": "c-worker"}, {**SYSTEM, "cpu": 0.1, "memory": 7.0}]))
    listless = told(reading(0), reading(2, 50.0, users=[]))[1], told(reading(0, 50.0, users=[]))[0]
    cases.step("listless", "whole check (a-worker, #12) 60%" in listless[0] and listless[1].endswith("no list of programs came in time"), listless)
    cases.step("largest", said[0].endswith("whole check (a-worker, #12) 60%, memory 19% (3 GB) | Rust build (b-worker) 30% | fseventsd 1%, memory 44% (7 GB)"), said)
    said = told(reading(0, 50.0), reading(2, 50.0, pressure=2), reading(4, 50.0, pressure=2))
    cases.step("other", said[1] is None and said[2] and said[2].startswith("machine short of CPU for 4 minutes and memory for 2 minutes: "), said)
    leaps = told(reading(0), reading(2, pressure=4), reading(4), reading(6, processes=[2200, 2666]), reading(8), reading(10, users=[{**SYSTEM, "memory": 30.0}]), reading(12))
    cases.step("leap", leaps == [None] * 7, leaps)
    other = reading(5, users=[{**CHECK, "cpu": 0.9}, BUILD])
    found = [machine.busy_minutes(user, reading(9), [reading(0), other, reading(7)]) for user in (CHECK, BUILD, {**SYSTEM, "cpu": 0.5})]
    cases.step("busy", found == [2, 9, 0], found)
    small = {**SYSTEM, "what": "mds", "cpu": 9.0, "memory": 0.1}
    single = {"memory": ({"pressure": 4, "swap": [16.2, 17.0], "users": [small, {**small, "what": "mdworker"}, {**small, "what": "corespotlightd"}, SYSTEM, CHECK]}, "memory critical, swap 101% (16 GB)", "  fseventsd 10%, memory 31% (5 GB) | whole check"),
              "system-program": ({"users": [CHECK, {**SYSTEM, "memory": 28.0}]}, "disk 33% free (150 GB)\n", "  fseventsd 10%, memory 175% (28 GB)"),
              "disk": ({"disk": [29.0, 460.0]}, "disk 6% free (29 GB)", "  disk 4% (20 GB) in /x/builds/one, a build | disk 2% (9 GB) in /x/builds/two"),
              "processes": ({"processes": [2200, 2666], "users": [BUILD, {**small, "count": 700}, SYSTEM]}, "processes 83% of 2666", "  mds 90%, processes 26% (700)"), "battery": ({"battery": [28, True]}, "battery 28%, unplugged", "  whole check (a-worker, #12) 60%")}
    for name, (more, words, who) in single.items():
        said = told(reading(), reading(2, **more), reading(4, **more))
        line = next(filter(None, said), "")
        cases.step(name, len(list(filter(None, said))) == 1 and line.startswith(f"machine short of {name.replace('system-program', 'memory')}") and words in line and line.split("\n")[1].startswith(who), said)
    both = told(reading(0, 50.0, disk=[20.0, 460.0]))[0]
    cases.step("disk", both.endswith("fseventsd 10%, memory 31% (5 GB) | disk 4% (20 GB) in /x/builds/one, a build"), both)
    said = told(reading(0, disk=[190.0, 460.0]), reading(60, disk=[100.0, 460.0]))
    cases.step("disk-falls", said[1] and "disk 22% free (100 GB), -19.6% (90.0 GB) an hour" in said[1], said)
    said = told(reading(0, battery=[90, True]), reading(2, 50.0, battery=[90, True]))
    cases.step("battery", said[0] is None and said[1] and "battery 90%, unplugged" in said[1], said)


def shares(cases, folder):
    def sized(cores, gigabytes, room, most, **share):
        """The reading of a machine of that size, short of nothing but what SHARE says in percent."""
        of = {"load": 100, "held": 30, "disk": 33, "processes": 40, "swap": 0, **share}
        return reading(load=cores * of["load"] / 100, cores=cores, memory=gigabytes, swap=[gigabytes * of["swap"] / 100, gigabytes * 2], disk=[room * of["disk"] / 100, room], processes=[round(most * of["processes"] / 100), most],
                       busy=float(cores), users=[{**CHECK, "cpu": cores * 0.6, "memory": gigabytes * 0.2}, {**SYSTEM, "cpu": cores * 0.4, "memory": gigabytes * of["held"] / 100}])
    machines = (2, 4.0, 100.0, 1000), (10, 16.0, 460.0, 2666), (128, 1024.0, 16000.0, 40000)
    short = {"load": {"load": 401}, "memory": {"held": 51}, "disk": {"disk": 6.9}, "processes": {"processes": 81}, "worse": {"load": 810, "held": 101, "disk": 3.4, "processes": 90, "swap": 95}}
    found = {name: [machine.wants(sized(*size, **share)) for size in machines] for name, share in short.items()}
    calm = [machine.wants(sized(*size, load=399, held=49, disk=7.1, processes=79)) for size in machines]
    none = dict.fromkeys(("load", "memory", "disk", "processes", "battery"), 0)
    cases.step("near", calm == [none] * 3, calm)
    cases.step("same", all(found[part] == [{**none, part: 1}] * 3 for part in none if part != "battery") and found["worse"] == [{"load": 2, "memory": 2, "disk": 2, "processes": 1, "battery": 0}] * 3, found)
    told = [machine.alert([sized(*size, **short["worse"])] * 2, machine.Told(), {"folders": []}) for size in machines]
    parts = ("CPU 810% of ", "swap 95% (", "disk 3% free (", "processes 90% of ", "whole check (a-worker, #12) 60%, memory 20% (", "fseventsd 40%, memory 101% (")
    cases.step("same", all(text and text.count("\n") == 1 and all(part in text for part in parts) for text in told), told)
    # 0.1 and 0.3 percent of the disk an hour, on the large one more gigabytes than on the small one
    falls = [[" an hour" in machine.state(reading(60, disk=[room / 2 - room * share / 100, room]), [reading(0, disk=[room / 2, room])]) for share in (0.1, 0.3)] for room in (460.0, 16000.0)]
    cases.step("same", falls == [[False, True]] * 2, falls)
    turns.machine_folder = lambda: folder
    (folder / machine.READINGS).write_text(json.dumps({key: value for key, value in reading().items() if key != "memory"}) + "\n")
    kept = machine.readings()
    cases.step("older", kept[0]["memory"] == round(machine.memory(), 1) and machine.wants(kept[0])["load"] == 0, kept)
    counts = "import os; os.sysconf = lambda _: {}; import policy; print(policy.RUNNER_PLACES, policy.PACE['start'])"
    said = [subprocess.run([sys.executable, "-c", counts.format(cores)], cwd=ROOT / "lib", capture_output=True, text=True).stdout for cores in (2, 10, 64)]
    cases.step("counts", said == ["2 1\n", "4 2\n", "25 12\n"], said)


def bars(cases, folder):
    check, session = {**CHECK, "who": "own-limits-worker", "task": "", "cpu": 7.6, "memory": 4.0}, {**CHECK, "what": "session", "who": "new-paperwork-worker", "task": "", "cpu": 0.4, "memory": 1.0}
    one = reading(load=14.0, swap=[1.0, 2.0], disk=[139.0, 460.0], users=[check, session])
    line, second = "CPU 140% of 10 cores | memory normal, swap 6% (1 GB) | disk 30% free (139 GB)", "whole check (own-limits-worker) 76%, memory 25% (4 GB) | session (new-paperwork-worker) 4%"
    said = machine.state(one, []), machine.alert([{**one, "load": [44.0, 44.0, 44.0]}], machine.Told(), FOLDERS)
    cases.step("bars", said == (line, f"machine short of CPU: {line.replace('140', '440')}\n  {second}"), said)
    build = {**BUILD, "cpu": 0.5}
    before = reading(0, load=5.0, disk=[143.0, 460.0], users=[{**check, "memory": 6.0}, {**build, "memory": 2.0}])
    after = reading(60, load=44.0, disk=[139.0, 460.0], users=[{**check, "memory": 4.0}, {**build, "memory": 4.0}, session], battery=None, system=None, free=None, processes=[900, None], busy=8.5)
    line = "CPU 440% of 10 cores | memory normal | disk 30% free (139 GB), -0.9% (4.0 GB) an hour"
    said = machine.alert([before, after], machine.Told(), FOLDERS)
    cases.step("rates", said == f"machine short of CPU: {line}\n  whole check (own-limits-worker) 89%, memory 25% (4 GB), -12.5% (2.0 GB) an hour | Rust build (b-worker) 6%, memory 25% (4 GB), +12.5% (2.0 GB) an hour | session (new-paperwork-worker) 5%", said)
    turns.machine_folder = lambda: folder
    (folder / machine.READINGS).write_text("".join(json.dumps(each) + "\n" for each in (before, after)))
    told = machine.details(after["at"])
    cases.step("untold", told[:2] == [f"machine 0 minutes ago: {line}", "last hour: CPU 50% to 440% | processes 900"], told)
    cases.step("rates", "- whole check (own-limits-worker): CPU 76%, memory 25% (4.0 GB), -12.5% (2.0 GB) an hour, a core or more for 60 minutes" in told and "- Rust build (b-worker): CPU 5%, memory 25% (4.0 GB), +12.5% (2.0 GB) an hour" in told, told)


def users(cases, folder):
    gone = 999999
    listing = "\n".join((
        "    1     0   0.5 /sbin/launchd", "  300     1  40.0 /System/Library/fseventsd", "  301     1   1.0 /Applications/Some App.app/Contents/Some App --type=renderer hush",
        "  400     1   2.0 /usr/local/bin/claude --name a-worker --model opus", "  410   400   0.0 /bin/zsh -c run",
        "  411   410   5.0 uv run --script /x/run-criteria.py --repository /y sweep --ref main 12", "  412   411 100.0 /z/bin/rustc --edition 2024",
        "  414   410   3.0 /stand-in/claude --name probe-worker", "  415   414   4.0 sleep 60", "  420     1   6.0 /usr/local/bin/claude --resume",
        "  413   400  50.0 cargo test", "  500     1  30.0 cargo build", "  600     1  20.0 python3 /x/serve.py hush", "  601     1  10.0 /x/deploy hush")) + "\n"
    (folder / "sessions").mkdir()
    (folder / "sessions/420.json").write_text('{"name": "b-worker"}')
    was, os.environ["CLAUDE_CONFIG_DIR"] = os.environ.get("CLAUDE_CONFIG_DIR"), str(folder)
    try:
        rows = machine.users(listing, {500: 400, 415: 414, 600: gone}, {300: ("fseventsd", 28.0), 301: ("Some App", 0.0), 412: ("rustc", 1.5), 600: ("python3.14", 0.0), 411: ("uv", 0.5)})
    finally:
        os.environ.pop("CLAUDE_CONFIG_DIR") if was is None else os.environ.update(CLAUDE_CONFIG_DIR=was)
    found = {(one["what"], one["who"], one["task"], one["left"]): (one["cpu"], one["memory"], one["count"]) for one in rows}
    cases.step("users", found.get(("sweep", "a-worker", "12", False)) == (1.05, 2.0, 2) and found.get(("Rust build", "a-worker", "", False)) == (0.8, 0.0, 2) and found.get(("fseventsd", "", "", False)) == (0.4, 28.0, 1)
               and found.get(("Some App", "", "", False)) == (0.01, 0.0, 1) and found.get(("session", "a-worker", "", False)) == (0.09, 0.0, 4) and "probe-worker" not in str(found) and found.get(("serve.py", "", "", True)) == (0.2, 0.0, 1)
               and found.get(("deploy", "", "", False)) == (0.1, 0.0, 1) and ("session", "b-worker", "", False) in found and "hush" not in str(found), found)


def kept(cases, folder):
    turns.machine_folder = lambda: folder / "kept"
    private = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(100)", "hush"], env={"//x/:_authToken": "/a/hush", "CLAUDE_PID": "999999"})
    grouped, listings = machine.users, []
    machine.users = lambda listing, *more: listings.append(listing) or grouped(listing, *more)
    try:
        one = machine.read(time.time(), {}, {})
    finally:
        machine.users = grouped
        private.kill()
        private.wait()
    cases.step("read", one["load"][1] > 0 and one["cores"] == machine.cores() and one["disk"][0] > 0 and one["processes"][0] > 10 and one["users"] and all(set(user) == set(CHECK) for user in one["users"]) and set(one) == set(reading()), one)
    own = next(line for line in listings[0].splitlines() if line.split()[0] == str(private.pid))
    cases.step("private", any(user["left"] for user in one["users"]) and "hush" not in str(one) and own.endswith(" hush"), (own, [user for user in one["users"] if user["left"]]))
    printed = {"top": "Load Avg: 1, 2, 3\nCPU usage: 50.39% user, 41.5% sys, 8.11% idle\n\nPID    MEM    COMMAND\n301    28G+   fseventsd\n300    512M   Some App\n", "pmset": "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t28%; discharging; 1:02 remaining\n",
               "vm.swapusage": "total = 17408.00M  used = 16588.80M  free = 819.20M  (encrypted)\n", "kern.memorystatus_vm_pressure_level": "2\n", "kern.memorystatus_level": "9\n", "kern.maxprocperuid": "2666\n",
               "-U": "300\n301\n302\n", "-ww": "  1 0 0.0 /sbin/launchd\n300 1 50.0 /Applications/Some App.app/Some App\n301 1 150.0 /System/fseventsd\n302 1 0.0 /x/idle\n"}
    machine.said, was = lambda *command: next((text for word, text in printed.items() if word in command and "-E" not in command), ""), machine.said
    told = machine.read(time.time(), {}, {})
    machine.said = was
    cases.step("numbers", {key: told[key] for key in ("system", "pressure", "free", "swap", "battery", "processes", "busy")} == {"system": 41.5, "pressure": 2, "free": 9, "swap": [16.2, 17.0], "battery": [28, True], "processes": [3, 2666], "busy": 2.0}
               and [(user["what"], user["cpu"], user["memory"]) for user in told["users"]][:2] == [("fseventsd", 1.5, 28.0), ("Some App", 0.5, 0.5)], told)
    machine.users, was = lambda *_: [{"what": what, "who": who, "task": task, "left": False, "cpu": 1.0, "memory": 0.0, "count": 1} for what, who, task in (("sweep", "a-worker", "12"), ("whole check", "a-worker", ""), ("mds", "", ""))], machine.users
    whose = machine.read(time.time(), {"a-worker": "w-manager"}, {"a-worker": 7})
    machine.users = was
    cases.step("whose", [(user["what"], user["team"], user["task"]) for user in whose["users"]] == [("sweep", "w-manager", "12"), ("whole check", "w-manager", "7"), ("mds", "", "")] and whose["teams"] == {"w-manager": 2.0}, whose)
    now, every = time.time(), policy.MACHINE["every"]
    machine.replace(machine.READINGS, "".join(json.dumps({**reading(), "at": now - age}) + "\n" for age in (90000, 4000, every - 30)))
    young, old = machine.renew(now, "w-manager", {}, {}), machine.renew(now + 31, "w-manager", {}, {})
    cases.step("renew", len(young) == 3 and [round(now + 31 - each["at"]) for each in old] == [4031, every + 1, 0] and machine.readings() == old, (young, old))
    teams = {"a-worker": "w-manager", "c-worker": "z-manager"}
    said = [machine.tasks_of(teams, *each) for each in (("w-manager", {"a-worker": 7}), ("z-manager", {"c-worker": 9}), ("w-manager", {"a-worker": 8}), ("z-manager", {}))]
    cases.step("teams", said == [{"a-worker": 7}, {"a-worker": 7, "c-worker": 9}, {"a-worker": 8, "c-worker": 9}, {"a-worker": 8}], said)
    checkout, home = folder / "checkout", folder / "home"
    for path, size in ((checkout / ".git/teamwork/store/a", 300), (checkout / ".claude/worktrees/one/target/b", 3000), (checkout / ".claude/worktrees/two/build/c", 2000), (checkout / "target/f", 4000),
                       (home / ".cache/d", 100), (home / ".cargo/g", 100), (home / "Private/e", 9000), (folder / "sessions/s/111/scratchpad/h", 900), (folder / "sessions/-x/222/i", 800)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(os.urandom(size * 1024))
    (checkout / ".claude/worktrees/one/target" / machine.CACHE_TAG).touch()
    (checkout / "target" / machine.CACHE_TAG).touch()
    for path, text in ((home / ".claude/sessions/1.json", json.dumps({"pid": os.getpid(), "sessionId": "abc", "name": "a-worker"})), (home / ".claude/projects/x/abc.jsonl", "Scratchpad directory: /x/s/111/scratchpad")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (checkout / ".claude/worktrees/one/.git/teamwork").mkdir(parents=True)
    (checkout / ".claude/worktrees/two/build/tree").write_text("/the/two/tree\n")
    was = {name: os.environ.get(name) for name in ("HOME", "CLAUDE_CONFIG_DIR")}
    os.environ.update(HOME=str(home), CLAUDE_CONFIG_DIR=str(home / ".claude"))
    machine.tempfile.tempdir, machine.sessions_folder = str(home / ".cache"), lambda: str(folder / "sessions")  # the machine's own may be large
    checkouts, real = [checkout, checkout / ".claude/worktrees/one"], os.path.realpath
    try:
        held = machine.progress.locked(turns.machine_folder() / machine.MEASURED)
        machine.measure_alone(checkouts)
        beside = machine.sizes()["folders"]
        os.close(held)
        machine.measure_alone(checkouts)
        first = machine.sizes()
        machine.measure_alone(checkouts)
        again = machine.sizes()
    finally:
        for name, value in was.items():
            os.environ.pop(name) if value is None else os.environ.update({name: value})
        machine.tempfile.tempdir = None
    found = {each["path"]: [(each["path"], each["note"]) for each in each["largest"]] for each in first["folders"]}
    at = lambda *parts: real(folder.joinpath(*parts))
    cases.step("folders", found.get(at("checkout")) == [(at("checkout/.claude/worktrees"), ""), (at("checkout/target"), "a build"), (at("checkout/.claude/worktrees/one/target"), "a build"), (at("checkout/.git/teamwork"), "")]
               and dict(found.get(at("sessions"), ())).get(at("sessions/s/111/scratchpad")) == "of a-worker" and dict(found.get(at("sessions"), ())).get(at("sessions/-x/222")) == "its session ended"
               and at("home/.cargo") in found and "Private" not in str(found) and at("checkout/.claude/worktrees/one") not in found, found)
    cases.step("folders", machine.note(checkout / ".claude/worktrees/two/build", {}) == "of /the/two/tree" and machine.note(folder / "sessions/-x/222", {None: ""}) == "", found)
    cases.step("measured-once", beside == [] and first["folders"] and again == first, (beside, first["at"], again["at"]))


def heartbeat(cases, folder):
    sandbox = replay_probe.Sandbox(folder / "team", [replay_probe.agent("w-manager", 1, "working"), replay_probe.agent("a-worker", 2, "working")])
    now = time.time()

    def shown(live, count):
        live.until(lambda: live.text().count("machine short of") >= count, 30)
        lines = live.text().splitlines()
        return [lines[at:at + 2] for at, line in enumerate(lines) if line.startswith("machine short of")]
    first, second, third = (int(sandbox.task(f"Do the thing number {number}", holders=holder, claude=["--name", "w-manager"])) for number, holder in ((1, "a-worker"), (2, "b-worker"), (3, "b-worker")))
    at_hand = "import board, rules; print(__import__('json').dumps(rules.tasks_at_hand({'everything': board.open_tasks(), 'blockers': %s})))"
    both, one_waits = sandbox.evaluate(at_hand % "{}"), sandbox.evaluate(at_hand % f"{{{third}: [{second}]}}")
    cases.step("at-hand", both == {"a-worker": first} and one_waits == {"a-worker": first, "b-worker": second}, (first, second, third, both, one_waits))
    sandbox.reading(reading(load=50.0))
    with sandbox.monitor("w1:p1", 600, folder / "beat.log") as live:
        one = shown(live, 1)
        live.polls(3)
        same = shown(live, 1)
        sandbox.reading(reading(load=99.0))
        two = shown(live, 2)
    cases.step("heartbeat", len(one) == len(same) == 1 and one[0][1].startswith("  whole check (a-worker, #12) 60%") and len(two) == 2 and "CPU 990%" in two[1][0], (one, same, two, live.text()[-600:]))
    plugin = shutil.copytree(replay_probe.PLUGIN, folder / "plugin", ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
    script = plugin / "monitors" / "print-team-gaps.py"
    with sandbox.monitor("w1:p1", 600, folder / "renewed.log", script=script) as live:
        before = shown(live, 1)
        live.polls(3)  # else the lines of the last poll, handed on too, would hide a second telling
        script.write_text(script.read_text().replace("\nPOLL = ", "\nprint('renewed', flush=True)\nPOLL = ", 1))
        live.until(lambda: "renewed" in live.text(), 30)
        live.polls(3)
        after = shown(live, 1)
    cases.step("renewed", len(before) == len(after) == 1 and "renewed" in live.text(), (before, after, live.text()[-600:]))
    for tool, script in (("ps", f"""case "$*" in *pcpu=*) printf '%s\\n' '1 0 0.0 /sbin/launchd' '400 1 1.0 claude --name a-worker' '401 400 90.0 cargo build';; -E*) ;; *) exec /bin/ps "$@";; esac"""),
                         ("du", """for last; do :; done; printf '9000\\t%s/kept\\n9999\\t%s\\n' "$last" "$last\"""")):
        replay_probe.write_text(sandbox.bin, tool, f"#!/bin/sh\n{script}\n").chmod(0o755)
    machine_folder = sandbox.config / "teamwork" / "turns"
    (machine_folder / machine.READINGS).unlink()
    (machine_folder / machine.SIZES).unlink()
    sandbox.python(SCRIPTS / "use-landing.py", "turn", "tablet", "--", "true")  # the log of turns names the checkouts
    (folder / "temporary").mkdir()  # else the repository, itself in the temporary folder, would be read with that one
    with sandbox.monitor("w1:p1", 600, folder / "read.log", TMPDIR=folder / "temporary") as live:
        live.until(lambda: (machine_folder / machine.READINGS).exists() and (machine_folder / machine.SIZES).exists(), 30)
    taken = [json.loads(line) for line in (machine_folder / machine.READINGS).read_text().splitlines()] if (machine_folder / machine.READINGS).exists() else []
    build = next((user for user in taken[-1]["users"] if user["what"] == "Rust build"), {}) if taken else {}
    cases.step("taken", (build.get("who"), build.get("team"), build.get("task")) == ("a-worker", "w-manager", str(first)), (taken, live.text()[-600:]))
    cases.step("sized", (machine_folder / machine.SIZES).exists() and f"{os.path.realpath(sandbox.repository)}/kept" in (machine_folder / machine.SIZES).read_text(), live.text()[-600:])
    sandbox.reading(reading(load=99.0))
    (machine_folder / machine.READINGS).write_text("".join(json.dumps({**reading(load=99.0, teams={"w-manager": 9.0, "z-manager": 1.0}), "at": now + minute * 60}) + "\n" for minute in (-9, 0)))
    (machine_folder / machine.SIZES).write_text(json.dumps({"at": now - 7200, "folders": [{"path": "/x/builds", "size": 30 << 20, "largest": [{"path": "/x/builds/one", "size": 20 << 20, "note": "a build"}]}]}))
    done = sandbox.python(SCRIPTS / "use-landing.py", "turn", "tablet", "--", sys.executable, SCRIPTS / "use-session.py", "machine")
    (machine_folder / machine.READINGS).unlink()
    none = sandbox.python(SCRIPTS / "use-session.py", "machine")
    cases.step("details", done.returncode == 0 and "CPU 990% of 10 cores | memory normal | disk 33% free (150 GB)\nlast hour: CPU 990% to 990% | memory 70% free | system calls 12% | processes 34% of 2666 | battery 100%\n" in done.stdout and "teams: w-manager 90% | z-manager 10%\n- whole check (a-worker, #12): CPU 60%, memory 19% (3.0 GB), a core or more for 9 minutes" in done.stdout and "- disk 7% (30.0 GB) /x/builds\n  - disk 4% (20.0 GB) /x/builds/one, a build" in done.stdout
               and "- turn at tablet by " in done.stdout and none.returncode == 0 and "no reading of the machine is kept yet" in none.stdout, (done, none))


def pace(cases):
    loader = importlib.machinery.SourceFileLoader("run_criteria", str(SCRIPTS / "run-criteria.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("run_criteria", loader))
    loader.exec_module(module)
    percent, policy.PACE["start"] = [100], 2  # as on 10 cores
    module.machine.loads = lambda: [percent[0], 100]

    def after(paced, load):
        """How many PACED allows once the next look, at LOAD, is due."""
        percent[0], paced.looked = load, time.time() - policy.PACE["every"]
        paced.look()
        return paced.allowed
    paced = module.Pace(4, str)
    started, steps = paced.allowed, [after(paced, load) for load in (100, 100, 100, 200, 301, 301, 301, 301, 149)]
    soon = (percent.__setitem__(0, 100), paced.look(), paced.allowed)[-1]
    percent[0] = 301
    high = module.Pace(4, str).allowed
    percent[0] = 200
    paced, used, most, clash, lock = module.Pace(4, str), set(), [0], [], threading.Lock()

    def check():
        with paced.clone() as copy:
            with lock:
                clash.extend([copy] if copy in used else [])
                used.add(copy)
                most[0] = max(most[0], len(used))
            time.sleep(0.05)
            with lock:
                used.discard(copy)
    threads = [threading.Thread(target=check) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    cases.step("pace", started == 2 and steps == [3, 4, 4, 4, 3, 2, 1, 1, 2] and soon == 2 and high == 1 and module.Pace(1, str).allowed == 1 and most == [2] and not clash and paced.made == 2 and not any(thread.is_alive() for thread in threads),
               (started, steps, soon, high, most, clash, paced.made))


def sweep(cases, folder):
    sandbox = replay_probe.Sandbox(folder, commit=False)
    for text in ("old", "new"):
        for number in range(6):
            (sandbox.repository / f"{number}.txt").write_text(text + "\n")
        sandbox.git("add", ".")
        sandbox.git("commit", "-qm", text)
    live, seen = folder / "live", folder / "seen"
    check = replay_probe.write_text(folder, "check.py", f"""import os, pathlib, time
live, seen = pathlib.Path({str(live)!r}), pathlib.Path({str(seen)!r})
live.mkdir(exist_ok=True)
(own := live / str(os.getpid())).touch()
end = time.time() + 1.5
while time.time() < end and len(list(live.iterdir())) < 3:
    time.sleep(0.02)
with seen.open("a") as handle:
    print(len(list(live.iterdir())), file=handle)
time.sleep(0.2)
own.unlink()
print("PASS" if all(pathlib.Path(f"{{number}}.txt").read_text() == "new\\n" for number in range(6)) else "FAIL")
""")
    body = replay_probe.write_text(folder, "body.md", f"A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: a replay; meets: the owner\n\n## Definition of done\n\n1. [check] **It passes**: `python3 {check}` prints `PASS`; on base `FAIL`; covers: `0.txt`.\n")
    most = {}
    for load in (100, 400):
        seen.write_text("")
        paced = f"import runpy, sys; sys.path.insert(0, {str(ROOT / 'lib')!r}); import machine, policy; machine.loads = lambda: [{load}, {load}]; policy.PACE.update(every=0, start=2); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
        done = sandbox.run([sys.executable, "-c", paced, SCRIPTS / "run-criteria.py", "sweep", "--ref", "HEAD~1", body], timeout=600, PYTHON_CPU_COUNT="6")
        most[load] = (max(map(int, seen.read_text().split()), default=0), done.returncode, done.stdout[-300:], done.stderr[-300:])
    cases.step("paced-sweep", most[100][:2] == (3, 0) and most[400][:2] == (1, 0), most)


def memory(cases, folder):
    sandbox = replay_probe.Sandbox(folder)
    for text in ("old", "new"):
        for name in ("grows.txt", "spare.txt"):
            replay_probe.write_text(sandbox.repository, name, text + "\n")
        sandbox.git("add", ".")
        sandbox.git("commit", "-qm", text)
    pids = folder / "pids"
    # it grows no further than ten bounds, so a run that nothing ends does the machine no harm
    replay_probe.write_text(folder, "take.py", f"""import os, pathlib, sys, time
with open({str(pids)!r}, "a") as handle:
    print(os.getpid(), file=handle)
held, most = [], int(sys.argv[1])
while sum(map(len, held)) < most:
    held.append(os.urandom(2 ** 22))
    time.sleep(0.02)
time.sleep(1 if len(sys.argv) > 2 else 60)
""")
    replay_probe.write_text(folder, "map.py", f"""import mmap, os, pathlib, sys, time
with open({str(folder / 'large')!r}, "wb") as file:
    for _ in range(int(sys.argv[1]) // 2 ** 20):
        file.write(bytes(2 ** 20))
with open({str(folder / 'large')!r}, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as shown:
    sum(shown[at] for at in range(0, len(shown), 4096))
    time.sleep(1)
""")
    bound = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 100
    take = f"{sys.executable} {folder / 'take.py'}"
    ends = " && echo PASS || echo FAIL` prints `PASS`; on base `FAIL`; covers: `grows.txt`.\n"
    head = "A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: a replay; meets: the owner\n\n## Definition of done\n\n"

    def run(verb, *checks, seconds=policy.CHECK_SECONDS):
        pids.write_text("")
        body = replay_probe.write_text(folder, "body.md", head + "".join(f"{at}. [check] **It passes at number {at}**: `{check}{ends}" for at, check in enumerate(checks, 1)))
        code = f"import runpy, sys; sys.path.insert(0, {str(ROOT / 'lib')!r}); import policy; policy.CHECK_MEMORY, policy.CHECK_SECONDS = 1, {seconds}; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
        done = sandbox.run([sys.executable, "-c", code, SCRIPTS / "run-criteria.py", *verb, body], timeout=120)
        return done, [pid for pid in pids.read_text().split() if subprocess.run(["ps", "-p", pid], capture_output=True).returncode == 0]
    done, left = run(["run"], f"sh -c '{take} {10 * bound} & wait'", f"{take} {bound // 2} brief")
    rows = [line for line in done.stdout.splitlines() if line.startswith(("| 1 ", "| 2 "))]
    cases.step("filling", done.returncode == 1 and len(rows) == 2 and "| fail | ended as its processes held" in rows[0] and "more than 1 % of this machine's memory" in rows[0] and not left, (done, left))
    cases.step("below", len(rows) == 2 and "| pass |" in rows[1], rows)
    apart = f"{sys.executable} -c 'import subprocess, sys; subprocess.run(sys.argv[1:], start_new_session=True)' {take} {10 * bound}"
    for name, check in {"left-behind": f"sh -c '({take} {10 * bound} &)'; sleep 60", "apart": apart, "together": f"sh -c '{take} {7 * bound // 10} & {take} {7 * bound // 10} & wait'"}.items():
        done, left = run(["run"], check)
        cases.step(name, done.returncode == 1 and "| fail | ended as its processes held" in done.stdout and not left, (done, left))
    done, left = run(["run"], apart.replace(str(10 * bound), "1"), seconds=2)
    cases.step("slow-apart", done.returncode == 1 and "| fail | timed out after 2 s" in done.stdout and pids.read_text() and not left, (done, left))
    done, _ = run(["run"], f"{sys.executable} {folder / 'map.py'} {3 * bound}")
    cases.step("mapped", done.returncode == 0 and "| pass |" in done.stdout, done)
    done, left = run(["sweep", "--ref", "HEAD~1"], f"grep -q new grows.txt || {take} {10 * bound}")
    cases.step("filled-sweep", "sweep of 2 hunks" in done.stdout and "spare.txt:1: unneeded hunk" in done.stdout and "grows.txt" not in done.stdout and "a check was ended as its processes held" in done.stderr and not left, (done, left))


GROUPS = {"bars": bars, "shares": shares, "memory": memory, "alerts": lambda cases, _: alerts(cases), "users": users, "kept": kept, "heartbeat": heartbeat, "pace": lambda cases, _: pace(cases), "sweep": sweep}


def main(args):
    if args and (args[0] != "--case" or len(args) != 2 or args[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, f"no case {args[1]}" if args[:1] == ["--case"] and len(args) == 2 else replay_probe.misfit(args))
    if not args:
        return replay_probe.run_every(__file__, "--case", GROUPS)
    cases = replay_probe.Cases("machine load")
    with replay_probe.scratch("machine-load-") as folder:
        GROUPS[args[1]](cases, folder)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
