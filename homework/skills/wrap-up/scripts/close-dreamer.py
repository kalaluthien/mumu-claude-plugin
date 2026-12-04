#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Close this Dreamer's own herdr tab, or its hc terminal, once its turn ends, and print what happened.

usage: close-dreamer.py

Run as the last step of a dream. It reads this terminal from HC_TERMINAL_ID, else this pane from HERDR_PANE_ID, and closes it
only when a session named `*-dreamer` holds it, a herdr pane by closing its tab, an hc terminal by killing and removing it; any other, or no host, closes nothing and says so. The close runs detached and waits
until the agent stops working, so the Dreamer's final report reaches the owner first, or an hour passes.
"""
import json
import os
import subprocess
import sys
import time

TIMEOUT = 3600


def herdr(*words):
    """herdr's `result` object for these words, {} when herdr cannot run or replies with no object."""
    try:
        result = subprocess.run(["herdr", *words], capture_output=True, text=True, errors="replace", timeout=60)
        reply = json.loads(result.stdout)
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        return {}
    value = reply.get("result") if isinstance(reply, dict) else None
    return value if isinstance(value, dict) else {}


def hc(*words):
    """hc's JSON reply for these words, {} when hc cannot run or refuses."""
    try:
        result = subprocess.run(["hc", *words], capture_output=True, text=True, errors="replace", timeout=60)
        return json.loads(result.stdout) if not result.returncode else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def own_dreamer(pane):
    """The session named `*-dreamer` that holds this pane or terminal, its `agent_status` and `tab_id` as herdr names them, else None."""
    if os.environ.get("HC_TERMINAL_ID"):
        record = hc("get", pane, "--json")
        if record.get("state") == "live" and record["name"].endswith("-dreamer"):
            return {"name": record["name"], "agent_status": (record.get("status") or {}).get("state"), "tab_id": record.get("address")}
        return None
    for agent in herdr("agent", "list").get("agents") or []:
        if isinstance(agent, dict) and agent.get("pane_id") == pane and str(agent.get("name") or "").endswith("-dreamer"):
            return agent
    return None


def close_when_idle(pane):
    deadline = time.time() + TIMEOUT
    while time.time() < deadline:
        agent = own_dreamer(pane)
        if not agent:
            return
        if agent.get("agent_status") != "working" and agent.get("tab_id"):
            if os.environ.get("HC_TERMINAL_ID"):
                hc("kill", agent["tab_id"], "--json")
                hc("rm", agent["tab_id"], "--json")
            else:
                herdr("tab", "close", agent["tab_id"])
            return
        time.sleep(1)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    pane = os.environ.get("HC_TERMINAL_ID") or os.environ.get("HERDR_PANE_ID")
    agent = own_dreamer(pane) if pane else None
    if not agent:
        print("closed nothing: this pane or terminal is not a session named *-dreamer")
        return 0
    if os.environ.get("HOMEWORK_CLOSE_DREAMER_DETACHED"):
        close_when_idle(pane)
    else:  # detached, so the wait outlives the Bash call that asked for it
        subprocess.Popen([sys.executable, __file__], env={**os.environ, "HOMEWORK_CLOSE_DREAMER_DETACHED": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        print(f"{agent['name']} closes its {'terminal' if os.environ.get('HC_TERMINAL_ID') else 'tab'} once this turn ends")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
