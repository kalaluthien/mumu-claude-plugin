"""herdr-core (`hc`) as the session port's adapter: each session is an hc terminal, and hc keeps no tabs or workspaces, so a session's layout lives in
its terminal's labels: `workspace` its team's workspace, `teamwork-name` its name, since hc renames no terminal, and `session` its Claude Code session
id, since hc shows none. A pane id and a tab id are both the terminal's address, such as `t4`."""
import json
import os
import re
import time
import uuid

import tool_call
from json_command import run

LOOK = "hc read {}"
EMPTY = "hc lists no terminal; run it inside hc."
NEEDS = ("hc",)
STATUSES = ("idle", "working", "blocked", "done")
# hc's error kinds, by the herdr error code the port's callers read
ERRORS = {"blocked": "agent_blocked", "not_found": "agent_not_found", "finished": "agent_pane_closed"}
NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,31}$")  # an hc name; a longer team name lives in its label only
# a place opened but not yet started, by its pane id, since hc makes a terminal only when it starts a program in it
_places = {}


def session_of(record):
    """A session as the port names its fields, from one `hc get --json` record."""
    labels = record["labels"]
    state = (record.get("status") or {}).get("state")
    status = state if state in STATUSES else None
    program = os.path.basename(record["argv"][0])
    return {"name": labels.get("teamwork-name") or record.get("name"), "agent": program, "pane_id": record.get("address"), "tab_id": record.get("address"),
            "workspace_id": labels.get("workspace", ""), "agent_status": status, "interactive_ready": status is not None,
            **({"agent_session": {"value": labels["session"]}} if labels.get("session") else {})}


def listed(*labels):
    """The live terminals as sessions, those holding each LABEL (`key=value`) when given; None when hc gave no list."""
    out = run("hc", "ls", *[word for label in labels for word in ("--label", label)], "--json")
    if out is None:
        return None
    return [session_of(run("hc", "get", row["address"], "--json")) for row in out.get("terminals", [])]


def sessions(session_id=None):
    """Every live session, and this one's own: its terminal's, unless that terminal runs another session, as a worker's child does."""
    found = listed() or []
    session_id = session_id or os.environ.get("CLAUDE_CODE_SESSION_ID")
    me = next((live for live in found if live.get("pane_id") == os.environ.get("HC_TERMINAL_ID")), {})
    return found, me if (me.get("agent_session") or {}).get("value") in (None, session_id) else {}


def live_names():
    """The names of the live sessions, or None when hc gave no list, such as outside hc."""
    found = listed()
    return None if found is None else {live["name"] for live in found}


def agent(name):
    """The live session NAME, found by its `teamwork-name` label."""
    return next(iter(listed(f"teamwork-name={name}") or []), None)


def target(pane):
    """The address hc takes for PANE, an address or a session's name."""
    return (agent(pane) or {}).get("pane_id") or pane


def screen(pane, **_):
    """The text the terminal shows; hc gives no colour codes, so a `styled` read gets the same text."""
    return tool_call.run(["hc", "read", target(pane)], capture_output=True, text=True).stdout


def tabs(*_):
    """None beyond the sessions: hc keeps no tab that outlives its terminal, so the live sessions already name every tab."""
    return []


def place(workspace, cwd):
    pane = f"new-{uuid.uuid4().hex}"
    _places[pane] = {"workspace": workspace, "cwd": cwd}
    return {"pane_id": pane, "tab_id": pane}


def open_tab(workspace, cwd, *_):
    return place(workspace, cwd)


def open_workspace(cwd, label):
    return place(label, cwd)


def rename(place, name):
    """Nothing: hc keeps no tab to label, and `name_session` names the terminal."""


def name_session(pane, name):
    """hc renames no terminal, so the name lives in its `teamwork-name` label."""
    if run("hc", "label", target(pane), "--json", f"teamwork-name={name}") is None:
        raise RuntimeError(f"hc label {pane} failed")


def start(name, pane, kind, argv, timeout):
    """Start KIND in a new terminal at the place PANE names, its session id fixed by `--session-id` and kept in the `session` label."""
    where = _places.pop(pane, {"workspace": "", "cwd": os.getcwd()})
    session_id = str(uuid.uuid4())
    labels = {"workspace": where["workspace"], "teamwork-name": name, "session": session_id}
    words = ["hc", "run", "--bg", "--no-parent", *(["--name", name] if NAME.match(name) else []), "--cwd", where["cwd"],
             *[word for key, value in labels.items() for word in ("--label", f"{key}={value}")], kind, "--session-id", session_id, *argv]
    process = tool_call.run(words, timeout, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError(f"hc run: {process.stderr.strip()}")


def prompt(pane, text):
    """None once hc took the text, else its error, as the herdr code the port's callers read, such as `agent_blocked` for a session at a dialog."""
    process = tool_call.run(["hc", "send", target(pane), text], capture_output=True, text=True)
    if not process.returncode:
        return None
    kind = json.loads(process.stderr)["error"]["kind"]
    return ERRORS.get(kind, kind)


def send_keys(pane, *keys):
    run("hc", "keys", target(pane), "--json", *keys)


def answer(pane, choice):
    if run("hc", "keys", target(pane), "--json", choice) is None:
        raise RuntimeError(f"hc keys {pane} {choice} failed")


def wait_idle(name, timeout):
    """Whether the session reached `idle` or `done` within TIMEOUT seconds."""
    deadline = time.time() + timeout
    while (agent(name) or {}).get("agent_status") not in ("idle", "done"):
        if time.time() >= deadline:
            return False
        time.sleep(1)
    return True


def close(session):
    """The session's terminals, found again by its name, the one its program left finished included: killed and removed, or None, closing nothing,
    when hc holds none by that name."""
    rows = (run("hc", "ls", "--all", "--label", f"teamwork-name={session['name']}", "--json") or {}).get("terminals", [])
    for row in rows:
        run("hc", "kill", row["address"], "--json")  # a finished terminal takes the kill as done
        run("hc", "rm", row["address"], "--json")
    return "terminal" if rows else None
