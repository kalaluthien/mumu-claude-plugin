"""The session port, herdr: each session is a herdr agent in a pane, shown by a tab, a team's tabs sharing one workspace. A session is a dict with `name`,
`agent` (its kind), `pane_id`, `tab_id`, `workspace_id`, `agent_status` (`idle`, `working`, `blocked` or `done`) and `interactive_ready`. A `pane` argument
may be a session's name, which herdr resolves on each call, since it may move the pane. A write herdr refuses raises RuntimeError."""
import json
import os
import pathlib
import time

import agent as coding_agent
import model
import rules
import shell
import turns

LOOK = "herdr pane read {}"
EMPTY = "herdr lists no agent; run it inside herdr."
NEEDS = ("herdr",)
POLL, SEEN = 1.0, 10.0  # how long a taken prompt may take to show
START_WAIT = (3.001, 300)  # the shortest and the longest wait `herdr agent start --timeout` takes
LIVE_SECONDS = 2.0  # how long `live_names` reuses a list
_latest = {"at": None, "statuses": None}


def sessions(session_id=None):
    """(every live agent, this session's own): the one herdr lists with its session id, since herdr may move a pane; else its pane's, unless that pane runs
    another session, as a worker's child does."""
    listed = remember(shell.run_json("herdr", "agent", "list"))
    session_id = session_id or coding_agent.own_id()
    by_id = next((live for live in listed if session_id and (live.get("agent_session") or {}).get("value") == session_id), None)
    if by_id:
        return listed, by_id
    me = next((live for live in listed if live.get("pane_id") == os.environ.get("HERDR_PANE_ID")), {})
    return listed, me if not session_id or (me.get("agent_session") or {}).get("value") in (None, "", session_id) else {}


def remember(out):
    listed = (out or {}).get("result", {}).get("agents", [])
    _latest.update(at=time.monotonic(), statuses=None if out is None else {live["name"]: live.get("agent_status") or "" for live in listed if live.get("name")})
    return listed


def live_names():
    """The live agents' names, each with its `agent_status`, or None when herdr gave no list, such as outside herdr."""
    if _latest["at"] is None or time.monotonic() - _latest["at"] > LIVE_SECONDS:
        try:
            remember(shell.run_json("herdr", "agent", "list"))
        except RuntimeError:
            remember(None)
    return _latest["statuses"]


def folders():
    """The folders the live agents stand in, and those a running `claude` that herdr may not list started in; None when herdr gave no list."""
    try:
        listed = sessions()[0]
    except RuntimeError:
        return None
    if _latest["statuses"] is None:
        return None
    return [pathlib.Path(folder).resolve() for folder in (*(live.get(key) for live in listed for key in ("cwd", "foreground_cwd")), *(each.folder for each in coding_agent.processes())) if folder]


def agent(name):
    return next((live for live in sessions()[0] if live.get("name") == name), None)


def screen(pane, styled=False):
    return shell.run(["herdr", "agent", "read", pane, "--source", "visible", *(["--ansi"] if styled else [])], capture_output=True, text=True).stdout


def tabs(workspace):
    return (shell.run_json("herdr", "tab", "list", "--workspace", workspace) or {}).get("result", {}).get("tabs", [])


def panes():
    """Every pane, with an agent or not; None when herdr gave no list."""
    out = shell.run_json("herdr", "pane", "list")
    return None if out is None else out.get("result", {}).get("panes", [])


def herdr(*argv):
    out = shell.run_json("herdr", *argv)
    if out is None:
        raise RuntimeError(f"herdr {' '.join(argv[:2])} failed")
    return out["result"]


def open_tab(workspace, cwd, label):
    return herdr("tab", "create", "--workspace", workspace, "--cwd", cwd, "--label", label, "--no-focus")["root_pane"]


def open_workspace(cwd, label):
    return herdr("workspace", "create", "--cwd", cwd, "--label", label, "--no-focus")["root_pane"]


def rename(place, name):
    shell.run_json("herdr", "tab", "rename", place["tab_id"], name)
    shell.run_json("herdr", "pane", "rename", place["pane_id"], name)


def name_session(pane, name):
    herdr("agent", "rename", pane, name)


def start(name, pane, kind, argv, timeout):
    deadline = time.time() + timeout
    limit = str(int(min(max(timeout, START_WAIT[0]), START_WAIT[1]) * 1000))
    while True:
        process = shell.run(["herdr", "agent", "start", name, "--kind", kind, "--pane", pane, "--timeout", limit, "--", *argv], int(limit) / 1000, capture_output=True, text=True)
        out = process.stdout + process.stderr
        if not process.returncode or '"agent_not_ready"' in out:  # not ready: the trust dialog holds it
            return
        if '"agent_pane_busy"' not in out or time.time() >= deadline:  # busy: the shell is still starting
            raise RuntimeError(f"herdr agent start: {out.strip()}")
        time.sleep(POLL)


def prompt(pane, text):
    """None once herdr took the text, else its error code, such as `agent_blocked`."""
    process = shell.run(["herdr", "agent", "prompt", pane, text], capture_output=True, text=True)
    if not process.returncode:
        return None
    try:
        return json.loads(process.stdout)["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return (process.stderr or process.stdout).strip() or f"exit {process.returncode}"


def send_keys(pane, *keys):
    shell.run_json("herdr", "agent", "send-keys", pane, *keys)


def answer(pane, choice):
    herdr("pane", "send-text", pane, choice)  # send-keys Enter leaves the prompt open


def find(name):
    """The live session NAME, {} when herdr answers and lists none, or None when it gives no list, as while it restarts, which tells nothing of NAME."""
    found = agent(name)
    return found or (None if _latest["statuses"] is None else {})


def close(session):
    """Closes the pane that ran SESSION, found in one fresh `pane list` by its terminal id, which a move keeps and a restarted herdr gives anew, while it numbers
    panes from 1 again and may restore a label: only that pane while another shares its tab, else its tab, or its workspace when that tab is its last;
    which it closed, "" when no pane is that one any more, or None when herdr did not answer."""
    if (listed := panes()) is None:
        return None
    target = next((pane for pane in listed if pane.get("terminal_id") and pane["terminal_id"] == session.get("terminal_id")), None)
    if target is None:
        return ""
    others = [pane for pane in listed if pane.get("workspace_id") == target["workspace_id"] and pane.get("pane_id") != target["pane_id"]]
    kind = "pane" if any(pane.get("tab_id") == target["tab_id"] for pane in others) else "tab" if others else "workspace"
    return None if shell.run_json("herdr", kind, "close", target[f"{kind}_id"]) is None else kind  # relies on herdr: `pane close`, `tab close`, `workspace close`


def own():
    """(the live sessions, this one's own), the own {} unless its name ends in a role and this session was started or renamed as it, since herdr names
    a pane's session after the pane, so a `claude -p` run there would act as its worker."""
    listed, me = sessions()
    return listed, me if model.role_of(me.get("name")) and coding_agent.named(me.get("name"), coding_agent.own_transcript()) else {}


def own_interactive():
    """(the live sessions, this one's own), the own {} unless a person types into this session."""
    listed, me = sessions()
    return listed, me if coding_agent.interactive() else {}


def own_name():
    name = sessions()[1].get("name")
    return name if coding_agent.named(name, coding_agent.own_transcript()) else None


def labels(me, listed, scoped):
    """The tab labels of each workspace the manager ME's routing reads: its own, and every listed one unless SCOPED."""
    workspaces = {me.get("workspace_id", "")} | (set() if scoped else {session.get("workspace_id") for session in listed})
    return {workspace: [tab.get("label") for tab in tabs(workspace)] for workspace in workspaces}


def team_live(me, listed, scoped, feed):
    """What the manager ME's heartbeat reads of its team now, as `rules.manager_gaps` takes it."""
    team = rules.members(me, listed)
    by_name = {session.get("name"): session for session in listed}
    session_of = {name: (by_name[name].get("agent_session") or {}).get("value") for name in team}
    stopped = lambda name: (last := coding_agent.session(session_of[name])) and last.ending.stopped
    return {"labels": labels(me, listed, scoped),
            "stopped": {name: stopped(name) for name in team if by_name[name].get("agent_status") in ("idle", "done")},
            "screens": {name: screen(by_name[name].get("pane_id")) for name in team if by_name[name].get("agent_status") == "blocked"},
            "background": {name: coding_agent.background(session_of[name]) for name in team
                           if by_name[name].get("agent_status") in ("idle", "done")},
            "runs": coding_agent.runs(list(session_of.values())), "turns": turns.under_way(),
            "push": bool(feed) and coding_agent.remote_control((me.get("agent_session") or {}).get("value"))}


def hours_spent(listed, names, hours, redone=None):
    """{name: its seconds by state, as `agent.spent` gives them, over the last HOURS} for each of NAMES whose transcript of its running session is found; REDONE, {name: spans}, adds the state `redo`."""
    sessions, now = {each.get("name"): (each.get("agent_session") or {}).get("value") for each in listed}, time.time()
    found = {name: coding_agent.transcript_of(sessions.get(name)) for name in names}
    return {name: coding_agent.spent(coding_agent.activity(transcript), now - hours * 3600, now, None if redone is None else redone.get(name, ())) for name, transcript in found.items() if transcript}


def teams(listed):
    """The name of the manager each session of LISTED works for, by its name: the one of its workspace, a manager's own for itself."""
    managers = {each.get("workspace_id"): each["name"] for each in listed if model.role_of(each.get("name")) == model.Role.MANAGER}
    return {each["name"]: managers[each.get("workspace_id")] for each in listed if each.get("name") and each.get("workspace_id") in managers}


def tell_refusal(name, live):
    """Why NAME, whose herdr row is LIVE, cannot be told through herdr: it is not live, or its kind has its own message adapter; else None."""
    if not live:
        return "not live"
    return f"a {coding_agent.KIND} session; tell it by {coding_agent.TELL} to {name}" if live.get("agent") == coding_agent.KIND else None


def tell(name, text, timeout):
    """(delivered, how): the text typed once the session is idle or done, since herdr queues nothing; `after its turn`, `after <n> retries`, or why not."""
    if not text.strip():  # it shows on every screen, so the confirm would pass
        return False, "the text is empty"
    deadline, retries, waited = time.time() + timeout, 0, False
    while True:
        live = agent(name)
        if reason := tell_refusal(name, live):
            return False, reason
        if live.get("agent_status") not in ("idle", "done"):
            waited = True
            # a session that finished a turn is `done`, for which `--until idle` alone never returns
            argv = ["herdr", "agent", "wait", name, "--until", "idle", "--until", "done", "--timeout", str(int(max(deadline - time.time(), 0) * 1000))]
            if shell.run(argv, max(deadline - time.time(), 0), capture_output=True).returncode:
                status = (agent(name) or {}).get("agent_status")
                return False, f"{'blocked at a tool prompt' if status == 'blocked' else f'still {status}'} after {timeout:g}s"
            continue
        error = prompt(name, text)
        if error == "agent_blocked" and time.time() < deadline:  # it reached a tool prompt between the read and the send
            retries += 1
            time.sleep(POLL)
            continue
        if error:
            return False, error
        end = time.time() + SEEN
        while (agent(name) or {}).get("agent_status") != "working" and text[:40] not in screen(name):
            if time.time() >= end:
                return False, "sent, but the session never showed it"
            time.sleep(POLL)
        return True, f"after {retries} {'retry' if retries == 1 else 'retries'}" if retries else "after its turn" if waited else ""
