#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask `.github/check-merge.py --when` about two sides of a throwaway git repository that change the same or other files, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` or `FAIL`; exit 1 on any fail.

usage: replay-merge-policy.py

Two sides that share no file, or only a manifest whose `version` alone moved, land first and are checked behind; two that share a file, under its old name too after a rename, are checked first."""

import json
import pathlib
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "check-merge.py"
MANIFEST = "one/.claude-plugin/plugin.json"
START = {"a.txt": "a\n" * 20, "b.txt": "b\n" * 20, MANIFEST: {"name": "one", "version": "1.0.0"}}


def raised(version, **more):
    return {MANIFEST: {"name": "one", "version": version, **more}}


# name: (the files the base's move writes, those the merge writes, the answer), a None file removed
CASES = {
    "no shared file": ({"a.txt": "base\n"}, {"b.txt": "merge\n"}, "behind"),
    "a shared file": ({"a.txt": "base\n"}, {"a.txt": "a\n" * 20 + "merge\n"}, "first"),
    "a file both add": ({"new.txt": "base\n"}, {"new.txt": "merge\n"}, "first"),
    "a file the merge renames": ({"a.txt": "a\n" * 20 + "base\n"}, {"a.txt": None, "c.txt": "a\n" * 20}, "first"),
    "a file the base renamed": ({"a.txt": None, "c.txt": "a\n" * 20}, {"a.txt": "a\n" * 20 + "merge\n"}, "first"),
    "a version both raise": ({"a.txt": "base\n", **raised("1.0.1")}, {"b.txt": "merge\n", **raised("1.0.2")}, "behind"),
    "a manifest one changes beside its version": (raised("1.0.1"), raised("1.0.2", description="new"), "behind"),
    "a manifest both change": (raised("1.0.1", description="base"), raised("1.0.2", description="merge"), "first"),
    "a manifest the base removes": ({MANIFEST: None}, raised("1.0.2", description="merge"), "first"),
    "a version line of another file": ({"package.json": {"version": "1"}}, {"package.json": {"version": "2"}}, "first"),
    "a base that did not move": ({}, {"a.txt": "merge\n"}, "behind"),
}


def commit(root, files):
    """The commit of FILES over what ROOT holds."""
    for name, text in files.items():
        path = root / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if isinstance(text, str) else json.dumps(text))
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "files")
    return git(root, "rev-parse", "HEAD").strip()


def git(root, *argv):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True, text=True).stdout


def ask(root, *revisions):
    done = subprocess.run([sys.executable, str(SCRIPT), "--when", *revisions], cwd=root, capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    holds = True
    for name, (theirs, ours, answer) in CASES.items():
        with tempfile.TemporaryDirectory() as work:
            root = pathlib.Path(work)
            git(root, "init", "-q")
            fork = commit(root, START)
            base = commit(root, theirs)
            said = ask(root, fork, base, commit(root, ours))
            unknown = ask(root, "0" * 40, base, base)
        good = said == (0, answer) and unknown[0] != 0 and not unknown[1]  # one it cannot answer gets no word, so it is checked first
        print(f"ok {name}" if good else f"FAIL {name}: {said}, wanted {answer}; for a commit git does not hold {unknown}")
        holds = holds and good
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
