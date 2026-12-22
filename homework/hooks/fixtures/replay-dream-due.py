#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook over a scratch memory home, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when all hold,
else `FAIL`.

usage: replay-dream-due.py

A dream is due once 8 memory files changed since the count began: files a command writes count, in the home, a folder under it and a project's own
memory folder, never a read, an index or a dead link, a folder linked beside itself once. It is asked once a session, never while another dream runs,
before a look aged, or with no memory home, and its end starts the count, and the asks, again. Standard library only, Python 3.14."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HOOK = pathlib.Path(__file__).resolve().parents[1] / "signal-wrap-up.py"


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
        config, home, repository, data = root / "config", root / "[x]" / "memory", root / "repository", root / "data"
        own = config / "projects" / "-a" / "memory"
        for folder in (own, home / "repo", data):
            folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        (home / "old.md").write_text("a lesson\n")
        os.utime(home / "old.md", (time.time() - 3600,) * 2)
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "CLAUDE_PLUGIN_DATA": str(data)}
        for name in ("HOMEWORK_WRAP_UP", "HOMEWORK_DATA"):
            environment.pop(name, None)

        def stop(session, **extra):
            path = root / f"{session}.jsonl"
            path.write_text(json.dumps({"entrypoint": "cli"}) + "\n")
            payload = json.dumps({"session_id": session, "transcript_path": str(path), "cwd": str(repository)})
            return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, env={**environment, **extra})

        def case(name, session, wanted, **extra):
            run = stop(session, **extra)
            right = f"dream due, {wanted} memory files changed since the last, of 8" in run.stdout if wanted else run.stdout == ""
            held.append(right and run.returncode == 0)
            print(f"ok {name}" if held[-1] else f"FAIL {name}: {run.stdout}{run.stderr}")

        case("the-first-stop-starts-the-count", "s0", 0)
        for number in range(5):
            (home / f"new-{number}.md").write_text("a lesson\n")
        for folder in (home, home / "repo"):
            (folder / "more.md").write_text("a lesson\n")
        os.utime(home / "old.md", (time.time(), (home / "old.md").stat().st_mtime))  # a read's access time, which a mount may not keep
        (home / "dangling.md").symlink_to(root / "nowhere")
        (home / "linked").symlink_to(home / "repo")  # one folder listed twice
        (home / "MEMORY.md").write_text("# Memory\n")
        case("seven-writes-are-too-few", "s1", 0)
        (own / "more.md").write_text("a lesson\n")
        lock = data / "dream.lock"
        lock.touch()
        case("a-running-dream-holds-the-ask", "s1", 0)
        lock.unlink()
        for name in ("dejavu", "habit"):
            (data / name).mkdir()
            (data / name / "last-map").touch()
        case("a-fresh-look-holds-the-ask", "s1", 0)
        old = time.time() - 25 * 3600
        os.utime(data / "dejavu" / "last-map", (old, old))
        case("no-home-asks-nothing", "s1", 0, CLAUDE_CONFIG_DIR=str(root))
        case("eight-writes-are-due", "s1", 8)
        case("a-session-is-asked-once", "s1", 0)
        case("another-session-is-asked", "s2", 8)
        subprocess.run([sys.executable, str(HOOK), "ended", "dream"], check=True, capture_output=True, env=environment)
        case("a-dream-starts-the-count-again", "s3", 0)
        for number in range(8):
            (home / f"new-{number}.md").write_text("a later lesson\n")
            os.utime(home / f"new-{number}.md", (time.time() + 60,) * 2)  # after the end, however coarse the disk's clock
        case("a-session-asked-before-is-asked-for-the-next-dream", "s1", 8)
        fresh = root / "fresh"
        run = subprocess.run([sys.executable, str(HOOK), "ended", "dream"], capture_output=True, text=True, env={**environment, "CLAUDE_PLUGIN_DATA": str(fresh)})
        held.append(run.returncode == 0 and "since" in json.loads((fresh / "due.json").read_text())["dream"])
        print("ok an-end-with-no-count-kept-starts-one" if held[-1] else f"FAIL an-end-with-no-count-kept-starts-one: {run.stderr}")
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
