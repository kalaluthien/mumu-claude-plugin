#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run list-candidates.py on a transcript whose AskUserQuestion holds a string question beside an object one, and print
one line per step and `probe: <passed> of <steps> steps pass`; exit 0 only when all pass.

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
    print(f"probe: {sum(results)} of {len(results)} steps pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
