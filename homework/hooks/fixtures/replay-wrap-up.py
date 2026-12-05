#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook while other runs of it change the same state, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line
when all hold, else `FAIL`.

usage: replay-wrap-up.py

Case `parallel-stops`: a stop held in its `git` call, by a stand-in, loses no change made meanwhile, whether another session's stop, which asks, a
session's outcome or a dream's end, and neither an outcome nor a dream's end held in its read of the state loses a stop made meanwhile; a reader that
opened the state before a save still reads it whole, a stop whose `git` never answers ends and asks nothing, and an outcome for a home with no state
writes nothing there.
Case `help-is-no-transcript`: `--help` and `-h`, after `dreamed` too, print the usage, exit 0, and another flag prints it to stderr, exit 2. Standard library only, Python 3.14."""

import errno
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HOOK = pathlib.Path(__file__).resolve().parents[1] / "signal-wrap-up.py"
CALLS = 25  # the hook's first retro limit, so each session is asked
WAIT = 50  # tenths of a second the stand-in holds a stop for the other run to end, which a locked one cannot
BESIDE = 0.5  # seconds a run beside a held one gets to save before the release, which one lacking the lock takes
GIT = f"""#!/bin/sh
[ "$1 $3 $4" = "-C rev-parse --show-toplevel" ] && [ "$2" = "$WANTED" ] || exit 1
if [ -n "$HUNG" ]; then exec sleep 60; fi
if [ -n "$HELD" ]; then
  touch "$HELD.in"
  tries=0
  while [ ! -e "$HELD.out" ] && [ $tries -lt {WAIT} ]; do sleep 0.1; tries=$((tries + 1)); done
fi
pwd
"""


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    held = []

    def case(name, faults):
        held.append(not faults)
        print(f"FAIL {name}: {'; '.join(faults)}" if faults else f"ok {name}")

    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        config, home = root / "config", root / "home" / "memory"
        for folder in (config, root / "bin"):
            folder.mkdir()
        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        (root / "bin" / "git").write_text(GIT)
        (root / "bin" / "git").chmod(0o755)
        state = home.parent / "memory.wrap-up.json"
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "PATH": f"{root / 'bin'}{os.pathsep}{os.environ['PATH']}"}
        for name in ("HOMEWORK_WRAP_UP", "HELD", "HUNG"):
            environment.pop(name, None)

        def start(session, bare=False, **extra):
            """Stop SESSION, its payload naming the folder `work`, or none when BARE; the stand-in `git` answers only when asked about that folder, or `.`."""
            path = root / f"{session}.jsonl"
            calls = [{"type": "tool_use", "id": f"t{number}", "name": "Read", "input": {}} for number in range(CALLS)]
            path.write_text("".join(json.dumps(entry) + "\n" for entry in ({"entrypoint": "cli"}, {"message": {"content": calls}})))
            run = subprocess.Popen([sys.executable, str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env={**environment, "WANTED": "." if bare else work, **extra})
            run.stdin.write(json.dumps({"session_id": session, "transcript_path": str(path), **({} if bare else {"cwd": work})}).encode())
            run.stdin.close()
            return run

        def beside(slow, release, other):
            """Run OTHER, which returns its process, then RELEASE the held run SLOW."""
            second = other()
            try:
                second.wait(timeout=BESIDE)
            except subprocess.TimeoutExpired:
                pass
            release()
            return [] if slow.wait(timeout=30) == 0 and second.wait(timeout=30) == 0 else [f"a run beside {slow.args[2:]} failed"]

        def reading(words, other):
            """Run OTHER while the run of WORDS is between its read of the state and its save, the read held by a pipe in the state file's place."""
            kept = state.read_text()
            state.unlink()
            os.mkfifo(state)
            slow = command(*words)
            until = time.monotonic() + 30
            while True:
                try:  # opens only once the run reads, and a run that never does must not hold the runner
                    pipe = open(os.open(state, os.O_WRONLY | os.O_NONBLOCK), "w", encoding="utf-8")
                    break
                except OSError as error:
                    if error.errno != errno.ENXIO:
                        raise
                    if slow.poll() is not None or time.monotonic() > until:
                        slow.kill()
                        state.unlink()
                        state.write_text(kept)
                        return [f"{words[0]} never read the state"]
                    time.sleep(0.05)
            (root / "spare").write_text(kept)
            os.replace(root / "spare", state)

            def release():
                pipe.write(kept)
                pipe.close()

            return beside(slow, release, other)

        def during(session, other):
            """Run OTHER, which returns its process, while a stop of SESSION is held."""
            mark = root / session
            slow = start(session, HELD=str(mark))
            until = time.monotonic() + 30
            while not pathlib.Path(f"{mark}.in").exists() and time.monotonic() < until:
                time.sleep(0.05)
            return beside(slow, pathlib.Path(f"{mark}.out").touch, other)

        def command(*words):
            return subprocess.Popen([sys.executable, str(HOOK), *words], stdout=subprocess.DEVNULL, env=environment)

        # a hung `git` holds its stop's lock for the hook's whole git limit, so that stop runs beside the rest in a home of its own
        hung_config, hung_home = root / "hung-config", root / "hung-home" / "memory"
        hung_config.mkdir()
        (hung_config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(hung_home)}))
        hung = start("hung", HUNG="1", CLAUDE_CONFIG_DIR=str(hung_config))
        faults = during("slow-1", lambda: start("quick"))
        asked = json.loads(state.read_text())["asked"]
        faults += [f"asked lost {name}" for name in ("slow-1", "quick") if name not in asked]
        saved = json.loads(state.read_text())
        state.write_text(json.dumps({**saved, "threshold": 8, "dreamed": 1, "pending": {"quick": True}}))
        faults += during("slow-2", lambda: command("outcome", str(home), "quick", "empty"))
        saved = json.loads(state.read_text())
        faults += [f"an outcome was lost: {saved}"] if saved["threshold"] != 9 or "quick" in saved["pending"] else []
        faults += during("slow-3", lambda: command("dreamed", str(home)))
        saved = json.loads(state.read_text())
        faults += [f"a dream's end was lost: {saved}"] if saved["dreamed"] == 1 else []
        asked = saved["asked"]
        faults += [f"asked lost {name}" for name in ("slow-2", "slow-3") if name not in asked]
        for number, words in enumerate((("outcome", str(home), "slow-1", "filed"), ("dreamed", str(home)))):
            state.write_text(json.dumps({**saved, "pending": {"slow-1": True}}))
            faults += reading(words, lambda: start(f"beside-{number}"))
            faults += [] if f"beside-{number}" in json.loads(state.read_text())["asked"] else [f"a stop beside {words[0]} was lost"]
        faults += [] if start("bare", bare=True).wait(timeout=30) == 0 and "bare" in json.loads(state.read_text())["asked"] else ["a stop with no folder asked nothing"]
        before = state.read_text()
        with open(state, encoding="utf-8") as reader:
            faults += [] if start("later").wait(timeout=30) == 0 else ["a later stop failed"]
            faults += [] if reader.read() == before and state.read_text() != before else ["a save rewrote the file a reader held"]
        try:
            hung_state = hung_home.parent / "memory.wrap-up.json"
            faults += [] if hung.wait(timeout=30) == 0 and "hung" not in (json.loads(hung_state.read_text())["asked"] if hung_state.exists() else []) else ["a hung git asked or failed"]
        except subprocess.TimeoutExpired:
            faults.append("a hung git held the stop")
        absent = root / "absent" / "memory"
        faults += [] if command("outcome", str(absent), "quick", "empty").wait(timeout=30) == 0 and not absent.parent.exists() else ["an outcome wrote under a home with no state"]
        case("parallel-stops", faults)

        faults = []
        for words, code in ((["--help"], 0), (["-h"], 0), (["dreamed", "--help"], 0), (["--no-such"], 2)):
            run = subprocess.run([sys.executable, str(HOOK), *words], capture_output=True, text=True, env=environment, cwd=work)
            if run.returncode != code or "usage: signal-wrap-up.py" not in (run.stderr if code else run.stdout):
                faults.append(f"{words} exited {run.returncode}: {run.stdout}{run.stderr}")
        case("help-is-no-transcript", faults)
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
