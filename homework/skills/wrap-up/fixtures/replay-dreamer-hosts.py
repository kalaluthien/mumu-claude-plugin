#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start and close the Dreamer on the fake herdr `fake-herdr/herdr` and on the fake hc `fake-hc/hc`, in a temporary folder: on each host start it by
`start-dreamer.py` with claude's name, plugin folder, model and settings that name its data folder by HOMEWORK_DATA, hold a second start while it works, start it again over a finished one of its name, and close it by `close-dreamer.py`; check that
a start with both HERDR_PANE_ID and HC_TERMINAL_ID set refuses and one with neither starts none; print `ok <step>` or `fail <step>: <output>` per step,
then `PASS` or `FAIL`, and exit 1 on any failure or any call a fake refused.

usage: replay-dreamer-hosts.py"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
NAME = "memory-repeats-habit-dreamer"
results = []


def step(name, ok, detail=""):
    results.append(bool(ok))
    print(f"ok {name}" if ok else f"fail {name}: {detail.strip()}")


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="replay-dreamer-") as work:
        work = pathlib.Path(work)
        clean = {key: value for key, value in os.environ.items() if not key.startswith(("HERDR_", "HC_", "HOMEWORK_"))}
        environment = {**clean, "PATH": os.pathsep.join([str(HERE / "fake-herdr"), str(HERE / "fake-hc"), clean.get("PATH", "")]),
                       "HOMEWORK_FAKE_HERDR_STATE": str(work / "herdr.json"), "HOMEWORK_FAKE_HC_STATE": str(work / "hc.json"),
                       "HOMEWORK_FAKE_HERDR_REFUSED": str(work / "refused.log"), "HOMEWORK_FAKE_HERDR_LOG": str(work / "herdr.log"), "HOMEWORK_FAKE_HC_REFUSED": str(work / "refused.log")}
        settings = json.dumps({"env": {"HOMEWORK_DATA": str(work / "data")}})
        claude = ["--name", NAME, "--plugin-dir", str(HERE.parents[2]), "--model", "sonnet", "--settings", settings]
        starts = [str(SCRIPTS / "start-dreamer.py"), str(work / "data"), str(work / "config"), str(work / "home"), "5", "5"]

        def run(argv, **variables):
            done = subprocess.run([sys.executable, *argv], cwd=work, env={**environment, **variables}, capture_output=True, text=True, timeout=120)
            return done, f"exit {done.returncode}: {done.stdout}{done.stderr}"

        def edit(path, change):
            state = json.loads(path.read_text())
            change(state)
            path.write_text(json.dumps(state))

        herdr_state = lambda: json.loads((work / "herdr.json").read_text())
        dreamers = lambda: [agent for agent in herdr_state()["agents"] if agent["name"] == NAME]
        done, output = run(starts, HERDR_PANE_ID="w1:p1")
        step("start on herdr", done.returncode == 0 and f"started {NAME} in pane w1:p" in done.stdout and len(dreamers()) == 1
             and dreamers()[0]["prompts"][0].startswith(f"You are the Dreamer {NAME}")
             and any(words[:2] == ["agent", "start"] and words[words.index("--") + 1:] == claude for words in map(json.loads, (work / "herdr.log").read_text().splitlines())), output)
        done, output = run(starts, HERDR_PANE_ID="w1:p1")
        step("hold a start on herdr while one works", done.returncode == 0 and f"held by {NAME}" in done.stdout and len(dreamers()) == 1, output)
        edit(work / "herdr.json", lambda state: [agent.update(agent_status="idle") for agent in state["agents"]])
        first = (dreamers() or [{}])[0].get("pane_id")
        done, output = run(starts, HERDR_PANE_ID="w1:p1")
        step("start on herdr over a finished one", done.returncode == 0 and "started" in done.stdout and len(dreamers()) == 1 and dreamers()[0]["pane_id"] != first, output)
        edit(work / "herdr.json", lambda state: [agent.update(agent_status="idle") for agent in state["agents"]])
        done, output = run([str(SCRIPTS / "close-dreamer.py")], HERDR_PANE_ID=(dreamers() or [{}])[0].get("pane_id", "w0:p0"), HOMEWORK_CLOSE_DREAMER_DETACHED="1")
        step("close on herdr", done.returncode == 0 and not dreamers() and not herdr_state()["tabs"][1:], f"{output} left {herdr_state()}")

        hc = lambda *words: json.loads(subprocess.run([HERE / "fake-hc" / "hc", *words], env=environment, capture_output=True, text=True).stdout or "{}")
        terminals = lambda: [row for row in hc("ls", "--all", "--json").get("terminals", []) if row["name"] == NAME]
        hc("run", "--bg", "--name", "owner", "--", "claude")
        done, output = run([*starts, "Leave notes/ alone."], HC_TERMINAL_ID="t1")
        record, sent = hc("get", NAME, "--json"), hc("read", NAME, "--json").get("text", "")
        step("start on hc", done.returncode == 0 and f"started {NAME} in hc terminal" in done.stdout and record.get("state") == "live" and record.get("turn") == 1 and record.get("argv") == ["claude", *claude]
             and all(words in sent for words in (f"You are the Dreamer {NAME}", "skills/wrap-up/references/dream.md", "Leave notes/ alone.")), output)
        edit(work / "hc.json", lambda state: [terminal.update(status={"state": "working"}) for terminal in state["terminals"] if terminal["name"] == NAME])
        done, output = run(starts, HC_TERMINAL_ID="t1")
        step("hold a start on hc while one works", done.returncode == 0 and f"held by {NAME}" in done.stdout and len(terminals()) == 1, output)
        edit(work / "hc.json", lambda state: [terminal.update(status={"state": "done"}) for terminal in state["terminals"] if terminal["name"] == NAME])
        done, output = run(starts, HC_TERMINAL_ID="t1")
        step("start on hc over a finished one", done.returncode == 0 and "started" in done.stdout and len(terminals()) == 1
             and terminals()[0]["address"] != record.get("address"), output)
        done, output = run([str(SCRIPTS / "close-dreamer.py")], HC_TERMINAL_ID="t1", HOMEWORK_CLOSE_DREAMER_DETACHED="1")
        step("close nothing from a session that is no dreamer", done.returncode == 0 and len(terminals()) == 1 and hc("get", "owner", "--json").get("state") == "live", output)
        done, output = run([str(SCRIPTS / "close-dreamer.py")], HC_TERMINAL_ID=(terminals() or [{}])[0].get("address", "t0"), HOMEWORK_CLOSE_DREAMER_DETACHED="1")
        step("close on hc", done.returncode == 0 and not terminals() and hc("get", "owner", "--json").get("state") == "live", f"{output} left {terminals()}")

        done, output = run(starts, HERDR_PANE_ID="w1:p1", HC_TERMINAL_ID="t1")
        step("refuse both hosts at once", done.returncode == 1 and "both HERDR_PANE_ID and HC_TERMINAL_ID" in done.stdout, output)
        done, output = run(starts)
        step("start none outside both hosts", done.returncode == 0 and "no herdr or hc here" in done.stdout, output)
        refused = (work / "refused.log").read_text().splitlines() if (work / "refused.log").exists() else []
        step("host calls", not refused, f"a fake refused: {refused}")
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
