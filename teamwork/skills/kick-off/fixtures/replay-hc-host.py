#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a team on the fake hc `fake-hc/hc`, in a scratch repository, each script run from an hc terminal (`HC_TERMINAL_ID` set): start a manager and
a worker by `start-session.py`, the worker through the folder trust dialog, and one whose name is too long for an hc name, list them by `list-sessions.py`,
answer the worker's permission dialog by `answer-prompt.py`, tell a codex session a note by `tell-session.py`, once more after its turn ends, and refuse one that works past the wait or
is blocked, list a terminal no script started by its hc name, rename the worker by `rename-session.py`, refusing a rename from a terminal that runs another session, and close it by `close-session.py`;
check that a script run with both `HERDR_PANE_ID` and `HC_TERMINAL_ID` set refuses to pick a host, that with no hc on PATH `list-sessions.py` says hc
lists nothing and SessionStart names hc's install page, that the sandbox keeps none of the caller's host, Claude Code, plugin, gh or git variables, that herdr's rename still runs
through the port (`replay-team-scenarios.py --only hinted-rename`), that the repository's names lint takes the adapter's `HC_` variables; and, run inside
herdr, that `list-sessions.py` names the same sessions, panes and workspaces as main's copy of the plugin does. Print `ok <step>` or `fail <step>: <output>` per step, then `PASS` or `FAIL`, and exit 1 on any failure
or any call the fake hc refused.

usage: replay-hc-host.py"""
import json
import os
import pathlib
import subprocess
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
RENAME = ROOT / "skills" / "kick-off" / "references" / "adapters" / "session-herdr" / "scripts" / "rename-session.py"
TELL = ROOT / "skills" / "kick-off" / "references" / "adapters" / "message-herdr" / "scripts" / "tell-session.py"
HERE = pathlib.Path(__file__).resolve().parent
FAKE_HC = HERE / "fake-hc"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases()
    probes = [f"{prefix}LEAK_PROBE" for prefix in ("HERDR_", "HC_", "CLAUDE_", "TEAMWORK_", "GH_", "GIT_")]
    os.environ.update(dict.fromkeys(probes, "1"))  # a caller's host, Claude Code, plugin, gh and git variables, which the sandbox must not pass on
    with replay_probe.scratch() as work:
        box = replay_probe.Sandbox(work)
        leaked = [probe for probe in probes if probe in box.environment]
        cases.step("keep the caller's host variables out", not leaked, f"{leaked} reached the sandbox")
        refused = work / "hc-refused.log"
        box.environment.update({"PATH": f"{FAKE_HC}{os.pathsep}{box.environment['PATH']}", "HC_TERMINAL_ID": "t0",
                                "TEAMWORK_FAKE_HC_STATE": str(work / "hc.json"), "TEAMWORK_FAKE_HC_CONFIG": str(box.config), "TEAMWORK_FAKE_HC_REFUSED": str(refused),
                                "TEAMWORK_START_SESSION_TIMEOUT": "5", "TEAMWORK_CLOSE_SESSION_TIMEOUT": "5", "TEAMWORK_TELL_SESSION_TIMEOUT": "5"})
        def set_status(name, status):
            state = json.loads((work / "hc.json").read_text())
            for terminal in state["terminals"]:
                if terminal["name"] == name:
                    terminal["status"] = {"state": status}
            (work / "hc.json.status").write_text(json.dumps(state))
            os.replace(work / "hc.json.status", work / "hc.json")

        hc = lambda *words: json.loads(subprocess.run([FAKE_HC / "hc", *words], env=box.environment, capture_output=True, text=True).stdout or "{}")
        run = lambda argv, name=None, **variables: box.run(argv, claude=["--name", name] if name else None, timeout=60, **variables)
        output = lambda done: f"exit {done.returncode}: {done.stdout}{done.stderr}"
        start = lambda name, kickoff: run([SCRIPTS / "start-session.py", name, box.repository, kickoff, "--model", "haiku", "--effort", "low"])

        done = start("hc-manager", "teamwork")
        terminals = {row["name"]: row for row in hc("ls", "--json").get("terminals", [])}
        manager = hc("get", "hc-manager", "--json")
        cases.step("start a manager", done.returncode == 0 and "started" in done.stdout and (manager.get("status") or {}).get("state") == "done"
                   and manager["labels"].get("workspace") == "hc" and manager["argv"][:2] == ["claude", "--session-id"] and "--effort" in manager["argv"]
                   and manager["labels"].get("session") == manager["argv"][2], output(done))
        done = start("trust-worker", "worker trust-worker manager hc-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1")
        worker = hc("get", "trust-worker", "--json")
        cases.step("start a worker through the trust dialog", done.returncode == 0 and "took its kick-off" in done.stdout
                   and worker.get("labels", {}).get("workspace") == "hc" and "Run the teamwork:kick-off skill" in hc("read", "trust-worker", "--json").get("text", ""),
                   output(done))
        long_name = "a-session-name-longer-than-hc-takes-worker"
        done = run([SCRIPTS / "start-session.py", long_name, box.repository, "worker a-session-name-longer-than-hc-takes-worker manager hc-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                    "--model", "haiku", "--effort", "low"], HC_TERMINAL_ID=manager.get("address", ""))
        cases.step("start a worker from the manager's terminal, its name too long for hc", done.returncode == 0 and "took its kick-off" in done.stdout
                   and [hc("get", row["address"], "--json")["parent"] for row in hc("ls", "--label", f"teamwork-name={long_name}", "--json")["terminals"]] == [None],
                   output(done))
        hc("run", "--bg", "--no-parent", "--name", "plain-shell", "--", "bash")
        done = run([SCRIPTS / "list-sessions.py"], "hc-manager", HC_TERMINAL_ID=terminals.get("hc-manager", {}).get("address", ""))
        rows = {line.split()[0]: line.split()[1:] for line in done.stdout.splitlines()}
        cases.step("list the sessions, a terminal no script started by its hc name", done.returncode == 0
                   and set(rows) == {"hc-manager", "trust-worker", long_name, "plain-shell"}
                   and rows["hc-manager"] == [manager.get("address"), "hc", "done"] and rows["trust-worker"][1:] == ["hc", "done"], output(done))
        hc("send", "trust-worker", "--json", "Run Bash(ls) now")
        done = run([SCRIPTS / "answer-prompt.py", "trust-worker", "1"], "hc-manager")
        cases.step("answer a permission dialog", done.returncode == 0 and "answered" in done.stdout
                   and (hc("get", "trust-worker", "--json").get("status") or {}).get("state") == "done", output(done))
        hc("run", "--bg", "--no-parent", "--name", "helper-codex", "--label", "teamwork-name=helper-codex", "--label", "workspace=hc", "--", "codex")
        note = replay_probe.write_text(work, "note.md", "hello from the manager")
        done = run([TELL, "helper-codex", note], "hc-manager")
        cases.step("tell a codex session", done.returncode == 0 and "delivered to helper-codex" in done.stdout
                   and "hello from the manager" in hc("read", "helper-codex", "--json").get("text", ""), output(done))
        done = run([TELL, "trust-worker", note], "hc-manager")
        cases.step("refuse to type into a claude session", done.returncode == 1 and "SendMessage" in done.stdout + done.stderr, output(done))
        for status, step in (("working", "refuse a codex session that works past the wait"), ("blocked", "refuse a blocked codex session")):
            set_status("helper-codex", status)
            done = run([TELL, "helper-codex", note], "hc-manager", TEAMWORK_TELL_SESSION_TIMEOUT="2")
            cases.step(step, done.returncode == 1 and "delivered" not in done.stdout, output(done))
        set_status("helper-codex", "idle")
        done = run([TELL, "helper-codex", note], "hc-manager", TEAMWORK_FAKE_HC_STALL="send", TEAMWORK_TOOL_TIMEOUT="5")
        cases.step("stop at a hung hc", done.returncode != 0 and "no answer within" in done.stdout + done.stderr, output(done))
        set_status("helper-codex", "working")
        threading.Timer(2, set_status, ("helper-codex", "idle")).start()
        done = run([TELL, "helper-codex", note], "hc-manager", TEAMWORK_TELL_SESSION_TIMEOUT="20")
        cases.step("tell a codex session once its turn ends", done.returncode == 0 and "delivered to helper-codex after its turn" in done.stdout, output(done))
        worker = hc("get", "trust-worker", "--json")
        done = run([RENAME, "hc-other-worker"], "trust-worker", HC_TERMINAL_ID=worker.get("address", ""), CLAUDE_CODE_SESSION_ID="another-session",
                   TEAMWORK_RENAME_SESSION_DRAFT_WAIT="1")
        cases.step("refuse a rename from a terminal of another session", done.returncode == 1 and "not renamed" in done.stdout, output(done))
        done = run([RENAME, "hc-renamed-worker"], "trust-worker", HC_TERMINAL_ID=worker.get("address", ""), CLAUDE_CODE_SESSION_ID=worker.get("labels", {}).get("session", ""),
                   TEAMWORK_RENAME_SESSION_DRAFT_WAIT="1")
        cases.step("rename the worker", done.returncode == 0 and "renamed to hc-renamed-worker" in done.stdout
                   and hc("get", "trust-worker", "--json").get("labels", {}).get("teamwork-name") == "hc-renamed-worker", output(done))
        done = run([SCRIPTS / "close-session.py", "hc-renamed-worker", "--force"], "hc-manager")
        left = {hc("get", row["address"], "--json")["labels"].get("teamwork-name") for row in hc("ls", "--all", "--json").get("terminals", [])}
        cases.step("close the worker", done.returncode == 0 and "terminal closed" in done.stdout and left == {"hc-manager", "helper-codex", long_name, None},
                   f"{output(done)} left {left}")
        done = run([SCRIPTS / "list-sessions.py"], "hc-manager", HERDR_PANE_ID="w1:p1")
        cases.step("refuse both hosts at once", done.returncode == 1 and done.stderr.startswith("teamwork session port: both HERDR_PANE_ID and HC_TERMINAL_ID"),
                   output(done))
        bare = os.pathsep.join(folder for folder in box.environment["PATH"].split(os.pathsep) if folder != str(FAKE_HC))
        done = run([SCRIPTS / "list-sessions.py"], "hc-manager", PATH=bare)
        cases.step("say hc lists nothing without hc", done.returncode == 0 and "hc lists no terminal" in done.stdout, output(done))
        done = subprocess.run([sys.executable, "-c", "import session_hc; print(session_hc.close({'name': 'hc-manager'}))"], cwd=ROOT / "lib",
                              env={**box.environment, "PATH": bare}, capture_output=True, text=True, timeout=60)
        cases.step("close nothing when hc gives no list", done.returncode == 0 and done.stdout.strip() == "None", output(done))
        said = box.route({"hook_event_name": "SessionStart", "session_id": ""}, pane=None, PATH=bare)
        cases.step("name hc's install page at the start", "github.com/herdrdev/herdr-core" in said.get("systemMessage", ""), str(said))
        calls = refused.read_text().splitlines() if refused.exists() else []
        cases.step("hc calls", not calls, f"the fake hc refused: {calls}")
    done = subprocess.run([sys.executable, HERE / "replay-team-scenarios.py", "--only", "hinted-rename"], capture_output=True, text=True, timeout=300)
    cases.step("rename a herdr session through the port", done.stdout.strip().endswith("PASS"), done.stdout + done.stderr)
    done = subprocess.run([sys.executable, ROOT.parent / ".github" / "list-misnamed.py"], capture_output=True, text=True, timeout=300)
    cases.step("take hc's variables in the names lint", done.returncode == 0, done.stdout[-1500:])
    herdr_unchanged(cases)
    return cases.finish()


def herdr_unchanged(cases):
    """In a herdr session, the sessions, panes and workspaces `list-sessions.py` prints match those main's copy prints; statuses may change between the runs."""
    if not os.environ.get("HERDR_PANE_ID") or os.environ.get("HC_TERMINAL_ID"):
        return
    columns = lambda out: sorted(" ".join(line.split()[:3]) for line in out.splitlines())
    with replay_probe.scratch() as work:
        archive = subprocess.run(["git", "-C", ROOT.parent, "archive", "main", "teamwork"], capture_output=True)
        subprocess.run(["tar", "-x", "-C", work], input=archive.stdout, check=True)
        listed = lambda plugin: subprocess.run([sys.executable, plugin / "skills" / "kick-off" / "scripts" / "list-sessions.py"], capture_output=True, text=True)
        before, after = listed(work / "teamwork"), listed(ROOT)
        before, after = before.stdout, after.stdout
    if "herdr lists no agent" in before:  # the repository check puts a refusing herdr first on PATH
        return
    cases.step("list herdr sessions as main does", archive.returncode == 0 and columns(before) == columns(after) and before.strip(), f"main:\n{before}\nhead:\n{after}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
