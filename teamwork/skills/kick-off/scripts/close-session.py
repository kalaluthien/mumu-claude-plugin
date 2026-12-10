#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Close a named session once it stops working: send it its exit, answer the dialogs it shows, then close its tab.

usage: close-session.py <name> [--force] [--remove-worktree] [--repository <folder>]

Another session's close is refused, exit 2, while a task it holds has an open `BLOCKED:` no `DECIDED:` answered, printing that task's url and question,
since its worker waits on that answer; `--force` closes it anyway. `--repository` names the checkout, main or worktree, whose board that wait is read from. A session closing itself runs detached, so it closes once the turn ends. TEAMWORK_CLOSE_SESSION_TIMEOUT (default 3600) bounds the
wait in seconds.

`--remove-worktree` then runs remove-worktree.py on `<name>` from the home folder, once the session is closed or was not live, whatever that removal keeps,
and never while the session lives, since a session whose worktree is gone fails every later call; another session's close prints its output, and a
session closing itself appends the close's and the removal's output to `.teamwork/close-session/closed.log` in the main checkout."""
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import data_folder  # noqa: E402
import session  # noqa: E402
import task_state  # noqa: E402
import usage_parser  # noqa: E402

REMOVE_WORKTREE = pathlib.Path(__file__).resolve().parent / "remove-worktree.py"
# the interpreter outside uv's cache, which stays when the `uv run` that started a detached close has exited and removed its environment
BARE_PYTHON = getattr(sys, "_base_executable", None) or sys.executable

# kept TEAMWORK_CLOSE_SESSION_TIMEOUT as a seam: a replay waits seconds, not the hour a live session gets
TIMEOUT, POLL = float(os.environ.get("TEAMWORK_CLOSE_SESSION_TIMEOUT", 3600)), 1.0


def close(name):
    deadline = time.time() + TIMEOUT
    while (listed := session.agent(name)) and listed.get("agent_status") == "working":
        if time.time() >= deadline:
            sys.exit(f"close-session.py: {name} still at work after {TIMEOUT:g}s; nothing closed.")
        time.sleep(POLL)
    if not listed:
        return print(f"{name} is not live; nothing to close.")
    if listed.get("agent_status") != "blocked":  # a blocked session already shows a dialog and refuses a prompt
        session.prompt(name, agent.EXIT)  # the name, which herdr resolves on each call, since it may move the pane
    answered = set()
    while (now := session.agent(name)) and time.time() < deadline:
        listed, screen = now, session.screen(name)  # the latest read, whose tab close shuts
        for text, key in agent.DIALOGS:
            if text in screen and text not in answered:
                session.send_keys(name, key)
                answered.add(text)
                break
        time.sleep(POLL)
    if session.agent(name):
        sys.exit(f"close-session.py: {name} is still live after {TIMEOUT:g}s; its tab stays open.")
    closed = session.close(listed)
    print(f"{name} exited and its {closed} closed." if closed else f"{name} exited; its pane was already closed, so nothing more closed.")


def remove_worktree(name, root):
    """remove-worktree.py's exit code for NAME, its output passed through; run from the home folder, since it refuses a caller standing in the worktree it removes."""
    sys.stdout.flush()
    return subprocess.run([BARE_PYTHON, REMOVE_WORKTREE, *(["--repository", str(root)] if root else []), name], cwd=pathlib.Path.home(), timeout=TIMEOUT).returncode


def waiting(name):
    """Each open question on an open task whose recorded holders name NAME, as (task url, question line); none when the board cannot be read."""
    try:
        found = board.tasks("open") or []
    except LookupError:  # outside a repository there is no board to read
        return []
    return [(task.get("url", f"#{task['number']}"), task_state.first_line(question["ask"]))
            for task in found if name in ((task_state.holder_values(task) or [[]])[-1])
            for question in task_state.open_questions(task)]


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    force, removing = "--force" in args, "--remove-worktree" in args
    args = [arg for arg in args if arg not in ("--force", "--remove-worktree")]
    if len(args) != 1 or args[0].startswith("-"):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "name"))
    name, root = args[0], data_folder.main_checkout()
    own = session.own_name() == name
    if not own and not force and (asked := waiting(name)):
        for url, question in asked:
            print(f"{url} {question}")
        print(f"close-session.py: {name} waits on {len(asked)} open question(s) above; answer each by `decide --answers <url>`, or pass --force; nothing closed.", file=sys.stderr)
        return 2
    if own and not os.environ.get("TEAMWORK_CLOSE_SESSION_DETACHED"):  # detached, so it outlives the Bash call that asked for it
        log = subprocess.DEVNULL
        if removing and root:  # its output is read after the session is gone, so it goes to a file
            (folder := data_folder.folder("close-session")).mkdir(parents=True, exist_ok=True)
            log = open(folder / "closed.log", "a")
        # --force, since a session closing itself was never held by its own open question, and the detached run no longer reads as that session
        subprocess.Popen([sys.executable, __file__, name, "--force", *(["--remove-worktree"] if removing else [])], env={**os.environ, "TEAMWORK_CLOSE_SESSION_DETACHED": "1"},
                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"{name} closes once this turn ends" + (f", then its worktree is removed, the output appended to {log.name}." if removing and root else "."))
        return 0
    close(name)  # exits on a session still live, so its worktree is never removed under it
    return remove_worktree(name, root) if removing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
