#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay each page path a build cannot write, and find it refused with its cause and no traceback.

usage: replay-page-refusals.py

The system fixture contract parcel-locker is built by system's `make-page.py` at each path: a link into a missing folder, a link to
itself, a new page in a folder no one may write, a built page no one may write, a page under a file, and a file that is no built
page. Each build must exit 1 with no traceback, print the cause `lib/page_parts.py` names for that path, and leave the path as it
was. A built page anyone may write in a folder no one may write is rewritten in place, so its build must exit 0.
It prints `PASS <path>` or `FAIL <path>: <reason>` per path, then PASS or FAIL, and exits 0 or 1."""

import pathlib
import subprocess
import sys
import tempfile

PLUGIN = pathlib.Path(__file__).resolve().parents[2]
BUILDER = PLUGIN / "skills" / "system" / "scripts" / "make-page.py"
CONTRACT = PLUGIN / "skills" / "system" / "fixtures" / "parcel-locker.json"


def paths(folder):
    """Each path's name, the page path a build is given, and the words its refusal must hold, or None for a path that builds, with
    the path made under FOLDER."""
    (folder / "into-gone.html").symlink_to(folder / "gone" / "page.html")
    (folder / "loop.html").symlink_to(folder / "loop.html")
    (folder / "shut").mkdir()
    for page in (folder / "shut" / "built.html", folder / "locked.html"):
        subprocess.run([sys.executable, str(BUILDER), str(CONTRACT), str(page)], capture_output=True, check=True)
    (folder / "locked.html").chmod(0o444)
    (folder / "shut").chmod(0o555)
    (folder / "file").write_text("no folder\n")
    (folder / "old.html").write_text("old\n")
    return [
        ("a link into a missing folder", folder / "into-gone.html", "gone is no folder"),
        ("a link to itself", folder / "loop.html", "loop.html cannot be followed"),
        ("a new page in a folder no one may write", folder / "shut" / "page.html", "shut cannot be written"),
        ("a built page no one may write", folder / "locked.html", "locked.html cannot be written"),
        ("a built page in a folder no one may write", folder / "shut" / "built.html", None),
        ("a page under a file", folder / "file" / "page.html", "page.html cannot be followed"),
        ("a file that is no built page", folder / "old.html", "delete it to build again"),
    ]


def state(path):
    """What PATH holds now, so a refused build is seen to leave it as it was."""
    if path.is_symlink():
        return ("link", str(path.readlink()))
    try:
        return ("file", path.read_bytes())
    except OSError as e:
        return ("none", e.errno)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    lines = []
    with tempfile.TemporaryDirectory(prefix="page-refusals-") as folder:
        folder = pathlib.Path(folder)
        try:
            for name, page, cause in paths(folder):
                before = state(page)
                done = subprocess.run([sys.executable, str(BUILDER), str(CONTRACT), str(page)], capture_output=True, text=True)
                said = done.stdout + done.stderr
                missed = [why for why, wrong in (
                    (f"exit {done.returncode}, not {0 if cause is None else 1}", done.returncode != (0 if cause is None else 1)),
                    ("a traceback", "Traceback" in said),
                    (f"no {cause!r}", cause is not None and cause not in said),
                    ("the path changed", cause is not None and state(page) != before),
                ) if wrong]
                lines.append(f"FAIL {name}: {'; '.join(missed)}: {said.strip()[:200]!r}" if missed else f"PASS {name}")
        finally:
            (folder / "shut").chmod(0o755)
    print("\n".join(lines))
    passed = all(line.startswith("PASS") for line in lines)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
