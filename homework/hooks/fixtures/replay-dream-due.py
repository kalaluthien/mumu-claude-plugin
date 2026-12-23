#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook over scratch memory folders, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when all hold,
else `FAIL`.

usage: replay-dream-due.py"""

import json
import os
import pathlib
import shutil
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
        for folder in (config, home, data):
            folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        (home / "old.md").write_text("a lesson\n")
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "CLAUDE_PLUGIN_DATA": str(data)}
        environment.pop("HOMEWORK_WRAP_UP", None)

        def stop(session, active=False, cwd=repository, **extra):
            path = root / f"{session}.jsonl"
            path.write_text(json.dumps({"entrypoint": "cli"}) + "\n")
            payload = json.dumps({"session_id": session, "transcript_path": str(path), "cwd": str(cwd), "stop_hook_active": active})
            return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, env={**environment, **extra})

        def case(name, session, *wanted, **extra):
            run = stop(session, **extra)
            said = json.loads(run.stdout)["reason"] if run.stdout else ""
            held.append(run.returncode == 0 and all(part in said for part in wanted) and bool(said) == bool(wanted))
            print(f"ok {name}" if held[-1] else f"FAIL {name}: {run.stdout}{run.stderr}")

        def later(days):
            """Every ask so far, put days back."""
            state = json.loads((data / "due.json").read_text())
            state["dream"] = {place: moment - days * 86400 for place, moment in state["dream"].items()}
            (data / "due.json").write_text(json.dumps(state))

        full = f"{home} holds 41000 bytes of 40000"
        case("a-first-stop-within-the-budget-asks-nothing", "s0")
        later(6)
        case("six-days-ask-nothing", "s0")
        later(1)
        case("a-week-is-due-for-each-place", "s1", "dream due", f"{repository} had none for a week", f"{home} had none for a week")
        case("the-next-session-is-not-asked-again", "s2")
        (home / "MEMORY.md").write_text("x" * 41000)
        later(2)
        case("an-index-counts-for-nothing", "s3")
        (home / "more.md").write_text("x" * (41000 - (home / "old.md").stat().st_size))
        case("a-stop-the-hook-caused-is-not-asked", "s4", active=True)
        case("a-full-folder-is-due-before-the-week", "s4", full)
        case("a-running-dream-has-a-day", "s5")
        later(1)
        case("a-folder-still-full-is-due-the-next-day", "s6", full)
        (home / "repository").mkdir()
        (home / "repository/own.md").write_text("x" * 42000)
        case("a-new-full-folder-asks-once-a-day", "s7")
        later(1)
        case("the-repositorys-own-memory-counts", "s7", full, f"{home}/repository holds 42000 bytes")
        later(1)
        case("with-no-home-the-projects-own-folder-counts", "s7", CLAUDE_CONFIG_DIR=str(root))
        case("the-ask-names-the-full-folder-alone", "s8", full)
        for path in (home / "more.md", home / "repository/own.md"):
            path.write_text("short\n")
        later(7)
        (home / "repository/own.md").write_text("x" * 42000)
        state = json.loads((data / "due.json").read_text())
        state["dream"][str(repository.resolve())] = time.time() - 7 * 86400 + 3600  # its own week ends an hour after the others'
        (data / "due.json").write_text(json.dumps(state))
        case("one-ask-covers-every-place", "s9", f"{home} had none for a week", f"{home}/repository holds")
        state = json.loads((data / "due.json").read_text())
        state["dream"][str(repository.resolve())] -= 3600
        (data / "due.json").write_text(json.dumps(state))
        case("so-one-whose-week-ends-later-asks-no-second-time", "s10")
        bare, apart = root / "tool.git", root / "apart"
        git = ["git", "-c", "user.name=x", "-c", "user.email=x@localhost", "-C"]
        subprocess.run([*git, str(repository), "commit", "-q", "--allow-empty", "-m", "first"], check=True)
        subprocess.run([*git, str(root), "clone", "-q", "--bare", str(repository), str(bare)], check=True)
        subprocess.run([*git, str(bare), "remote", "set-url", "origin", "https://example.invalid/me/tool.git"], check=True)
        subprocess.run([*git, str(bare), "worktree", "add", "-q", str(apart), "-b", "work"], check=True)
        (home / "tool").mkdir()
        (home / "tool/own.md").write_text("x" * 42000)
        case("a-folder-first-seen-full-waits-a-day", "s11", cwd=apart)
        later(1)
        case("a-bare-repositorys-worktree-is-due-for-its-own-memory", "s11", f"{home}/tool holds 42000 bytes", cwd=apart)
        for folder in ("one", "two"):
            subprocess.run([*git, str(root), "clone", "-q", "--bare", str(repository), str(root / f"bares/{folder}.git")], check=True)
            subprocess.run([*git, str(repository), "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(repository), folder], check=True, capture_output=True)
        for kind, first, second in (("submodule", repository / "one", repository / "two"), ("bare-repository", root / "bares/one.git", root / "bares/two.git")):
            stop("s13", cwd=first)
            stop("s13", cwd=second)
            keys = json.loads((data / "due.json").read_text())["dream"]
            held.append(sum(key.endswith(("/one", "/two") if kind == "submodule" else ("/one.git", "/two.git")) for key in keys) == 2)
            print(f"{'ok' if held[-1] else 'FAIL'} each-{kind}-of-one-folder-has-its-own-week" + ("" if held[-1] else f": {list(keys)}"))
        tools, other = root / "tools", root / "other data"
        tools.mkdir()
        (tools / "git").write_text(f'#!/bin/sh\ncase "$*" in *path-format*) exit 1;; esac\nexec {shutil.which("git")} "$@"\n')
        (tools / "git").chmod(0o755)
        run = stop("s12", PATH=f"{tools}:{os.environ['PATH']}", CLAUDE_PLUGIN_DATA=str(other))
        held.append(run.returncode == 0 and str(repository.resolve()) in json.loads((other / "due.json").read_text())["dream"])
        print("ok no-answer-from-git-keeps-the-folder-as-key" if held[-1] else f"FAIL no-answer-from-git-keeps-the-folder-as-key: {run.stderr}")
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
