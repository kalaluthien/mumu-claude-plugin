#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook over a scratch memory home, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when all hold,
else `FAIL`.

usage: replay-memory-count.py

A session that only reads memory counts none, and files written after a first stop too short to ask count; files a command writes count, in the home, a folder under it and a project's own memory folder, never
an index or a dead link, a folder linked beside itself once; a report of a transcript counts the same, and none with no memory home; a dream's end
starts the count again; a saved time and threshold written as whole numbers hold. Standard library only, Python 3.14."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HOOK = pathlib.Path(__file__).resolve().parents[1] / "signal-wrap-up.py"
CALLS = 25  # the hook's first retro limit, so each session is asked


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    held = []
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        config, home, repository = root / "config", root / "[x]" / "memory", root / "repository"
        own = config / "projects" / "-a" / "memory"
        for folder in (own, home / "repo", repository):
            folder.mkdir(parents=True)
        state = home.parent / "memory.wrap-up.json"
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        (home / "old.md").write_text("a lesson\n")
        os.utime(home / "old.md", (time.time() - 3600,) * 2)
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config)}
        environment.pop("HOMEWORK_WRAP_UP", None)

        def stop(session, calls):
            entries = [{"entrypoint": "cli"}]
            entries += [{"message": {"content": [{"type": "tool_use", "id": f"t{number}", "name": "Read", "input": {"file_path": str(home / "old.md")}}]}}
                        for number in range(calls)]
            path = root / f"{session}.jsonl"
            path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
            payload = json.dumps({"session_id": session, "transcript_path": str(path), "cwd": str(repository)})
            return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, env=environment)

        def case(name, session, wanted):
            run = stop(session, CALLS)
            held.append(f" {wanted} memory files changed" in run.stdout)
            print(f"ok {name}" if held[-1] else f"FAIL {name}: {run.stdout}{run.stderr}")

        def report(name, config_folder, wanted):
            run = subprocess.run([sys.executable, str(HOOK), str(root / "s2.jsonl")], capture_output=True, text=True,
                                 env={**environment, "CLAUDE_CONFIG_DIR": str(config_folder)})
            held.append(f" {wanted} memory files changed" in run.stdout and f" {CALLS} tool calls since" in run.stdout)
            print(f"ok {name}" if held[-1] else f"FAIL {name}: {run.stdout}{run.stderr}")

        stop("s0", 1)  # too short to be asked, and the count starts here
        for name in ("first", "second"):  # two, so a count of the one path read shows
            (home / f"{name}.md").write_text("a lesson\n")
        (home / "old.md").read_text()
        os.utime(home / "old.md", (time.time(), (home / "old.md").stat().st_mtime))  # a read's access time, which a mount may not keep
        case("reads-count-none-and-writes-after-a-quiet-stop-count", "s1", 2)
        (home / "dangling.md").symlink_to(root / "nowhere")
        (home / "linked").symlink_to(home / "repo")  # one folder listed twice
        for folder in (home, home / "repo", own):
            (folder / "new.md").write_text("a lesson\n")
            (folder / "MEMORY.md").write_text("# Memory\n")
        case("writes-count", "s2", 5)
        report("a-report-counts", config, 5)
        report("no-home-counts-none", root, 0)
        subprocess.run([sys.executable, str(HOOK), "dreamed", str(home)], check=True, capture_output=True, env=environment)
        case("a-dream-starts-again", "s3", 0)
        (state).write_text(json.dumps({"dreamed": -1, "threshold": 7}))
        case("saved-whole-numbers-hold", "s4", 6)
        held.append(json.loads((state).read_text())["threshold"] == 7)
        print("ok saved-threshold-holds" if held[-1] else "FAIL saved-threshold-holds")
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
