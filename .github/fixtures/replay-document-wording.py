#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a throwaway repository with a README that asks for the old interpreter, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the
last line when all hold, else `FAIL`.

usage: replay-document-wording.py

`.github/check-repository.py --skip-fixtures` on the planted repository must print a `python` line naming the README, and on this repository none.
Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
PLANTED = "Needs Python 3." + "9 or later.\n"


def python_lines(root):
    result = subprocess.run([sys.executable, str(CHECK), "--skip-fixtures", str(root)], capture_output=True, text=True)
    return sorted(line.split(":")[0] for line in result.stdout.splitlines() if line.startswith("python "))


def case(name, problems):
    print("ok " + name if not problems else "FAIL {}: {}".format(name, problems))
    return not problems


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        (root / "README.md").write_text(PLANTED)
        subprocess.run(["git", "init", "-q", work], check=True)
        subprocess.run(["git", "-C", work, "add", "-A"], check=True)
        planted = python_lines(root)
    holds = case("a README that asks for the old interpreter is named", [] if planted == ["python README.md"] else "got {}".format(planted))
    holds = case("no document of the repository asks for it", python_lines(CHECK.parents[1])) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
