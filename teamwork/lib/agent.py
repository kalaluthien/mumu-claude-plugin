"""The agent port, Claude Code: the arguments that start a session, the dialogs it shows, how it is told, and what its process, config folder and
transcripts say: the session running this process, its `writer()` that every board write and change abandon is gated by, its background work, Remote
Control, the restarts of named sessions and the worker prompt's steering lines."""
import collections
import dataclasses
import functools
import json
import os
import pathlib
import re
import time

import model
import policy
import rules
import shell

STEERING = pathlib.Path(__file__).resolve().parents[1] / "skills" / "kick-off" / "assets" / "handoff-worker-prompt.md"
KIND = "claude"
# claude.ai connectors serve no teamwork role, and their tool list costs ~5k tokens every turn
SETTINGS = {"disableClaudeAiConnectors": True}
# each tool off saves its description, ~2-11k tokens every turn: a manager publishes nothing and orchestrates by hand, a worker asks the owner through its
# manager, neither reports findings to a host UI; subagents get only their session's tools
TOOLS_OFF = {"worker": "Artifact,AskUserQuestion,ReportFindings", "manager": "Artifact,Workflow,ReportFindings"}
TRUST = ("Yes, I trust this folder", ("down", "enter"))  # relies on claude: `Yes, I trust this folder`
EXIT = "/exit"
TELL = "SendMessage"  # herdr typing reaches a Claude session only once its turn ends
# what Claude Code may ask on /exit, and the key that exits
DIALOGS = [("Background work is running", "enter")]  # relies on claude


def command(name, plugin_folder, model, effort, off):
    settings = SETTINGS
    if name.endswith("-worker"):
        try:
            window = json.loads((shell.config_folder() / "settings.json").read_text()).get("autoCompactWindow")  # relies on claude
        except (OSError, ValueError, AttributeError):
            window = None
        settings = {**SETTINGS, "autoCompactWindow": window if type(window) is int else policy.COMPACT_WINDOW}
    return ["--name", name, "--plugin-dir", plugin_folder, "--model", model, "--effort", effort, "--settings", json.dumps(settings),  # relies on claude
            *(["--disallowedTools", ",".join(off)] if off else [])]  # relies on claude


def kickoff(args):
    return f"Run the teamwork:kick-off skill with these arguments: {args}"  # model-only: a typed /teamwork:kick-off is refused


def bare(words):
    """Whether the command WORDS resumed a session without the options `command` gives its role, as herdr does after a restart; one a person started never had them."""
    return "--resume" in words and "--disallowedTools" not in words


# has Claude Code read the week's usage into its state file, with no hook, plugin or server of the person's and no transcript
READ_USAGE = ["claude", "-p", "/usage", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence"]  # relies on claude


def state_file():
    """The file Claude Code keeps its own state in: in CLAUDE_CONFIG_DIR when set, else beside ~/.claude."""
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home()) / ".claude.json"  # relies on claude


def own_id():
    return os.environ.get("CLAUDE_CODE_SESSION_ID")


def is_claude(program):
    return os.path.basename(program) == KIND


def own_transcript():
    return transcript_of(own_id())


def transcript_of(session_id):
    """A session's transcript, filed under the project folder of where it started; None when there is none."""
    try:
        return next(iter(sorted((shell.config_folder() / "projects").glob(f"*/{session_id}.jsonl"))), None) if session_id else None
    except OSError:
        return None


def nearest():
    """(pid, command words) of the nearest `claude` process above this one, which a `/clear` keeps while it changes the session id; (None, None) for none."""
    listed = shell.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True).stdout.decode(errors="replace").split("\n")
    rows = (re.match(r"\s*([0-9]+)\s+([0-9]+)\s+(\S.*)", line) for line in listed)
    processes = {int(row[1]): (int(row[2]), row[3].split()) for row in rows if row}
    at = os.getppid()
    while at in processes and at > 1:
        parent, words = processes[at]
        if is_claude(words[0]):
            return at, words
        at = parent
    return None, None


def started_name():
    words = nearest()[1] or []
    return next((value for option, value in zip(words, words[1:]) if option == "--name"), None)


def interactive():
    """Whether the nearest `claude` above this process is a session a person types into, not a `claude -p` run."""
    words = nearest()[1]
    return words is not None and not {"-p", "--print"} & set(words)


def titles(transcript):
    """Every name Claude Code recorded in TRANSCRIPT, by `--name` or `/rename`, oldest first."""
    try:
        with open(transcript or "", errors="replace") as lines:  # row by row, since a heartbeat asks at each poll and a transcript grows to hundreds of megabytes
            return [kept_line(line).get("customTitle") for line in lines if line.startswith('{"type":"custom-title"')]  # relies on claude: `custom-title`, `customTitle`
    except OSError:
        return []


def named(name, transcript):
    """Whether this session was started or renamed as NAME, so a `claude -p` started in a named session's pane takes no name."""
    return bool(name) and (started_name() == name or (titles(transcript) or [None])[-1] == name)


class Pick(str):
    """An answer picked in a dialog, with the `description` of the option it names, empty for an answer typed there."""
    description = ""


def typed(transcript, terminal=False):
    """The prompts TRANSCRIPT marks as typed by a person, a kick-off aside, and each answer a person picked or typed in an AskUserQuestion dialog, a `Pick`; with TERMINAL only by rows a session in a
    terminal wrote, since a script types the prompts and picks of a `claude -p`, one that resumed such a session too."""
    found, asked = [], []
    try:
        lines = pathlib.Path(transcript or "").read_text(errors="replace").split("\n")  # never `splitlines`, which cuts a row at a U+2028 its text holds
    except OSError:
        return found
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if terminal and (not isinstance(row, dict) or row.get("entrypoint") != "cli"):
            continue
        content = (row.get("message") or {}).get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        asked += [block["id"] for block in blocks if block.get("name") == "AskUserQuestion" and isinstance(block.get("id"), str)]
        # a prompt typed while a turn runs is kept as a queued command, not as a user row
        queued = row.get("attachment") if isinstance(row.get("attachment"), dict) else {}
        if queued.get("type") == "queued_command" and queued.get("humanTurn") is True:  # relies on claude
            row, content = queued, queued.get("prompt")
        if (row.get("origin") or {}).get("kind") == "human":
            blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
            text = content if isinstance(content, str) else "".join(block["text"] for block in blocks if isinstance(block.get("text"), str))
            found += [] if text.startswith(kickoff("")) else [text]
        if any(block.get("tool_use_id") in asked for block in blocks):
            result = row.get("toolUseResult") if isinstance(row.get("toolUseResult"), dict) else {}
            answers = result.get("answers")  # relies on claude, as on `questions`
            for question, answer in answers.items() if isinstance(answers, dict) else ():
                found += [picked(pick, question, result.get("questions")) for pick in (answer if isinstance(answer, list) else [answer]) if isinstance(pick, str)]
    return found


def picked(answer, question, questions):
    """ANSWER to QUESTION as a `Pick`, its description read from QUESTIONS, the dialog as the transcript kept it."""
    pick = Pick(answer)
    for asked in questions if isinstance(questions, list) else ():
        for option in (asked.get("options") or () if isinstance(asked, dict) and asked.get("question") == question else ()):
            if isinstance(option, dict) and option.get("label") == answer and isinstance(option.get("description"), str):
                pick.description = option["description"]
    return pick


def dialog_region(screen):
    """The screen below its last rule, where Claude Code draws a dialog, so a dialog's words quoted above a menu are none; all of it with no rule."""
    lines = screen.splitlines()
    marks = [at for at, line in enumerate(lines) if line.startswith(("──", "▔▔"))]  # the second tops the background work dialog
    return "\n".join(lines[marks[-1] + 1:] if marks else lines)


def draft(screen):
    """The text typed in the prompt box, the lines between the last two rules, and not sent; its hints are drawn dim, which typed text never is. A box scrolled to blank rows gives its rule's `↑ 50 more`, one
    whose lower rule the pane cuts off and whose rows in sight are blank `cut off by the pane`. None with no box."""
    plain = lambda line: re.sub(r"\x1b\[[0-9;]*m", "", line)
    lines = screen.splitlines()
    marks = [at for at, line in enumerate(lines) if plain(line).startswith("──")]
    typed = lambda rows: re.sub(r"^❯.?", "", "\n".join(plain(re.sub(r"\x1b\[2m.*?\x1b\[0m", "", line)) for line in rows)).strip()
    if len(marks) < 2:  # a short pane shows a box's top rule with its prompt, if any, under it
        below = lines[marks[-1] + 1:] if marks else []
        cut = marks and (not plain("".join(below)).strip() or plain(below[0]).startswith("❯"))
        return (typed(below) or "cut off by the pane") if cut else None
    text = typed(lines[marks[-2] + 1:marks[-1]])
    hidden = re.search(r"[↑↓] \d+ more", "".join(plain(lines[at]) for at in marks[-2:]))  # typed lines scrolled out of the box
    return text or (hidden[0] if hidden else "")


# --- background work: a tool's record names what it started, a task notification what ended
RECORDED = {"Bash": "backgroundTaskId", "Monitor": "taskId", "Workflow": "taskId"}  # relies on claude
STARTED = {"Agent": r"^agentId: (\w+)", "SendMessage": r"\"resumedAgentId\":\s*\"(\w+)\""}  # relies on claude: `resumedAgentId`
KILLED = "<status>killed</status>"  # relies on claude: `killed`; a session that is closed tells it of each work it ran
ENDING = r"<status>(?:completed|failed|killed|stopped)</status>"
# a monitor's end told as an event with no status, by each notice of Claude Code's own that ends one, in the words of its own pattern for them
CLOSED = r"<task-id>(\w+)</task-id>\s*<summary>(?:(?!</summary>).)*</summary>\s*<event>\[(?:Monitor (?:stopped|timed out|expired)|Subscription (?:ended|stopped): |WebSocket (?:closed|error|upgrade rejected): |Dropped \d+-byte frame )"  # relies on claude: `Monitor stopped`, `Monitor timed out`, `Monitor expired`, `Subscription ended: `, `Subscription stopped: `, `WebSocket closed: `, `WebSocket error: `, `WebSocket upgrade rejected: `, `-byte frame `
# an agent that stops while its own background work runs is told as completed; it ends later by a notice or by a message of its own, its report,
# yet a resumed or named one may send neither after that notice, so its wait also expires
WAITING = "is waiting on its own background work</summary>"  # relies on claude: `is waiting on its own background work`
MESSAGE = r'^<agent-message from="(\w+)">'  # relies on claude: `<agent-message`
WAIT_SECONDS = 3600
TURN_ENDS = ("stop_hook_summary", "turn_duration")  # relies on claude
INTERRUPTED = "[Request interrupted by user"  # relies on claude
LIMIT_SECONDS = 12 * 3600  # a process older than this is a daemon a command left behind, no work
SYSTEM_SHELL = re.compile(r"/(?:usr/)?bin/(?:zsh|bash|sh)\b")
# a `run-criteria.py` run, never a shell whose command line only names it
CRITERIA_RUN = re.compile(r"(?:\S*/)?(?:uv run|[Pp]ython[\d.]*)(?: -\S+)* (?:\S*/)?run-criteria\.py(?: |$)")
HEARTBEAT = "/monitors/print-team-gaps.py"
# a heartbeat itself, never a shell or an editor whose command line only names its file
HEARTBEAT_RUN = re.compile(r"(?:\S*/)?(?:uv run|[Pp]ython[\d.]*)(?: -\S+)* \S*" + re.escape(HEARTBEAT) + " ")


def running_work(transcript, before=lambda record, running: None, called=None, until=None):
    """Ids of the background agents, commands, monitors and workflows a transcript started that no task notification has ended yet; BEFORE sees each record, then None,
    with the ids running until it, a heartbeat's left out, since it runs as long as its session. CALLED, a dict, is given what each id was started as, in that order,
    those the session's own end killed included and a heartbeat's left out. An agent's wait expires as of UNTIL, when an ended session last wrote, else of now."""
    running, waiting, tools, beating, heartbeats, over, asked, begun, killed = set(), {}, {}, set(), set(), set(), {}, {}, set()
    try:
        records = [record for line in open(transcript, errors="replace") if (record := kept_line(line))]  # its last line may be half written
    except OSError:
        return running
    # an `api-request-blob` replays old results, and a queue's `remove` an old notice, maybe of an agent resumed since; a message read mid-turn shows only there
    replayed = lambda record: record.get("operation") == "remove" and str(record.get("content")).startswith("<task-notification>")  # relies on claude: `queue-operation`
    for record in records:
        before(record, running - heartbeats)
        if record.get("type") not in ("user", "assistant", "queue-operation") or replayed(record):
            continue
        if record["type"] != "queue-operation":
            killed.clear()  # the session went on, so what was killed before was not killed by its end
        content = record.get("content") if record.get("type") == "queue-operation" else (record.get("message") or {}).get("content")
        if isinstance(content, str):  # a notification arrives as plain text, never inside a tool result
            ended = set(re.findall(CLOSED, content, re.S)) | (set(re.findall(MESSAGE, content, re.M)) & waiting.keys())
            for note in content.split("<task-notification>"):
                if re.search(ENDING, header := note.split("<summary>")[0]):
                    told = re.findall(r"<task-id>(\w+)</task-id>", header)
                    if KILLED in header and record["type"] == "queue-operation":
                        killed.update(told)
                    if WAITING in note.split("<result>")[0]:
                        waiting.update(dict.fromkeys(told, record.get("timestamp")))
                    else:
                        ended.update(told)
            running -= ended
            over |= ended
            for task in ended:
                waiting.pop(task, None)
            continue
        for block in (block for block in content or [] if isinstance(block, dict)):
            name = tools.get(block.get("tool_use_id"))
            said = said if isinstance(said := block.get("content"), str) else " ".join(item.get("text", "") for item in said or [] if isinstance(item, dict))
            if block.get("type") == "tool_use":
                tools[block.get("id")] = block.get("name")
                asked[block.get("id")] = (block.get("input") or {}).get("description") or block.get("name")
                if HEARTBEAT in str((block.get("input") or {}).get("command")):
                    beating.add(block.get("id"))
                running.discard((block.get("input") or {}).get("task_id") if block.get("name") == "TaskStop" else None)
            elif name in RECORDED and isinstance(result := record.get("toolUseResult"), dict) and result.get(RECORDED[name]) not in (None, "", *over):  # the end of a quick one is told before its start
                running.add(result[RECORDED[name]])
                begun[result[RECORDED[name]]] = block["tool_use_id"]
                if block["tool_use_id"] in beating:
                    heartbeats.add(result[RECORDED[name]])
            # a foreground agent's result names its id too, but it has ended and no notification follows
            elif name in STARTED and not (isinstance(result := record.get("toolUseResult"), dict) and result.get("status") == "completed") \
                    and (found := re.search(STARTED[name], said, re.M)):
                running.add(found.group(1))
                begun.setdefault(found.group(1), block["tool_use_id"])  # an agent resumed by a message keeps its first name
                waiting.pop(found.group(1), None)
    left = running - {task for task, since in waiting.items() if since and (until or time.time()) - rules.parse_time(since).timestamp() > WAIT_SECONDS}
    before(None, left - heartbeats)
    if called is not None:
        called.update({task: asked[call] for task, call in begun.items() if task in (left | killed) - heartbeats})
    return left


def background(session_id):
    """Whether a session waits on background work its transcript shows running, while its status reads idle."""
    return bool((transcript := transcript_of(session_id)) and running_work(transcript))


def activity(transcript):
    """[(since, state)] of a session, oldest first, SINCE in seconds since the epoch: `worked` in a turn, `waited` out of one while its background work ran, `idle` when neither.
    A turn runs from the message a reply answers, since a command, a compaction or a doubled notice gets none, to its end or an error, after which, as at a usage limit, no end may follow.
    A turn that waits on a command of its own counts as worked, so what these sum to is approximate."""
    found, turn, last, asked = [], False, None, 0

    def before(record, running):
        nonlocal turn, last, asked
        if record and (not record.get("timestamp") or record.get("isSidechain")):  # relies on claude
            return
        if last is not None:
            found.append((last, "worked" if turn else "waited" if running else "idle"))
        if not record:
            return
        last = max(last or 0, rules.parse_time(record["timestamp"]).timestamp())
        content = str((record.get("message") or {}).get("content"))
        if record.get("subtype") in TURN_ENDS or record.get("isApiErrorMessage") or INTERRUPTED in content[:80]:  # relies on claude: `isApiErrorMessage`
            turn = False
        elif record.get("type") == "user":
            asked = len(found)
        elif record.get("type") == "assistant" and not turn:
            found[asked:], turn = [(since, "worked") for since, _ in found[asked:]], True
    running_work(transcript, before)
    return found


def spent(steps, start, end, redone=None):
    """{state: its seconds between START and END} of the `activity` STEPS, the last of which goes on to END. With the spans REDONE, a second of a turn or a wait inside one of them counts
    as `redo` instead, a state only they give; spans that overlap count once."""
    found = dict.fromkeys(("worked", "waited", "idle", *(() if redone is None else ("redo",))), 0.0)
    for (since, state), (until, _) in zip(steps, [*steps[1:], (end, None)]):
        low, high, again = max(since, start), min(until, end), 0.0
        at = low  # how far the spans are counted, so two that overlap count once
        for begin, stop in sorted(redone or ()) if state != "idle" else ():
            again, at = again + max(0.0, min(high, stop) - max(at, begin)), max(at, min(high, stop))
        found[state] += max(0.0, high - low) - again
        if again:
            found["redo"] += again
    return found


def elapsed_seconds(elapsed):
    """The seconds of a `ps` time, `[[dd-]hh:]mm:ss[.ss]`."""
    days, _, clock = elapsed.rpartition("-")
    return int(days or 0) * 86400 + sum(float(field) * 60 ** place for place, field in enumerate(reversed(clock.split(":"))))


def runs(session_ids):
    """Per session id, each process tree it runs as (root pid, command, CPU seconds of the tree and its group, its oldest `run-criteria.py` as (seconds, command)
    or None, the root's age in seconds); the heartbeat, a server Claude Code keeps (no process in its tree has a tool call's CLAUDE_CODE_EXECPATH) and an old daemon are no runs."""
    listing = shell.run(["ps", "-E", "-ww", "-A", "-o", "pid=,ppid=,pgid=,etime=,time=,command="], capture_output=True).stdout.decode(errors="replace")
    processes, group_of, children = {}, {}, {}
    for fields in (line.split(None, 5) for line in listing.split("\n")):
        if len(fields) == 6 and all(field.isdigit() for field in fields[:3]) and re.fullmatch(r"(\d+-)?(\d+:)?\d+:\d+", fields[3]) and re.fullmatch(r"[\d:.]+", fields[4]):
            processes[int(fields[0])] = (int(fields[1]), elapsed_seconds(fields[3]), elapsed_seconds(fields[4]), fields[5])
            group_of[int(fields[0])] = int(fields[2])
    for pid, (parent, *_) in processes.items():
        children.setdefault(parent, []).append(pid)

    def tree(pid):
        found = [pid]
        for member in found:  # by no recursion, which a runaway chain of processes would end
            found += children.get(member, [])
        return found
    owner = {pid: next((sid for sid in session_ids if sid and f" CLAUDE_CODE_SESSION_ID={sid}" in command), None) for pid, (*_, command) in processes.items()}
    for pid, (parent, *_) in processes.items():  # a system shell shows no environment, so it takes its child's session, or a pipeline's stages would each be a run
        if parent in processes and SYSTEM_SHELL.match(processes[parent][3]):
            owner[parent] = owner[parent] or owner[pid]

    def served(pid):
        while pid in processes:
            parent = processes[pid][0]
            if is_claude(processes.get(parent, ("",))[-1].split(" ", 1)[0]):
                return not any(f" CLAUDE_PID={parent} " in (line := processes[member][3] + " ") and " CLAUDE_CODE_EXECPATH=" in line for member in tree(pid))
            pid = parent

    def beats(pid):
        """Whether PID is a heartbeat, or a shell that runs nothing but one, read from what runs, since the shell's own line only names it in quotes."""
        while SYSTEM_SHELL.match(processes[pid][3]) and len(below := children.get(pid, [])) == 1:
            pid = below[0]
        return bool(HEARTBEAT_RUN.match(processes[pid][3] + " "))
    found = {sid: [] for sid in session_ids}
    shown = lambda command: re.sub(r"\S*/", "", re.sub(r" [A-Z][A-Z0-9_]*=.*", "", command))[:100]
    for pid, (parent, age, _, command) in processes.items():
        if owner[pid] is None or owner.get(parent) == owner[pid] or served(pid):
            continue
        if beats(pid):
            continue
        members = tree(pid)
        criteria = max(((processes[member][1], shown(processes[member][3])) for member in members if CRITERIA_RUN.match(processes[member][3])), default=None)
        if age < LIMIT_SECONDS or criteria:  # a pipeline's stages share their call's process group, so a stage waiting on a busy one is no stuck run
            found[owner[pid]].append((pid, shown(command), sum(processes[member][2] for member in set(members) | {member for member, group in group_of.items() if group == group_of[pid]}), criteria, age))
    return found


def without_heartbeat(session_ids):
    """Those of SESSION_IDS for which no heartbeat runs, so a board write wakes them by nothing."""
    listing = shell.run(["ps", "-E", "-ww", "-A", "-o", "command="], capture_output=True).stdout.decode(errors="replace").split("\n")
    beats = [line + " " for line in listing if HEARTBEAT_RUN.match(line)]
    return [sid for sid in session_ids if not any(f" CLAUDE_CODE_SESSION_ID={sid} " in line for line in beats)]


def remote_control(session_id):
    """Whether the live session record of SESSION_ID names a bridge session, which Claude Code writes while Remote Control is connected."""
    return bool(session_id) and any(record.get("bridgeSessionId") for record in live_records() if record.get("sessionId") == session_id)  # relies on claude


def transcripts(folder=None, since=0.0):
    """The transcripts, subagents' too, written to after SINCE, of every session, or of those that started in FOLDER or below it."""
    root = shell.config_folder() / "projects"
    filed = re.sub(r"[^A-Za-z0-9]", "-", str(folder)) if folder else ""  # the name Claude Code gives the folder of its transcripts; relies on claude
    found = []
    for project in root.glob("*") if root.is_dir() else ():
        if project.name == filed or project.name.startswith(filed + "-") or not filed:
            for path in project.rglob("*.jsonl"):
                try:
                    found += [path] if path.stat().st_mtime > since else []
                except OSError:  # it went while the folder was read
                    pass
    return found


def replies(paths, since=0.0):
    """{reply id: (when, its model, its tokens as (input, cache read, five-minute write, hour write, output))} of PATHS after SINCE, each reply once, since a transcript holds a record per block of it
    and a resumed session repeats the earlier ones."""
    found = {}
    for path in paths:
        try:
            lines = open(path, errors="replace")
        except OSError:
            continue
        with lines:
            for line in lines:
                if '"usage"' not in line:
                    continue
                record = kept_line(line)
                message = record.get("message")
                usage = isinstance(message, dict) and message.get("usage")  # relies on claude: `usage` and its names below
                if record.get("type") != "assistant" or not usage or not record.get("timestamp"):
                    continue
                at = rules.parse_time(record["timestamp"]).timestamp()
                if at > since:
                    written = usage.get("cache_creation") or {}
                    hour = written.get("ephemeral_1h_input_tokens") or 0
                    found[message.get("id")] = at, message.get("model") or "", (usage.get("input_tokens") or 0, usage.get("cache_read_input_tokens") or 0,
                                                                                (usage.get("cache_creation_input_tokens") or 0) - hour, hour, usage.get("output_tokens") or 0)
    return found


@dataclasses.dataclass(frozen=True)
class Session:
    """A session by its `id`, `transcript` and when it last `wrote`, in seconds, and the one that wrote before it under its name; what only a transcript tells is read when asked."""
    id: str
    transcript: pathlib.Path
    wrote: float
    earlier: Session = None

    @functools.cached_property
    def folder(self):
        """The folder it started in, None when its transcript names none."""
        with open(self.transcript, errors="replace") as lines:
            return next((folder for line in lines if (folder := kept_line(line).get("cwd"))), None)

    @functools.cached_property
    def told(self):
        """(model, effort, the manager a worker's kick-off names), each None when its transcript and the ones before it, as before a `/clear`, do not say it."""
        named = effort = manager = None
        with open(self.transcript, errors="replace") as lines:
            for line in lines:
                if '"effort"' in line:
                    record = kept_line(line)
                    if record.get("effort") and (record.get("message") or {}).get("model", "").startswith("claude-"):  # an error's reply names no model
                        named, effort = record["message"]["model"], record["effort"]
                if manager is None and KICKED_OFF.search(line):  # a file it read may quote another's kick-off, so only a message that opens with one counts
                    record = kept_line(line)  # one typed while a turn ran is kept as a queued command
                    found = KICKED_OFF.match(str((record.get("message") or {}).get("content") or (record.get("attachment") or {}).get("prompt")))
                    manager = found and found[1].removesuffix("-next")
        own = named, effort, manager
        return tuple(mine or before for mine, before in zip(own, self.earlier.told)) if self.earlier and None in own else own

    @functools.cached_property
    def ending(self):
        """How it ended, as an `Ending`."""
        began, cut_off, stopped = None, None, None
        with open(self.transcript, errors="replace") as lines:
            for record in (kept_line(line) for line in lines if not line.startswith('{"type":"api-request')):
                began, content = began or record.get("timestamp"), str((record.get("message") or {}).get("content"))
                if record.get("isCompactSummary") or record.get("isSidechain") or record.get("isMeta") or content.startswith(LOCAL):  # relies on claude
                    continue
                elif INTERRUPTED in content[:80]:
                    cut_off, stopped = None, record.get("timestamp")
                elif record.get("subtype") in TURN_ENDS:  # an error's turn may be told ended too, after the error
                    cut_off = None if cut_off == NEVER_ENDED else cut_off
                elif record.get("isApiErrorMessage"):
                    cut_off = "an error, such as a usage limit, cut its last turn off"
                elif record.get("type") in ("user", "assistant"):
                    cut_off, stopped = NEVER_ENDED, None
        work = {}
        running_work(self.transcript, called=work, until=self.wrote)
        return Ending(began, cut_off or ("its background work still ran" if work else None), stopped, tuple(work.values()))

    model = property(lambda self: self.told[0])
    effort = property(lambda self: self.told[1])
    manager = property(lambda self: self.told[2])


Ending = collections.namedtuple("Ending", "began cut_off stopped died")  # `stopped` is when a person last ended its turn by Esc with nothing after, `died` what each background work it left was started as, `cut_off` why it ended in the middle of its work, each None for none
NEVER_ENDED = "its last turn never ended"
LOCAL = ("<command-name>", "<local-command-")  # relies on claude: `<command-name>`, `<local-command-`; what a person ran in the terminal, such as `/exit`, which no turn answers
KICKED_OFF = re.compile(re.escape(kickoff("worker ")) + r"\S+ manager ([\w-]+)")


def kept_line(line):
    try:
        record = json.loads(line)
    except ValueError:
        return {}
    return record if isinstance(record, dict) else {}


def inside(folder, root):
    """Whether FOLDER, a session's, is of the checkout ROOT's repository, a worktree of it anywhere included and another one nested in it not; a folder that is gone goes by its
    path; each is for a ROOT of None, a call outside a repository."""
    if root is None or not folder:
        return root is None
    folder, root = pathlib.Path(folder), pathlib.Path(root)
    nearest = next((each for each in (folder, *folder.parents) if (each / ".git").exists()), None)
    if nearest is None or nearest == root:
        return root in (folder, *folder.parents)
    return shell.asked_common_folder(nearest) == shell.asked_common_folder(root)


def last_sessions(root):
    """{name: the `Session` that wrote last under it} of the checkout ROOT, since each repository may have a worker of one name, by the names `keep_started` and `record_name` kept."""
    filed = {path.stem: path for path in (shell.config_folder() / "projects").glob("*/*.jsonl")}
    named = [(kept(path).get("name"), filed.get(path.stem)) for path in names_folder().glob("*.json")]
    found = {}
    for wrote, name, transcript in sorted((transcript.stat().st_mtime, name, transcript) for name, transcript in named if name and transcript):
        each = Session(transcript.stem, transcript, wrote, found.get(name))
        if inside(each.folder, root):
            found[name] = each
    return found


def session(session_id):
    """The `Session` SESSION_ID, None when no transcript tells it."""
    transcript = transcript_of(session_id)
    return Session(session_id, transcript, transcript.stat().st_mtime) if transcript else None


Process = collections.namedtuple("Process", "pid words session folder")  # a `claude` alive now: `session` and `folder` as Claude Code's own record of it names them, None before it wrote one


def processes():
    listed = shell.run(["ps", "-ww", "-A", "-o", "pid=,command="], capture_output=True).stdout.decode(errors="replace").split("\n")
    words = {int(pid): command.split() for pid, _, command in (line.strip().partition(" ") for line in listed) if pid.isdigit()}
    records = {record.get("pid"): record for record in live_records()}
    return [Process(pid, called, records.get(pid, {}).get("sessionId"), records.get(pid, {}).get("cwd")) for pid, called in words.items()
            if called and is_claude(called[0])]


def kept_name(session_id):
    """The name kept for the session SESSION_ID, None when none is."""
    return kept(names_folder() / f"{session_id}.json").get("name")


def names_folder():
    return shell.config_folder() / "teamwork" / "session-names"


def keep_name(session_id, name, process):
    names_folder().mkdir(parents=True, exist_ok=True)
    (names_folder() / f"{session_id}.json").write_text(json.dumps({"name": name, "process": process}))


def kept(path):
    try:
        return kept_line(path.read_text())
    except OSError:
        return {}


def live_records():
    """What Claude Code keeps of each session's process, one of a killed process too."""
    return [kept(path) for path in (shell.config_folder() / "sessions").glob("*.json")]


def writer():
    """This session as a `model.Writer`: the name it was started with, else the one `record_name` kept for its id, never one a flag or a `/rename` gives,
    and what a person typed into it; a one-shot run is typed by the session that started it, never by a person."""
    session_id = own_id()
    name = started_name() or (kept_name(session_id) if session_id else None)
    return model.Writer(name, model.strict_role(name), tuple(typed(own_transcript())) if interactive() else ())


def typed_elsewhere(session_id):
    """What a person typed or picked in the team session SESSION_ID, whoever asks; nothing for a word that is no session's id, such as a path to a subagent's transcript, nor for a session kept under no
    team name, since any agent may start one with words of its own."""
    known = re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", session_id) and model.strict_role(kept_name(session_id))
    return tuple(typed(transcript_of(session_id), terminal=True)) if known else ()


def sessions_called(called):
    """The ids of the sessions kept under the name CALLED, the one that wrote last first, or CALLED alone when no name is kept so, as for an id."""
    found = [(transcript.stat().st_mtime, path.stem) for path in names_folder().glob("*.json") if kept(path).get("name") == called and (transcript := transcript_of(path.stem))]
    return [session_id for _, session_id in sorted(found, reverse=True)] or [called]


def record_name(name):
    """Keeps NAME as this session's name, with its process, so a later `/clear` carries it; ValueError when it would change the role it has."""
    had, role = writer().role, model.strict_role(name)
    if had and role != had:
        raise ValueError(f"this session is a {had}, and {name} would make it {'a ' + role if role else 'one of no role'}; a session keeps the role it started with")
    if session_id := own_id():
        keep_name(session_id, name, nearest()[0])


def keep_started(session_id, source):
    """Keeps the name this session was started with as SESSION_ID's at SOURCE, its SessionStart's, for a resume without `--name`: a compaction leaves a
    name kept already, and a `clear`, which gives a new id, takes its process's last, which a `rename` may have changed since the start."""
    if not session_id:
        return
    process = nearest()[0]
    name = kept_name(session_id) if source == "compact" else None
    if source == "clear":
        earlier = (kept(other) for other in sorted(names_folder().glob("*.json"), key=lambda other: other.stat().st_mtime, reverse=True))
        name = next((record.get("name") for record in earlier if process and record.get("process") == process), None)
    if name := name or started_name() or kept_name(session_id):  # written again at each start, so a later `clear` finds it by the process
        keep_name(session_id, name, process)


def steering(keys):
    return rules.steering(STEERING.read_text(), keys)


def tier_test():
    """The question that settles a worker's tier, as references/policy-manager.md asks it, or where to read it."""
    prose = (STEERING.parents[1] / "references" / "policy-manager.md").read_text()
    found = re.search(r"^- \*\*Test for a worker's tier\*\*: (.*?)(?: Record by .*)?$", prose, re.M)
    return found[1] if found else "answer the test for a worker's tier in references/policy-manager.md."


def steering_rows():
    return rules.steering_rows(STEERING.read_text())
