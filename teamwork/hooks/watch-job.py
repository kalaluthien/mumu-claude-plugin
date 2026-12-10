#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run a background wait loop by the caller's shell in the watcher's own process group, and end that group once nothing can still want what it waits for.

usage: watch-job.py <command>

The loop's roots are the session that started it, the `CLAUDE_PID` process, the folder it runs in and the folder holding each path its command names,
each as it is when the loop starts;
once the session is gone, or a root folder stays gone for GRACE_SECONDS, it prints why to stderr and ends its process group, as a supervisor
reaps an orphan, which ends the background shell that ran it, so a job that removes a root folder itself and runs on past the grace is ended
too. Otherwise it passes the loop's output through and exits with its status."""

import os
import pathlib
import re
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import usage_parser  # noqa: E402

POLL_SECONDS = 1
# a folder a command removes and makes again, as a fresh scratch folder, is gone only for a moment
GRACE_SECONDS = 5
# an absolute path in the command's text, ended by what the shell reads as no part of a word
PATH = re.compile(r"(?<![\w.$}-])/[^\s'\"`;|&<>(){}$*?]+")
def roots(command):
    """The folder it runs in, and the folder holding each path COMMAND names, when that folder exists now; a named path is no root itself,
    since a loop may wait for it to come or go."""
    found = {pathlib.Path.cwd()}
    for text in PATH.findall(command):
        path = pathlib.Path(text)
        if path.parent.is_dir():
            found.add(path.parent)
    return found


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) != 1 or args[0].startswith("-"):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "command"))
    command = args[0]
    folders = roots(command)
    session = int(os.environ["CLAUDE_PID"]) if os.environ.get("CLAUDE_PID", "").isdigit() else None
    # the loop stays in this group, which a stop of the background task ends whole, so the watcher never leaves an orphan of its own
    # the shell Bash ran the call in, since a loop written for zsh fails under bash; bash when that shell is unset or missing
    shell = os.environ.get("SHELL") or ""
    job = subprocess.Popen([shell if os.path.isfile(shell) else "bash", "-c", command])
    missing = {}
    while job.poll() is None:
        time.sleep(POLL_SECONDS)
        now = time.monotonic()
        for folder in folders:
            missing[folder] = (missing.get(folder) or now) if not folder.exists() else None
        gone = [folder for folder, since in missing.items() if since is not None and now - since >= GRACE_SECONDS]
        why = f"its session's process {session} is gone" if session and not alive(session) else f"{gone[0]} is gone" if gone else None
        if why and job.poll() is None:
            print(f"watch-job: ended this wait loop, since {why}, so nothing can still want what it waits for", file=sys.stderr, flush=True)
            # the watcher outlives its own signal and exits as `uv run` did on it, 128 plus its number, since the shell that runs it may exec it in its place
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            os.killpg(os.getpgid(0), signal.SIGTERM)
            job.wait()
            return 128 + signal.SIGTERM
    return job.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
