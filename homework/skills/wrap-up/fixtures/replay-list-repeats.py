#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run list-repeats.py over made-up sessions of a throwaway repository, print one line per step, and `PASS` last only when all pass.

usage: replay-list-repeats.py"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts/list-repeats.py"
results = []


def step(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'ok' if ok else 'fail'} {name}" + ("" if ok else f": {detail}"))


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as folder:
        root = pathlib.Path(folder).resolve()
        config, farm, other = root / "config", root / "farm", root / "other"
        (config / "projects/-farm").mkdir(parents=True)
        for repository in (farm, other):
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
        moment = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())

        def session(name, *errors, cwd=farm, said=None, entrypoint="cli", answers=None, when=None):
            base = {"entrypoint": entrypoint, "cwd": str(cwd), "timestamp": when or moment}
            rows = [{**base, "type": "user", "message": {"content": "peer text"}}]
            if said:
                rows.append({**base, "type": "user", "origin": {"kind": "human"}, "message": {"content": said}})
            if answers:
                rows.append({**base, "type": "user", "toolUseResult": {"answers": answers}, "message": {"content": []}})
            for number, error in enumerate(errors):
                rows.append({**base, "type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{number}", "name": "Bash", "input": {}}]}})
                rows.append({**base, "type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{number}", "is_error": True, "content": error}]}})
            (config / "projects/-farm" / f"{name}.jsonl").write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))

        gate = "PreToolUse:Bash hook error: the gate is shut"
        for number in range(3):
            session(f"s{number}", f"Exit code 1\nno barn at /a/b{number}/c, row {number}", gate)
        session("s3", "Exit code 1\nonly twice", said="Never paint the barn, token ghp_" + "a1" * 18)
        session("s4", "Exit code 1\nonly twice", said="Run the farm:kick-off skill with these arguments: x", answers={"Which barn?": "The red one"})
        session("s6", said="<command-message>farm:tend</command-message>\n<command-name>/farm:tend</command-name>\n<command-args>water the old pear</command-args>")
        session("s7", *["Exit code 1\nlogin failed: password=hunter2secretpw9"])
        for number in range(3):
            session(f"old{number}", "Exit code 1\na fault long gone", when="2020-01-01T00:00:00.000Z")
            session(f"key{number}", "Exit code 1\nlogin failed: password=hunter2secretpw9")
            session(f"denied{number}", "the owner's no: The user doesn't want to proceed with this tool use")
        session("s5", "The user doesn't want to proceed with this tool use")
        for number in range(3):
            session(f"sdk{number}", "Exit code 1\na headless fault", entrypoint="sdk-cli")
            session(f"far{number}", "Exit code 1\na fault elsewhere", cwd=other)
        run = subprocess.run([sys.executable, str(SCRIPT), str(farm)], capture_output=True, text=True, env={**os.environ, "CLAUDE_CONFIG_DIR": str(config)})
        text = run.stdout + run.stderr
        step("a failure of three sessions is one line, its variable parts masked", "failure 3 sessions, last " in text and "Bash: no barn at <path>, row <n>" in text, text)
        step("its sightings are named", all(f"s{number}.jsonl:3" in text for number in range(3)), text)
        step("one that code refused each time says so", any(line.startswith("refused 3 sessions") and "the gate is shut" in line for line in text.splitlines()), text)
        step("one of two sessions, a headless one's and another repository's are left out", not any(word in text for word in ("only twice", "headless", "elsewhere")), text)
        step("the owner's words are listed, a credential masked", "Never paint the barn" in text and "ghp_" not in text, text)
        step("an answer is listed with its question", "Which barn? -> The red one" in text, text)
        step("what they typed after a command is listed", ": water the old pear" in text and "farm:tend" not in text, text)
        step("a credential in an error shows no part of itself", "login failed: password=<credential removed>" in text and "hunter" not in text, text)
        step("an old line of a transcript touched since, and a call the owner refused, are left out", "long gone" not in text and "denied" not in text, text)
        step("a launch line and another agent's text are not the owner's", "kick-off" not in text and "peer text" not in text, text)
        step("it says how many sessions it read", f"17 sessions of {str(farm).removeprefix('/private')} in 14 days" in text, text)
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
