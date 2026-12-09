"""The background work a session started and has not seen end: what its transcript shows, and what still runs under its session id."""
import json
import os
import re

import agent_claude
import claude_config
import tool_call

# the key by which a tool's record names the background work it started, by tool; a Bash command moved to the background says so only after its own output
RECORDED = {"Bash": "backgroundTaskId", "Monitor": "taskId", "Workflow": "taskId"}
# what a tool's result says when it starts background work, by tool
STARTED = {"Agent": r"^agentId: (\w+)", "SendMessage": r"\"resumedAgentId\":\s*\"(\w+)\""}
# the status by which a task notification ends every task it lists, as the one note a resume gives for all its orphaned shells does; it stands before the summary and any output that quotes
ENDING = r"<status>(?:completed|failed|killed|stopped)</status>"
# a monitor's end told as an event with no status, by each notice of Claude Code's own that ends one; a socket's error is followed by its close
CLOSED = r"<task-id>(\w+)</task-id>\s*<summary>(?:(?!</summary>).)*</summary>\s*<event>\[(?:Monitor (?:stopped|timed out|expired)|WebSocket (?:closed|upgrade rejected): |Dropped \d+-byte frame )"


def ended(content):
    """Ids of the tasks the task notifications in CONTENT end."""
    found = set(re.findall(CLOSED, content, re.S))
    for note in content.split("<task-notification>"):
        header = note.split("<summary>")[0]
        if re.search(ENDING, header):
            found.update(re.findall(r"<task-id>(\w+)</task-id>", header))
    return found


def text(content):
    return content if isinstance(content, str) else " ".join(item.get("text", "") for item in content or [] if isinstance(item, dict))


def running_work(transcript):
    """Ids of the background agents, commands, monitors and workflows a transcript started that no task notification has ended yet."""
    running, tools = set(), {}
    try:
        records = [json.loads(line) for line in open(transcript) if line.strip()]
    except (OSError, ValueError):
        return running
    # an `api-request-blob` replays old tool results, which would start a finished task again
    for record in (record for record in records if record.get("type") in ("user", "assistant", "queue-operation")):
        content = record.get("content") if record.get("type") == "queue-operation" else (record.get("message") or {}).get("content")
        if isinstance(content, str):  # a notification arrives as plain text, never inside a tool result
            running.difference_update(ended(content))
            continue
        for block in (block for block in content or [] if isinstance(block, dict)):
            if block.get("type") == "tool_use":
                tools[block.get("id")] = block.get("name")
                running.discard((block.get("input") or {}).get("task_id") if block.get("name") == "TaskStop" else None)
            elif (name := tools.get(block.get("tool_use_id"))) in RECORDED:
                result = record.get("toolUseResult")  # a string for a refused or failed call
                if isinstance(result, dict) and result.get(RECORDED[name]):
                    running.add(result[RECORDED[name]])
            elif name in STARTED and (found := re.search(STARTED[name], text(block.get("content")), re.M)):
                running.add(found.group(1))
    return running


def transcript_of(session_id):
    """The path of a session's transcript, which Claude Code files under the project folder of the folder it started in; None when there is none."""
    return next(iter((claude_config.folder() / "projects").glob(f"*/{session_id}.jsonl")), None) if session_id else None


LIMIT_SECONDS = 12 * 3600  # a process older than this is a daemon a command left behind, no work


def seconds(elapsed):
    """The seconds of a `ps` elapsed time, `[[dd-]hh:]mm:ss`."""
    days, _, clock = elapsed.rpartition("-")
    fields = [int(field) for field in clock.split(":")]
    return int(days or 0) * 86400 + sum(field * 60 ** place for place, field in enumerate(reversed(fields)))


def running_commands(session_id):
    """Pids of the processes younger than 12 hours that carry SESSION_ID in their environment, such as a command the session detached from its shell with `( ... ) &`
    or a monitor's loop, which no transcript record shows; the session's own heartbeat is no work, and a daemon older than that, which a command left behind and which ends
    with nothing, holds no worker busy. `ps -E` shows no environment for a system binary such as `sleep`, so a detached command of system binaries alone is not seen."""
    if not session_id:
        return []
    listing = tool_call.run(["ps", "-E", "-ww", "-A", "-o", "pid=,etime=,command="], capture_output=True).stdout.decode(errors="replace")
    mark = f" CLAUDE_CODE_SESSION_ID={session_id}"
    rows = (line for line in listing.split("\n") if re.match(r"\s*\d+\s+(\d+-)?(\d+:)?\d+:\d+\s", line))  # a line of another shape is the rest of a command line holding a newline
    return [int(line.split()[0]) for line in rows
            if mark in line and "/monitors/print-team-gaps.py " not in line and seconds(line.split()[1]) < LIMIT_SECONDS]


def clock_seconds(clock):
    """The seconds of a `ps` CPU time, `[hh:]mm:ss.ss`, or None for a field of another form."""
    try:
        return sum(float(field) * 60 ** place for place, field in enumerate(reversed(clock.split(":"))))
    except ValueError:
        return None


def served(processes, children, pid):
    """Whether PID, in PROCESSES by pid as (parent, ..., command with its environment) with CHILDREN by pid, is or runs under a process Claude Code keeps
    for a session, such as a stdio MCP server behind any wrapper or a hook: a direct child of a `claude` with no process in its tree that both names that
    `claude` as its CLAUDE_PID and holds a CLAUDE_CODE_EXECPATH, which outlive a shell that `exec`s. A tool call and a plugin monitor get both, an MCP
    server neither, a hook no CLAUDE_CODE_EXECPATH of its own, so one in a `claude` that itself inherited it holds both."""
    while pid in processes:
        parent = processes[pid][0]
        if os.path.basename(processes.get(parent, ("",))[-1].split(" ", 1)[0]) == agent_claude.KIND:
            tree = [pid]
            for member in tree:
                tree += children.get(member, [])
            named = f" CLAUDE_PID={parent} "
            return not any(named in (line := processes[member][-1] + " ") and " CLAUDE_CODE_EXECPATH=" in line for member in tree)
        pid = parent


SYSTEM_SHELL = re.compile(r"/(?:usr/)?bin/(?:zsh|bash|sh)\b")
# the process that is a `run-criteria.py` run, `uv` or Python running it, never a shell or tool whose command line only names it, which may be hours older
CRITERIA_RUN = re.compile(r"(?:\S*/)?(?:uv run|[Pp]ython[\d.]*)(?: -\S+)* (?:\S*/)?run-criteria\.py(?: |$)")


def runs(session_ids):
    """Per session id, each process tree it still runs, as (root pid, root command, the CPU seconds of the tree and of every process in its root's process group, its oldest `run-criteria.py` run as
    (seconds, command) or None); a root is a process carrying the id whose parent does not, and its tree is every process under it, the system
    binaries `ps -E` shows no environment for among them. The session's own heartbeat is no run, nor is a server, as `served` says, which waits for requests by design, and a process older than LIMIT_SECONDS with no `run-criteria.py` under it is a left-behind daemon, no run."""
    listing = tool_call.run(["ps", "-E", "-ww", "-A", "-o", "pid=,ppid=,pgid=,etime=,time=,command="], capture_output=True).stdout.decode(errors="replace")
    processes, groups = {}, {}
    for line in listing.split("\n"):
        fields = line.split(None, 5)
        if len(fields) == 6 and all(re.fullmatch("[0-9]+", field) for field in fields[:3]) and re.fullmatch(r"(\d+-)?(\d+:)?\d+:\d+", fields[3]) and (cpu := clock_seconds(fields[4])) is not None:
            processes[int(fields[0])] = (int(fields[1]), seconds(fields[3]), cpu, fields[5])
            groups.setdefault(int(fields[2]), []).append(int(fields[0]))
    group_of = {pid: group for group, members in groups.items() for pid in members}
    children = {}
    for pid, (parent, *_) in processes.items():
        children.setdefault(parent, []).append(pid)
    owner = {pid: next((session_id for session_id in session_ids if session_id and f" CLAUDE_CODE_SESSION_ID={session_id}" in command), None)
             for pid, (_, _, _, command) in processes.items()}
    for pid, (parent, *_) in processes.items():  # a system shell shows no environment, so it takes its owned child's session, or the child's pipeline mates would each be a run
        shell = processes.get(parent)
        if shell and SYSTEM_SHELL.match(shell[3]):
            owner[parent] = owner[parent] or owner[pid]
    found = {session_id: [] for session_id in session_ids}
    for pid, (parent, _, _, command) in processes.items():
        if owner[pid] is None or owner.get(parent) == owner[pid] or "/monitors/print-team-gaps.py " in command or served(processes, children, pid):
            continue
        tree, waiting = [], [pid]
        while waiting:
            tree.append(waiting.pop())
            waiting += children.get(tree[-1], [])
        criteria = max(((processes[member][1], shown(processes[member][3])) for member in tree if CRITERIA_RUN.match(processes[member][3])), default=None)
        if processes[pid][1] >= LIMIT_SECONDS and not criteria:  # a daemon a command left behind, which a check run never is
            continue
        # a pipeline's stages share their tool call's process group, so a stage that waits on a busy one is no stuck run
        found[owner[pid]].append((pid, shown(command), sum(processes[member][2] for member in set(tree) | set(groups[group_of[pid]])), criteria))
    return found


def shown(command):
    """COMMAND without the environment `ps -E` appends to it and with each path cut to its file name, so a run's script and arguments stay in 100 characters."""
    return re.sub(r"\S*/", "", re.sub(r" [A-Z][A-Z0-9_]*=.*", "", command))[:100]


def heartbeat_running(session_id):
    """Whether the heartbeat `print-team-gaps.py` runs under SESSION_ID, which a manager's watch needs while any task it routed is held."""
    listing = tool_call.run(["ps", "-E", "-ww", "-A", "-o", "pid=,command="], capture_output=True).stdout.decode(errors="replace")
    return any(f" CLAUDE_CODE_SESSION_ID={session_id}" in line and "/monitors/print-team-gaps.py" in line for line in listing.split("\n"))
