"""What the machine has left and who uses it, read by a manager's heartbeat every few minutes and kept in one file for every session of this account, beside the machine's line of turns.
A reading tells the load, the memory, the disk, the battery and the count of processes, and the programs that use most, each as what it does, for whom and on which task. `alert` makes of
the last ones the two lines a manager is told when the machine is short, once and again only when it is shorter. A tool this system lacks leaves its part out. No argument of a program is
kept, nor its environment, which is read for the one number that tells whose the program is."""
import contextlib
import dataclasses
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import threading
import time

import agent
import policy
import progress
import shell
import turns

READINGS, SIZES, MEASURED = ".readings.jsonl", ".sizes.json", ".sizes.lock"
GIGABYTE = 1 << 30
UNITS = {"B": 1, "K": 1 << 10, "M": 1 << 20, "G": GIGABYTE, "T": 1 << 40}
# what a program does, by its command, the outermost that fits
KINDS = ((re.compile(r"check-repository\.py|check-merge\.py|use-landing\.py (?:.* )?(?:check|merge)\b"), "whole check"), (re.compile(r"run-criteria\.py (?:.* )?sweep\b"), "sweep"),
         (re.compile(r"run-criteria\.py"), "criteria"), (re.compile(r"(?:^|/)(?:cargo|rustc)\b"), "Rust build"))
TASK = re.compile(r"run-criteria\.py (?:.* )?#?(\d+)(?:\s|$)")
BAR = " | "  # parts what a line says of the machine; each part opens with its short name, and an amount stands in brackets after its share (owner, 31 December 2026)
CACHE_TAG = "CACHEDIR.TAG"  # the file a build tool such as cargo leaves in a folder that it can make again


@dataclasses.dataclass
class Told:
    """How short a manager was told that each part is, and when that part was last short."""
    levels: dict = dataclasses.field(default_factory=dict)
    short_at: dict = dataclasses.field(default_factory=dict)


def said(*command):
    """What COMMAND prints; empty when this system lacks it, or it hangs."""
    try:
        return shell.run([*command], 30, capture_output=True).stdout.decode(errors="replace")
    except (OSError, shell.NoAnswer):
        return ""


def gigabytes(text):
    """The number TEXT, such as `28G` or `512.00M`, names, in gigabytes."""
    return float(text[:-1]) * UNITS[text[-1]] / GIGABYTE


def loads():
    """The loads of one and five minutes, in percent of a core for each core."""
    return [100 * load / cores() for load in os.getloadavg()[:2]]


def cores():
    return os.sysconf("SC_NPROCESSORS_ONLN")  # `os.cpu_count` gives what a caller limits a run to


def memory():
    """The gigabytes of memory this machine has."""
    return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / GIGABYTE


def percent(part, whole):
    return 100 * part / (whole or 1)


# --- a reading


def users(listing, starters, programs):
    """Each group of programs of LISTING, the lines of `ps`, that do the same for the same session and task: `what`, `who`, `task`, `cpu` in cores, `memory` in gigabytes, the `count` of its
    processes, and `left`, whether the session that started it has ended. STARTERS holds the session's process that started each process, and PROGRAMS its program's name and memory."""
    rows = {}
    for line in listing.splitlines():
        if len(fields := line.split(None, 3)) == 4 and fields[0].isdigit():
            rows[int(fields[0])] = (int(fields[1]), float(fields[2]), fields[3])
    names = {}
    for pid, (_, _, command) in rows.items():
        if agent.is_claude((words := command.split(" "))[0]):
            names[pid] = next((name for option, name in zip(words, words[1:]) if option == "--name"), None) or recorded_name(pid)
    groups = {}
    for pid, (_, cpu, command) in rows.items():
        at, above = pid, []
        while at in rows and at not in above:
            above.append(at)
            at = rows[at][0]
        # the outermost, since a session may start another, and a check a stand-in of one
        session = next((each for each in reversed(above) if each in names), None)
        above = above[:above.index(session)] if session else above
        # one whose parent ended belongs to nobody by its line of parents, yet still says who started it
        started = next((starters[each] for each in above if each in starters), None)
        bare = [rows[each][2] for each in reversed(above)]
        kind = next((name for text in bare for form, name in KINDS if form.search(text)), None)
        task = next((found[1] for text in bare if (found := TASK.search(text))), "")
        if kind is None:
            kind = "session" if session else program(command, programs.get(pid, ("",))[0])
        key = (kind, names.get(session or started, ""), task, bool(started) and started not in rows)
        cores, held, count = groups.get(key, (0.0, 0.0, 0))
        groups[key] = (cores + cpu / 100, held + programs.get(pid, ("", 0.0))[1], count + 1)
    return [{"what": what, "who": who, "task": task, "left": left, "cpu": round(cores, 2), "memory": round(held, 2), "count": count}
            for (what, who, task, left), (cores, held, count) in groups.items()]


def recorded_name(pid):
    """The name Claude Code keeps for its session of the process PID, as one resumed without `--name` has."""
    with contextlib.suppress(OSError, ValueError):
        kept = shell.config_folder() / "sessions" / str(pid)  # relies on claude
        return json.loads(kept.with_suffix(".json").read_text()).get("name") or "a session"
    return "a session"


def program(command, name):
    """The name of the script COMMAND runs, else of its program, NAME where the system gave one, since a folder in COMMAND may hold a space; never an argument, which may hold what is private."""
    script = turns.name_in(words := command.split())
    return (script if script != pathlib.Path(words[0]).name else name or script)[:40]


def read(now, teams, tasks):
    """The machine at NOW. TEAMS holds the manager of each session by name, and TASKS the task each works on, for a program whose command names none."""
    limits, top, power = policy.MACHINE, said("top", "-l", "1", "-stats", "pid,mem,command"), said("pmset", "-g", "batt")
    programs = {int(found[1]): (found[3], gigabytes(found[2])) for found in re.finditer(r"^(\d+)\s+([\d.]+[BKMGT])\S*\s+(.*\S)", top, re.MULTILINE)}
    system, battery = re.search(r"([\d.]+)% sys", top), re.search(r"(\d+)%", power)
    swap = re.search(r"total = ([\d.]+M)\s+used = ([\d.]+M)", said("sysctl", "-n", "vm.swapusage"))
    level, spare, limit = (said("sysctl", "-n", name).strip() for name in ("kern.memorystatus_vm_pressure_level", "kern.memorystatus_level", "kern.maxprocperuid"))
    mine = said("ps", "-U", str(os.getuid()), "-o", "pid=")  # the limit is on one user's
    listing = said("ps", "-ww", "-A", "-o", "pid=,ppid=,pcpu=,command=")
    # a list of its own, since no sign tells where a command ends and its environment begins
    starters = {int(found[1]): int(found[2]) for found in re.finditer(r"^\s*(\d+) .* CLAUDE_PID=(\d+)", said("ps", "-E", "-ww", "-A", "-o", "pid=,command="), re.MULTILINE)}
    found = users(listing, starters, programs)
    for one in found:
        one |= {"team": teams.get(one["who"], ""), "task": one["task"] or str(tasks.get(one["who"], ""))}
    most = [one for key in ("cpu", "memory", "count") for one in sorted(found, key=lambda one: -one[key])[:limits["kept"]]] + [one for one in found if one["left"]]
    disk = shutil.disk_usage(pathlib.Path.home())
    return {"at": now, "load": [round(each, 1) for each in os.getloadavg()], "cores": cores(), "memory": round(memory(), 1), "system": float(system[1]) if system else None,
            "pressure": int(level) if level.isdigit() else None, "free": int(spare) if spare.isdigit() else None, "swap": [round(gigabytes(swap[2]), 1), round(gigabytes(swap[1]), 1)] if swap else None,
            "disk": [round(disk.free / GIGABYTE, 1), round(disk.total / GIGABYTE, 1)], "battery": [int(battery[1]), "Battery Power" in power] if battery else None,
            "processes": [mine.count("\n"), int(limit) if limit.isdigit() else None], "busy": round(sum(one["cpu"] for one in found), 2),
            "users": [one for at, one in enumerate(most) if one not in most[:at]],
            "teams": {team: round(sum(one["cpu"] for one in found if one["team"] == team), 2) for team in sorted({one["team"] for one in found} - {""})}}


def readings():
    """Every reading kept, the oldest first; one from before a reading told the memory of the machine takes this one's."""
    with contextlib.suppress(FileNotFoundError):
        return [{"memory": round(memory(), 1), **json.loads(line)} for line in (turns.machine_folder() / READINGS).read_text().splitlines()]
    return []


def replace(name, text):
    """Writes the file NAME of the machine's folder whole, so a reader never meets half of it."""
    folder = turns.machine_folder()
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / f"{name}.{os.getpid()}"
    draft.write_text(text)
    draft.replace(folder / name)


def tasks_of(teams, team, tasks):
    """The task each session of each of TEAMS works on, as its manager last wrote it, since a reading serves every team; TASKS, those of TEAM, are written first."""
    paths = {each: turns.machine_folder() / f".tasks-{each}.json" for each in {team, *teams.values()}}
    known = {each: json.loads(path.read_text()) for each, path in paths.items() if path.exists()}
    if known.get(team) != tasks:
        replace(paths[team].name, json.dumps(tasks))
    return {who: task for each in (known | {team: tasks}).values() for who, task in each.items()}


def renew(now, team, teams, tasks):
    """The readings of the last day up to NOW, with a new one when the last is `policy.MACHINE["every"]` seconds old, whichever session took it; TEAMS is as `read` takes it, and TASKS the
    task of each session of TEAM, whose manager asks."""
    kept, tasks = readings(), tasks_of(teams, team, tasks)
    if kept and now - kept[-1]["at"] < policy.MACHINE["every"]:
        return kept
    kept = [one for one in kept if now - one["at"] < 86400] + [read(now, teams, tasks)]
    replace(READINGS, "".join(json.dumps(one) + "\n" for one in kept))
    return kept


# --- what is short


def steps(value, limit):
    """How often VALUE reaches LIMIT doubled anew: 0 below it, 1 from it, 2 from twice it."""
    level = 0
    while value >= limit * 2 ** level:
        level += 1
    return level


def levels(one, before):
    """How short each part of the machine is by the reading ONE and those BEFORE it, as `wants` tells it; memory and processes only by two readings running, since each may leap for a moment."""
    found, last = wants(one, before), before[-1] if before and one["at"] - before[-1]["at"] < policy.MACHINE["calm"] else None
    lasting = wants(last, before[:-1]) if last else {}
    return found | {part: min(found[part], lasting.get(part, 0)) for part in ("memory", "processes")}


def wants(one, before=()):
    """How short each part of the machine is in the reading ONE alone, 0 for not short, a step more for each doubling; BEFORE are the readings before it, which tell how fast the disk fills."""
    limits, (free, disk), fall = policy.MACHINE, one["disk"], falling(one, before)
    count, most = one["processes"]
    grown = max((user["memory"] for user in one["users"] if not user["who"]), default=0)
    return {"load": steps(percent(one["load"][1], one["cores"]), limits["load"]),
            "memory": max({2: 1, 4: 2}.get(one["pressure"], 0), steps(percent(grown, one["memory"]), limits["held"])),
            "disk": max(steps(limits["disk"] / max(percent(free, disk), 0.1), 1), int(bool(fall) and free / fall < limits["left"])),
            "processes": int(bool(most) and percent(count, most) >= limits["processes"]),
            "battery": steps(limits["battery"] / max(one["battery"][0], 1), 1) if one["battery"] and one["battery"][1] else 0}


def hour_before(one, before):
    """The reading of BEFORE nearest to an hour before ONE; None with none between half an hour and two hours before it."""
    return min((other for other in before if 1800 <= one["at"] - other["at"] <= 7200), key=lambda other: abs(one["at"] - other["at"] - 3600), default=None)


def falling(one, before):
    """How many gigabytes an hour the free disk falls by; 0 when it does not, or no older reading tells."""
    other = hour_before(one, before)
    return max(0.0, (other["disk"][0] - one["disk"][0]) * 3600 / (one["at"] - other["at"])) if other else 0.0


def alert(kept, told, folders):
    """The two lines for a manager when the last of the readings KEPT finds the machine short in a part or a degree that TOLD does not hold; else None. What was told of a part is forgotten once
    that part was not short for `policy.MACHINE["calm"]` seconds, or no reading said so, so a load that rises and falls about its limit is told once. FOLDERS are as `sizes` gives them."""
    one, before = kept[-1], kept[:-1]
    now = {part: level for part, level in levels(one, before).items() if level}
    for part in now:
        if one["at"] - told.short_at.get(part, 0) >= policy.MACHINE["calm"]:
            told.levels.pop(part, None)
        told.short_at[part] = one["at"]
    if all(level <= told.levels.get(part, 0) for part, level in now.items()):
        return None
    told.levels |= {part: max(level, told.levels.get(part, 0)) for part, level in now.items()}
    parts = [f"{'CPU' if part == 'load' else part}{f' for {minutes} minutes' if (minutes := short_minutes(part, kept)) else ''}" for part in now]
    return f"machine short of {' and '.join(parts)}: {state(one, before)}\n  {holders(kept, now, folders)}"


def short_minutes(part, kept):
    """For how many minutes PART was short in each of the readings KEPT up to the last, a hole between two ending it."""
    at = len(kept) - 1
    while at and kept[at]["at"] - kept[at - 1]["at"] < policy.MACHINE["calm"] and wants(kept[at - 1], kept[:at - 1])[part]:
        at -= 1
    return round((kept[-1]["at"] - kept[at]["at"]) / 60)


def holders(kept, now, folders):
    """An alert's second line: the programs that use most of the parts NOW short, and for the disk the largest of FOLDERS."""
    words, others = [], set(now) - {"disk"}
    if others:
        # `ps` may miss its limit on a machine this short, so the last reading that has its list names who
        named = next((at for at in range(len(kept) - 1, max(len(kept) - 4, -1), -1) if kept[at]["users"]), None)
        by = "cpu" if others & {"load", "battery"} else "memory" if "memory" in others else "count"
        words.append("no list of programs came in time" if named is None else shares(kept[named], kept[:named], by))
    if "disk" in now:
        largest = sorted((each for folder in folders["folders"] for each in folder["largest"]), key=lambda each: -each["size"])
        words += [f"disk {percent(each['size'] / (1 << 20), kept[-1]['disk'][1]):.0f}% ({each['size'] / (1 << 20):.0f} GB) in {each['path']}{', ' + each['note'] if each['note'] else ''}" for each in largest[:1 if others else policy.MACHINE["shown"]]] or ["no folder is sized yet"]
    return BAR.join(words)


def state(one, before):
    """What the reading ONE says of the machine, each part as a share of it first, in the words of an alert's first line."""
    parts = [f"CPU {percent(one['load'][1], one['cores']):.0f}% of {one['cores']} cores"]
    if one["pressure"]:
        parts.append(f"memory {({1: 'normal', 2: 'high', 4: 'critical'}).get(one['pressure'], one['pressure'])}")
        if one["swap"] and one["swap"][1]:
            parts[-1] += f", swap {percent(one['swap'][0], one['memory']):.0f}% ({one['swap'][0]:.0f} GB)"  # of the memory, not of the swap, which the system makes larger as it fills
    fall = falling(one, before)
    parts.append(f"disk {percent(*one['disk']):.0f}% free ({one['disk'][0]:.0f} GB){grown(-fall, one['disk'][1]) if percent(fall, one['disk'][1]) >= 0.2 else ''}")
    if wants(one)["processes"]:
        parts.append(f"processes {percent(*one['processes']):.0f}% of {one['processes'][1]}")
    if one["battery"] and one["battery"][1]:
        parts.append(f"battery {one['battery'][0]}%, unplugged")
    return BAR.join(parts)


def called(user):
    whose = ", ".join(filter(None, (user["who"], user["task"] and f"#{user['task']}")))
    return f"{user['what']}{f' ({whose})' if whose else ''}{', left by an ended session' if user['left'] else ''}"


def growth(user, one, before):
    """How many gigabytes an hour USER of the reading ONE grew by; 0 when no older reading tells."""
    other = hour_before(one, before)
    was = next((each["memory"] for each in other["users"] if called(each) == called(user)), None) if other else None
    return 0.0 if was is None else (user["memory"] - was) * 3600 / (one["at"] - other["at"])


def grown(rate, whole):
    """RATE, gigabytes an hour, in words, first as a share of the WHOLE it is part of."""
    return f", {percent(rate, whole):+.1f}% ({abs(rate):.1f} GB) an hour"


def busy_minutes(user, one, before):
    """For how many minutes USER of the reading ONE took a whole core or more at each reading."""
    since = one["at"] if user["cpu"] >= 1 else None
    for other in reversed(before) if since else ():
        if not any(called(each) == called(user) and each["cpu"] >= 1 for each in other["users"]):
            break
        since = other["at"]
    return round((one["at"] - since) / 60) if since else 0


def shares(one, before, by):
    """The programs that use most in the reading ONE of what BY names, `cpu`, `memory` or `count`, in the words of an alert's second line; the one that holds most memory is always among them."""
    most = sorted(one["users"], key=lambda user: -user[by])[:policy.MACHINE["shown"]]
    if (largest := max(one["users"], key=lambda user: user["memory"])) not in most:
        most[-1] = largest
    words = []
    for user in most:
        rate, share = growth(user, one, before), percent(user["memory"], one["memory"])
        held = f", memory {share:.0f}% ({user['memory']:.0f} GB)" if share >= 12 else ""
        count = f", processes {percent(user['count'], one['processes'][1]):.0f}% ({user['count']})" if by == "count" else ""
        words.append(f"{called(user)} {100 * user['cpu'] / (one['busy'] or 1):.0f}%{held}{grown(rate, one['memory']) if held and abs(percent(rate, one["memory"])) >= 6 else ''}{count}")
    return BAR.join(words)


# --- the folders


def sessions_folder():
    return os.path.join("/private/tmp", "claude-" + str(os.getuid()))  # relies on claude


def sized(folder):
    """Kilobytes of FOLDER and of each folder up to four below it, by path; empty where `du` is missing or too slow."""
    try:
        listing = subprocess.run(["nice", "-n", "19", "du", "-k", "-d", "4", folder], capture_output=True, timeout=600).stdout.decode(errors="replace")
    except (OSError, subprocess.SubprocessError):
        return {}
    return {path: int(size) for size, _, path in (line.partition("\t") for line in listing.splitlines()) if size.isdigit()}


def measure(checkouts):
    """Keeps the sizes of the known folders: the temporary ones, the caches and each of CHECKOUTS, whose records are always named; no other folder of a person is read."""
    home, found, whose = pathlib.Path.home(), [], owners()
    roots = [tempfile.gettempdir(), sessions_folder(), home / ".cache", home / ".cargo", *checkouts]
    for at, root in enumerate(roots := [os.path.realpath(root) for root in roots]):
        # one below another, such as a clone in a temporary folder, is read with it
        if not any(root.startswith(other + "/") for other in roots) and root not in roots[:at] and os.path.isdir(root) and (read_sizes := sized(root)):
            whole, below = read_sizes.pop(root, 0), {}
            for path, size in read_sizes.items():
                while (path := os.path.dirname(path)) in read_sizes:
                    below[path] = max(size, below.get(path, 0))
            # a folder that is nearly all one folder below it is named by that one
            largest = sorted((path for path, size in read_sizes.items() if below.get(path, 0) <= size * 0.9), key=lambda path: -read_sizes[path])[:policy.MACHINE["shown"]]
            records = os.path.join(root, ".git/teamwork")
            largest += [records] if records in read_sizes and records not in largest else []
            found.append({"path": root, "size": whole, "largest": [{"path": path, "size": read_sizes[path], "note": note(path, whose)} for path in largest]})
    replace(SIZES, json.dumps({"at": time.time(), "folders": found}))


def owners():
    """The name of each live session by its id and by the word that names its scratch folder, which its transcript declares; None where one declares none, so no folder can be called an ended one's."""
    found, config = {}, shell.config_folder()
    for path in (config / "sessions").glob("*.json"):  # relies on claude
        with contextlib.suppress(OSError, ValueError, KeyError):
            kept = json.loads(path.read_text())
            if not shell.alive(kept["pid"]):
                continue
            declared = {word.decode() for text in (config / "projects").glob(f"*/{kept['sessionId']}.jsonl") for word in re.findall(rb"Scratchpad directory: [^ ]*/([\w-]+)/scratchpad", text.read_bytes())}
            found |= dict.fromkeys({kept["sessionId"], *declared}, kept.get("name") or "a session")
            if not declared:
                found[None] = ""
    return found


def note(path, whose):
    """Whose the folder PATH is: by the file `tree` some tools keep in a build, else that it is a build, which its tool can make again; a scratch folder's session by WHOSE, as `owners` gives it."""
    with contextlib.suppress(OSError, UnicodeDecodeError):
        return f"of {(pathlib.Path(path) / 'tree').read_text().strip()[:200]}"
    said = ["a build"] if (pathlib.Path(path) / CACHE_TAG).exists() else []
    below = os.path.relpath(path, os.path.realpath(sessions_folder())).split("/")
    if below[0] not in ("..", ".") and len(below) > 1:  # `s/<word>/scratchpad` or `<project>/<session id>`
        said += [f"of {whose[below[1]]}"] if below[1] in whose else [] if None in whose else ["its session ended"]
    return ", ".join(said)


def sizes():
    try:
        return json.loads((turns.machine_folder() / SIZES).read_text())
    except FileNotFoundError:
        return {"at": 0, "folders": []}


def measure_when_due(now, checkouts):
    """Starts `measure_alone` beside the heartbeat, which goes on, when the sizes are `policy.MACHINE["sizes"]` seconds old."""
    if now - sizes()["at"] >= policy.MACHINE["sizes"] and not any(thread.name == "measure" for thread in threading.enumerate()):
        threading.Thread(target=measure_alone, args=(checkouts,), name="measure", daemon=True).start()


def measure_alone(checkouts):
    """`measure`, unless another heartbeat of this account is at it or was just before."""
    turns.machine_folder().mkdir(parents=True, exist_ok=True)
    if (held := progress.locked(turns.machine_folder() / MEASURED)) is not None:
        try:
            if time.time() - sizes()["at"] >= policy.MACHINE["sizes"]:
                measure(checkouts)
        finally:
            os.close(held)


def details(now):
    """The lines that tell the whole of the last reading at NOW, and the sizes of the known folders."""
    if not (kept := readings()):
        return ["no reading of the machine is kept yet: a manager's heartbeat takes one every few minutes"]
    one, before = kept[-1], kept[:-1]
    hour = [other for other in kept if one["at"] - other["at"] <= 3600]
    lines = [f"machine {round((now - one['at']) / 60)} minutes ago: {state(one, before)}",
             "last hour: " + BAR.join(filter(None, (
                 f"CPU {percent(min(other['load'][1] for other in hour), one['cores']):.0f}% to {percent(max(other['load'][1] for other in hour), one['cores']):.0f}%",
                 f"memory {one['free']}% free" if one["free"] is not None else "", f"system calls {one['system']:.0f}%" if one["system"] is not None else "",
                 f"processes {percent(*one['processes']):.0f}% of {one['processes'][1]}" if one["processes"][1] else f"processes {one['processes'][0]}", f"battery {one['battery'][0]}%" if one["battery"] else "")))]
    if one["teams"]:
        lines.append("teams: " + BAR.join(f"{team} {100 * cpu / (one['busy'] or 1):.0f}%" for team, cpu in sorted(one["teams"].items(), key=lambda pair: -pair[1])))
    for user in sorted(one["users"], key=lambda user: (-user["cpu"], -user["memory"])):
        rate = growth(user, one, before)
        lines.append(f"- {called(user)}: CPU {percent(user['cpu'], one['cores']):.0f}%, memory {percent(user['memory'], one['memory']):.0f}% ({user['memory']:.1f} GB){grown(rate, one['memory']) if abs(rate) >= 0.1 else ''}"
                     + (f", a core or more for {minutes} minutes" if (minutes := busy_minutes(user, one, before)) else ""))
    lines += [f"- turn at {turns.name_of(ticket)}: {'running' if ticket['turn'] else 'waiting'}" for ticket in turns.under_way()]
    found = sizes()
    if found["folders"]:
        lines.append(f"folders {round((now - found['at']) / 3600)} hours ago:")
    for folder in sorted(found["folders"], key=lambda folder: -folder["size"]):
        lines.append(f"- disk {percent(folder['size'] / (1 << 20), one['disk'][1]):.0f}% ({folder['size'] / (1 << 20):.1f} GB) {folder['path']}")
        lines += [f"  - disk {percent(each['size'] / (1 << 20), one['disk'][1]):.0f}% ({each['size'] / (1 << 20):.1f} GB) {each['path']}{', ' + each['note'] if each['note'] else ''}" for each in folder["largest"]]
    return lines
