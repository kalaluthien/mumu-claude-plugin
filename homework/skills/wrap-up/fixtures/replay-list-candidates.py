#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run list-candidates.py on made-up transcripts (an AskUserQuestion holding a string question beside an object one, an owner's message sent
while the agent worked, a retro that ended or was cut off), and print one line per step and `probe: <passed> of <steps> steps pass`; exit 0 only when all pass.

usage: replay-list-candidates.py"""
import json
import pathlib
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "list-candidates.py"
results = []


def step(name, ok, detail=""):
    results.append(bool(ok))
    print(f"ok {name}" if ok else f"fail {name}: {detail.strip()}")


def transcript(folder, questions, answers):
    """A transcript of one AskUserQuestion call and its result."""
    base = {"sessionId": "s", "timestamp": "2026-12-10T00:00:00.000Z"}
    use = {"type": "tool_use", "id": "t1", "name": "AskUserQuestion", "input": {"questions": questions}}
    result = {"type": "tool_result", "tool_use_id": "t1", "content": "ok"}
    path = pathlib.Path(folder) / "session.jsonl"
    with open(path, "w") as out:
        out.write(json.dumps(dict(base, type="assistant", message={"role": "assistant", "content": [use]})) + "\n")
        out.write(json.dumps(dict(base, type="user", message={"role": "user", "content": [result]}, toolUseResult={"answers": answers})) + "\n")
    return str(path)


def run(path):
    return subprocess.run([sys.executable, str(SCRIPT), path], capture_output=True, text=True, timeout=60)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    asked = {"question": "Which one?", "options": [{"label": "A (Recommended)"}, {"label": "B"}]}
    with tempfile.TemporaryDirectory() as folder:
        done = run(transcript(folder, ["Which one?", asked], {"Which one?": "B"}))
        step("a string question is skipped, the object question after it still reported",
             done.returncode == 0 and "override 'Which one?' -> 'B'" in done.stdout and "candidates: 1" in done.stdout,
             done.stdout + done.stderr)
        done = run(transcript(folder, ["Which one?"], {"Which one?": "B"}))
        step("a transcript with only a string question finishes with no candidate",
             done.returncode == 0 and "candidates: 0" in done.stdout, done.stdout + done.stderr)
        for source, wanted in (("retro", 0), ("dream", 1)):
            path = transcript(folder, [asked], {"Which one?": "B"})
            with open(path, "a") as out:
                for said in ([f"Wrap-up signal: {source} due, a reason."], []):
                    out.write(json.dumps({"type": "system", "subtype": "stop_hook_summary", "hookErrors": said}) + "\n")
            done = run(path)
            step(f"work before an ask for {source} alone leaves {wanted} candidates", f"candidates: {wanted}" in done.stdout, done.stdout + done.stderr)
        typed = {"type": "user", "origin": {"kind": "human"}, "message": {"content": "Use the other file"}}
        midway = {"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": "human"}, "prompt": [{"type": "text", "text": "Stop, use the other file"}]}}
        others = {"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": "peer"}, "prompt": "Please rebase"}}
        ask, stop = ({"type": "system", "subtype": "stop_hook_summary", "hookErrors": said} for said in (["Wrap-up signal: retro due, a reason."], []))
        shut = {"type": "user", "isCompactSummary": True, "message": {"content": "This session is being continued"}}
        for name, entries, wanted in (("an owner's message sent while the agent worked is listed, another agent's is not", [midway, others], "owner 'Stop, use the other file'\n"),
                                      ("work before a retro a new turn cut off is listed", [ask, typed, stop], "override 'Which one?' -> 'B'"),
                                      ("work before a retro that ended through a compaction is not", [ask, shut, stop], "candidates: 0")):
            path = transcript(folder, [asked], {"Which one?": "B"})
            with open(path, "a") as out:
                out.writelines(json.dumps(entry) + "\n" for entry in entries)
            done = run(path)
            step(name, wanted in done.stdout and "rebase" not in done.stdout, done.stdout + done.stderr)
        token = "ghp_" + "a1B2" * 9
        asked_token = {"question": f"Use {token}?", "options": asked["options"]}
        path = transcript(folder, [asked_token], {f"Use {token}?": token})
        calls = [{"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": f"git reset --hard {token}"}},
                 {"type": "tool_use", "id": "t3", "name": "Write", "input": {"content": f"REPORTED: {token}"}}]
        failure = {"type": "tool_result", "tool_use_id": "t2", "content": [{"type": "text", "text": f'no commit {token}, PASSWORD="hunter2x"'}], "is_error": True}
        hook = {"type": "attachment", "attachment": {"type": "hook_additional_context", "content": [f"Say {token}"]}}
        with open(path, "a") as out:
            for entry in ({"type": "assistant", "message": {"content": calls}}, {"type": "user", "message": {"content": [failure]}}, hook,
                          {"type": "user", "origin": {"kind": "human"}, "message": {"content": f"Use {token}"}}):
                out.write(json.dumps(entry) + "\n")
        done = run(path)
        step("a secret is masked in each kind of line", token not in done.stdout and "hunter" not in done.stdout and all(f"{kind} " in done.stdout for kind in ("override", "redo", "failure", "owner", "record", "hook"))
             and done.stdout.count("<secret>") == 8, done.stdout + done.stderr)
    print(f"probe: {sum(results)} of {len(results)} steps pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
