"""Claude Code as the agent port's adapter."""
import json
import os
import pathlib
import re

import claude_config
import tool_call

KIND = "claude"
# claude.ai connectors (Gmail, Drive, Notion...) serve no teamwork role, and their tool list costs ~5k tokens every turn
SETTINGS = {"disableClaudeAiConnectors": True}
# every call re-reads the whole context, which Claude Code lets grow far before it compacts; a worker follows the owner's window,
# else this one, so it compacts where the owner chose
DEFAULT_COMPACT_WINDOW = 250000
# Each tool off is a choice, since each description costs ~2-11k tokens every turn; subagents get only their session's tools (code.claude.com/docs/en/sub-agents):
# - manager: Artifact off, it publishes nothing; Workflow off, it orchestrates by hand
# - worker: AskUserQuestion off, it asks the owner through its manager; Artifact off, unless its manager passes --allow Artifact for a root task that publishes a page
# - sentinel: the worker's tools off, and Agent and Workflow too, since it repeats one duty and needs no helper
# - judge, a general-purpose subagent of a worker: the worker's tools; judge.md's steps use Read, Bash, and Write for scratchpad tests, and the plugin may ship no agent to narrow it
TOOLS_OFF = {"worker": "Artifact,AskUserQuestion", "manager": "Artifact,Workflow", "sentinel": "Agent,Artifact,AskUserQuestion,Workflow"}
TRUST = ("Yes, I trust this folder", ("down", "enter"))
EXIT = "/exit"
TELL = "SendMessage"  # how a session of this kind is told; herdr typing reaches it only once its turn ends, so a sender waits
# Claude Code may ask these on /exit; each key is the answer that exits without saving anything
DIALOGS = [
    ("Background work is running", "enter"),  # first option: Exit
    ("unsent feedback draft", "esc"),  # Esc to discard and exit
    ("d to discard", "d"),  # the drafts list, reached by Enter
    ("No feedback drafts queued", "esc"),  # the empty panel after `d`
]


def worker_settings():
    """SETTINGS with the autoCompactWindow of the user settings file, else DEFAULT_COMPACT_WINDOW when it is unset, missing or unreadable."""
    try:
        window = json.loads((claude_config.folder() / "settings.json").read_text()).get("autoCompactWindow")
    except (OSError, ValueError, AttributeError):
        window = None
    return {**SETTINGS, "autoCompactWindow": window if isinstance(window, int) and not isinstance(window, bool) else DEFAULT_COMPACT_WINDOW}


def command(name, plugin_folder, model, effort, off, channels=()):
    return ["--name", name, "--plugin-dir", plugin_folder, "--model", model, "--effort", effort,
            "--settings", json.dumps(worker_settings() if name.endswith("-worker") else SETTINGS), *(["--disallowedTools", ",".join(off)] if off else []),
            *(["--channels", *channels] if channels else [])]


def named(name, transcript):
    """Whether the session running this process was started or renamed as NAME: the nearest `claude` above it was started with `--name NAME`,
    or its TRANSCRIPT's last title is NAME, so a `claude -p` started in a named session's pane, which herdr then records as that pane's session, takes no name."""
    return bool(name) and (started_name() == name or last_title(transcript) == name)


def own_id():
    """The session id of the session running this process; None outside one."""
    return os.environ.get("CLAUDE_CODE_SESSION_ID")


def own_transcript():
    """The transcript of the session running this process, found by its session id under the config folder; None when there is none."""
    session_id = own_id()
    try:
        return next(iter(sorted(claude_config.folder().glob(f"projects/*/{session_id}.jsonl"))), None) if session_id else None
    except OSError:
        return None


def nearest_claude():
    """The words of the command line of the nearest `claude` process above this one; None when there is none."""
    return nearest()[1]


def process_id():
    """The pid of that process, which a `/clear` keeps while it changes the session id; None when there is none."""
    return nearest()[0]


def nearest():
    listed = tool_call.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True).stdout.decode(errors="replace").split("\n")  # text mode or `splitlines` would cut a command line at a CR or form feed
    rows = (re.match(r"\s*([0-9]+)\s+([0-9]+)\s+(\S.*)", line) for line in listed)
    processes = {int(row[1]): (int(row[2]), row[3].split()) for row in rows if row}  # a line of another shape is the rest of a command line holding a newline
    at = os.getppid()
    while at in processes and at > 1:
        parent, words = processes[at]
        if os.path.basename(words[0]) == KIND:
            return at, words
        at = parent
    return None, None


def started_name():
    """The `--name` of the nearest `claude` process above this one; None when there is none, or it was started without one."""
    words = nearest_claude() or []
    return next((value for option, value in zip(words, words[1:]) if option == "--name"), None)


def interactive():
    """Whether the nearest `claude` process above this one is a session a person types into, not a `claude -p` run."""
    words = nearest_claude()
    return words is not None and not {"-p", "--print"} & set(words)


def last_title(transcript):
    """The name Claude Code last recorded in TRANSCRIPT, by `--name` or `/rename`; None before the file exists, as at a session's start."""
    try:
        titles = [line for line in pathlib.Path(transcript or "").read_text(errors="replace").splitlines() if line.startswith('{"type":"custom-title"')]
    except OSError:
        return None
    return titles and json.loads(titles[-1]).get("customTitle") or None


def typed(transcript):
    """The prompts TRANSCRIPT marks as typed by a person (`origin.kind` `human`), oldest first, without a kick-off, which herdr types for the
    session that started this one and the transcript marks as typed too, and each answer a person picked or typed in an AskUserQuestion dialog,
    its result's `answers`, a multiple pick a list; a message from another session is `peer`, never `human`, and the dialog's questions and options are the session's own."""
    found, asked = [], []
    try:
        lines = pathlib.Path(transcript or "").read_text(errors="replace").splitlines()
    except OSError:
        return found
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        content = (row.get("message") or {}).get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        asked += [block["id"] for block in blocks if block.get("name") == "AskUserQuestion" and isinstance(block.get("id"), str)]
        if (row.get("origin") or {}).get("kind") == "human":
            text = content if isinstance(content, str) else "".join(block.get("text", "") for block in blocks)
            if not text.startswith(kickoff("")):
                found.append(text)
        if any(block.get("tool_use_id") in asked for block in blocks):
            result = row.get("toolUseResult")
            answers = result.get("answers") if isinstance(result, dict) else None
            for answer in answers.values() if isinstance(answers, dict) else ():
                found.extend(pick for pick in (answer if isinstance(answer, list) else [answer]) if isinstance(pick, str))
    return found


def kickoff(args):
    return f"Run the teamwork:kick-off skill with these arguments: {args}"  # model-only: a typed /teamwork:kick-off is refused


def draft(screen):
    """The box is the lines between the last two rules; its hints, such as `Press up to edit queued messages`, are drawn dim, which typed text never is.
    The box pads each line with spaces, so a draft of only spaces reads as empty."""
    plain = lambda line: re.sub(r"\x1b\[[0-9;]*m", "", line)
    lines = screen.splitlines()
    rules = [at for at, line in enumerate(lines) if plain(line).startswith("──")]
    if len(rules) < 2:
        return None
    box = [plain(re.sub(r"\x1b\[2m.*?\x1b\[0m", "", line)) for line in lines[rules[-2] + 1:rules[-1]]]
    return re.sub(r"^❯.?", "", "\n".join(box)).strip()
