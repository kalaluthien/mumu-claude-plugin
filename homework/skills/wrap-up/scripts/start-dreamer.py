#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start the Dreamer, the interactive Claude Code session a Workflow-off dream hands over to, in a new herdr tab of this
pane's workspace, or in a new terminal of herdr-core (`hc`) when this session runs in one, with this same plugin, and print what happened.

usage: start-dreamer.py <data> <config> <home> <memory count> <memory limit> [<note>]

It starts none unless the memory count reached its limit and <data>/dejavu or <data>/habit is due, since a passed interval
alone does not pay for a dream. Its name is `<topic>-dreamer`, `<topic>` joining, in this order, `memory`, `repeats` when
<data>/dejavu is due and `habit` when <data>/habit is due. The host is hc when HC_TERMINAL_ID is set, herdr when
HERDR_PANE_ID is; it starts none outside both, and prints `failed to start` and exits 1 with both set, since either could run this session. It also starts none
while a dreaming workflow runs on <data> (its lock, homework/lib/stamp.py), as when one of its own agents calls this, or
when a session named `*-dreamer` is in any state but idle or done, since its dream still starts, runs or
waits; a finished one, idle or done, is no bar: its tab, or its hc terminal, is closed first when it holds the name this start needs, since the host
refuses a second session of the same name (`agent_name_taken`, `name_taken`) and the Dreamer's own close (close-dreamer.py) may not have run. It prints
`failed to start` and exits 1, starting none, when the host is missing, cannot run or replies with no list, or
when the new session stays busy past 60 seconds or the start fails, closing the tab or terminal it created. <note> goes into the Dreamer's prompt. The Dreamer's
settings set HOMEWORK_DATA to <data>, which its wrap-up skill reads as its data folder.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import stamp  # noqa: E402

PLUGIN = pathlib.Path(__file__).resolve().parents[3]
START_WAIT = 60
START_POLL = 1
CAUSES = (("repeats", "dejavu"), ("habit", "habit"))


def herdr(*words):
    """herdr's `result` object for these words, else {"error": ...} when herdr cannot run or replies with no object."""
    try:
        result = subprocess.run(["herdr", *words], capture_output=True, text=True, errors="replace", timeout=180)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return {"error": str(e)}
    try:
        reply = json.loads(result.stdout)
    except (ValueError, RecursionError):
        reply = None
    value = reply.get("result") if isinstance(reply, dict) else None
    return value if isinstance(value, dict) else {"error": (result.stdout + result.stderr).strip() or "no reply"}


def hc(*words):
    """hc's JSON reply for these words, else {"error": ...} when hc cannot run or refuses, which it says on stderr."""
    try:
        result = subprocess.run(["hc", *words], capture_output=True, text=True, errors="replace", timeout=180)
        return json.loads(result.stdout) if not result.returncode else {"error": result.stderr.strip()}
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return {"error": str(e)}


def field(value, *keys):
    """The text under these keys of nested objects, None where one is missing, not an object or not a pane-like id."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, str) and value and "\0" not in value else None


def claude_words(name, data):
    """The Dreamer's claude arguments: HOMEWORK_DATA names <data> in its settings, since `--plugin-dir` gives it another ${CLAUDE_PLUGIN_DATA}."""
    return ["--name", name, "--plugin-dir", str(PLUGIN), "--model", "sonnet", "--settings", json.dumps({"env": {"HOMEWORK_DATA": str(data)}})]


def start_agent(name, pane, data):
    """herdr's reply to `agent start`, asked again until START_WAIT seconds pass while it answers `agent_pane_busy`, since the new tab's shell is still starting, or `agent_name_taken`, since herdr may free a closed tab's name late."""
    deadline = time.time() + START_WAIT
    while True:
        started = herdr("agent", "start", name, "--kind", "claude", "--pane", pane, "--timeout", "120000", "--", *claude_words(name, data))
        if started.get("agent") or not any(code in str(started.get("error")) for code in ("agent_pane_busy", "agent_name_taken")) or time.time() >= deadline:
            return started
        time.sleep(START_POLL)


def start_on_hc(name, prompt, data):
    """Start the Dreamer in a new hc terminal named NAME and hand it PROMPT once it waits; the exit code."""
    listed = hc("ls", "--all", "--json")
    if "error" in listed:
        print(f"failed to start {name}: hc ls: {listed['error']}")
        return 1
    dreamers = [hc("get", row["address"], "--json") for row in listed["terminals"] if row.get("name", "").endswith("-dreamer")]
    status = lambda record: (record.get("status") or {}).get("state")
    busy = [record["name"] for record in dreamers if record["state"] == "live" and status(record) not in ("idle", "done")]
    if busy:
        print(f"held by {busy[0]}: its dream still starts, runs or waits at a prompt; started none")
        return 0
    for record in dreamers:
        if record["name"] == name:  # hc keeps a finished terminal's name until it is removed
            hc("kill", record["address"], "--json")  # a finished terminal takes the kill as done
            hc("rm", record["address"], "--json")
    started = hc("run", "--bg", "--no-parent", "--name", name, "--cwd", os.getcwd(), "--json", "claude", *claude_words(name, data))
    if "error" in started:
        print(f"failed to start {name}: hc run: {started['error']}")
        return 1
    address, deadline = started["address"], time.time() + START_WAIT
    while status(hc("get", address, "--json")) not in ("idle", "done"):
        if time.time() >= deadline:  # no unanswered terminal stays behind
            hc("kill", address, "--json")
            hc("rm", address, "--json")
            print(f"failed to start {name}: its terminal stayed busy past {START_WAIT} seconds")
            return 1
        time.sleep(START_POLL)
    hc("send", address, "--json", prompt)
    print(f"started {name} in hc terminal {address}; it runs the dream and asks the owner there")
    return 0


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) not in (5, 6) or not args[3].isdigit() or not args[4].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    data, config, home = (pathlib.Path(arg) for arg in args[:3])
    words = [word for word, folder in CAUSES if stamp.due(data / folder)]
    if int(args[3]) < int(args[4]) or not words:
        print("not due: no dream to start")
        return 0
    words.insert(0, "memory")
    name = "-".join(words) + "-dreamer"
    if stamp.running(data):
        print(f"held by a dreaming workflow running on {data} (its dream.lock is under {stamp.LOCK_HOURS} hours old); started none")
        return 0
    prompt = (f"You are the Dreamer {name}. Use the homework:wrap-up skill: run its dream playbook, "
              f"{PLUGIN}/skills/wrap-up/references/dream.md, with <data> {data}, <config> {config} and <home> {home}. "
              + (args[5] if len(args) == 6 else ""))
    pane, terminal = os.environ.get("HERDR_PANE_ID"), os.environ.get("HC_TERMINAL_ID")
    if pane and terminal:
        print(f"failed to start {name}: both HERDR_PANE_ID and HC_TERMINAL_ID are set, so either host could run this session; unset the other host's")
        return 1
    if terminal:
        return start_on_hc(name, prompt, data)
    if not pane:
        print(f"no herdr or hc here: started none; tell the owner to start {name} with this plugin")
        return 0
    if not shutil.which("herdr"):
        print(f"failed to start {name}: herdr is not on PATH")
        return 1
    listed = herdr("agent", "list")
    if not isinstance(listed.get("agents"), list):
        print(f"failed to start {name}: herdr agent list gave {listed.get('error') or listed}")
        return 1
    dreamers = [agent for agent in listed["agents"] if isinstance(agent, dict) and str(agent.get("name") or "").endswith("-dreamer")]
    busy = [agent["name"] for agent in dreamers if agent.get("agent_status") not in ("idle", "done")]
    if busy:
        print(f"held by {busy[0]}: its dream still starts, runs or waits at a prompt; started none")
        return 0
    for agent in dreamers:
        if agent["name"] == name and field(agent, "tab_id"):
            herdr("tab", "close", agent["tab_id"])
    workspace = field(herdr("pane", "get", pane), "pane", "workspace_id")
    if not workspace:
        print(f"failed to start {name}: herdr knows no workspace of pane {pane}")
        return 1
    tab = herdr("tab", "create", "--workspace", workspace, "--cwd", os.getcwd(), "--label", name, "--no-focus")
    new_pane = field(tab, "root_pane", "pane_id")
    started = start_agent(name, new_pane, data) if new_pane else {}
    if not started.get("agent"):
        tab_id = field(tab, "tab", "tab_id")
        if tab_id:
            herdr("tab", "close", tab_id)  # no unlabelled shell tab stays behind
        print(f"failed to start {name}: {tab.get('error') or started.get('error') or started}")
        return 1
    herdr("agent", "prompt", new_pane, prompt)
    print(f"started {name} in pane {new_pane}; it runs the dream and asks the owner there")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
