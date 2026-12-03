#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Rename this session to <name> in herdr (tab, pane, agent) and in Claude Code (a `/rename` prompt), then read the name Claude Code
recorded from the session's transcript and send the prompt again, only while the prompt box is empty, until it is exactly <name>; print `renamed to <name>`, or
`not renamed to <name>: <reason>` and exit 1, as for a name of another role than the session's. The name is kept as the session's own for the board's
writes, which read it, not a later `/rename`. A typed prompt can land garbled, such as `teamwork-manager teamwork-`, so one send is not proof.

usage: rename-session.py <name>"""
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[6] / "lib"))
import agent  # noqa: E402
import board_writers  # noqa: E402
import claude_config  # noqa: E402
import session  # noqa: E402
import usage_parser  # noqa: E402

TRIES = 3
# kept TEAMWORK_RENAME_SESSION_DRAFT_WAIT as a seam: a replay waits a second, not the half minute the owner gets
DRAFT_WAIT = float(os.environ.get("TEAMWORK_RENAME_SESSION_DRAFT_WAIT", 30))  # seconds the owner gets to send or clear a draft before the rename gives up
SETTLE = 8  # seconds Claude Code takes to record a name, measured at 1-6


def recorded(session_id):
    """Every name Claude Code wrote for this session, oldest first."""
    names = []
    for path in (claude_config.folder() / "projects").glob(f"*/{session_id}.jsonl"):
        for line in path.read_text(errors="replace").splitlines():
            if line.startswith('{"type":"custom-title"'):
                names.append(json.loads(line).get("customTitle"))
    return names


def wait_empty(name):
    """None once the prompt box holds no draft, else why not: a draft that stays for DRAFT_WAIT seconds, or a screen with no box; the draft is only read, never touched."""
    deadline = time.time() + DRAFT_WAIT
    while True:
        text = agent.draft(session.screen(name, styled=True))  # the new name, since herdr renamed the agent before this
        if text is None:
            return "its screen shows no prompt box"
        if not text:
            return None
        if time.time() >= deadline:
            return "the prompt box holds an unsent draft, which a typed prompt would splice into"
        time.sleep(1)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) != 1 or args[0].startswith("-"):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "name"))
    name = args[0]
    _, me = session.own_interactive()
    if not me:
        print(f"not renamed to {name}: no herdr session owns this pane")
        return 1
    session_id = (me.get("agent_session") or {}).get("value")
    if not session_id:
        print(f"not renamed to {name}: herdr gives this session no id, so its transcript cannot be read")
        return 1
    try:
        board_writers.record(name)
    except ValueError as e:
        print(f"not renamed to {name}: {e}")
        return 1
    session.rename(me, name)
    session.herdr("agent", "rename", me.get("name") or me["pane_id"], name)  # its name, resolved on each call, since herdr may move the pane
    refused = None
    for _ in range(TRIES):
        if why := wait_empty(name):
            print(f"not renamed to {name}: {why}")
            return 1
        before = len(recorded(session_id))
        refused = session.prompt(name, f"/rename {name}")  # herdr's new name, resolved on each call, since it may move the pane
        if refused:
            time.sleep(SETTLE)
            continue
        deadline = time.time() + SETTLE
        while time.time() < deadline:
            names = recorded(session_id)
            if len(names) > before and names[-1] == name:  # a new record, not an old one that happens to match
                print(f"renamed to {name}")
                return 0
            time.sleep(1)
    reason = f"herdr refused the prompt: {refused}" if refused else f"Claude Code recorded {recorded(session_id)[-1:]}"
    print(f"not renamed to {name}: {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
