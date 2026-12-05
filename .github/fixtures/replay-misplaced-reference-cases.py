#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant playbooks in a throwaway skill and run `.github/list-misplaced-references.py` on it; print `ok <case>` or `FAIL <case>: <output>` per case, then `PASS` when all hold, else `FAIL` and exit 1.

usage: replay-misplaced-reference-cases.py"""
import pathlib
import subprocess
import sys
import tempfile

LIST = pathlib.Path(__file__).resolve().parents[1] / "list-misplaced-references.py"
# name: (the playbook's text, whether it is listed)
CASES = {
    "numbered steps with no heading are listed": ("# Probe\n\nProbe a thing.\n\n1. Do it.\n", True),
    "numbered steps before the first heading are listed": ("# Probe\n\n1. Do it.\n\n## Rules\n\n- Once.\n", True),
    "numbered steps under a heading are not listed": ("# Probe\n\nProbe a thing.\n\n## Steps\n\n1. Do it.\n", False),
    "a playbook with no numbered list is not listed": ("# Probe\n\nProbe a thing, as of 2026.\n", False),
}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    failed = 0
    for name, (text, listed) in CASES.items():
        with tempfile.TemporaryDirectory() as folder:
            playbook = pathlib.Path(folder) / "plugin" / "skills" / "skill" / "references" / "probe.md"
            playbook.parent.mkdir(parents=True)
            playbook.write_text(text)
            done = subprocess.run([str(LIST), folder], capture_output=True, text=True, timeout=60)
        held = done.returncode == int(listed) and ("numbered steps come before" in done.stdout) == listed
        failed += not held
        print(f"ok {name}" if held else f"FAIL {name}: exit {done.returncode}: {done.stdout}{done.stderr}")
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
