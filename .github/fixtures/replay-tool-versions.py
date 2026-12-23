#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a plugin that relies on a stand-in `claude` and `herdr`, change their versions, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the last line when
all hold, else `FAIL`.

usage: replay-tool-versions.py

`.github/compare-tool-versions.py` must print no note while both programs hold what the plugin relies on, one text of it stored as UTF-16; compare nothing again at an unchanged version,
but for a mark added since; name after an update each missing option, dialog text, transcript field, hook event, variable, herdr verb and herdr option with its file and line, at every
call until the program has it again or the code relies on it no more; and say so for a program that is not installed or answers no `--version`, and for a mark that names no text.
`.github/check-repository.py --skip-fixtures` must print the same notes and exit 0. Standard library only, Python 3.14."""

import os
import pathlib
import subprocess
import sys
import tempfile

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]
HOOKS = '{\n  "hooks": {\n    "Stop": []\n  }\n}\n'
# each line relies on what its comment or its call says
CODE = '''DIALOG = "Work is running"  # relies on claude
ARGUMENTS = ["--name", 1, "--folder", 2]  # relies on claude
FIELD = 'turnKind'  # relies on claude: `turnKind`
PID = "CLAUDE_PID"
WIDE = "a wide text"  # relies on claude
LISTED = run("herdr", "agent", "list", "--json")
CLOSED = herdr("pane", "close", PID)
SHUT = herdr(PID, "close")  # relies on herdr: `tab close --now`
'''
TEXTS = ("Stop", "Work is running", "--name", "--folder", "turnKind", "CLAUDE_PID", "a wide text")
VERBS = {"agent list": "--json", "pane close": "", "tab close": "--now"}


class Machine:
    def __init__(self, work):
        self.root, self.bin, self.asked = work / "root", work / "bin", work / "asked"
        (self.root / "p" / ".claude-plugin").mkdir(parents=True)
        (self.root / "p" / "hooks").mkdir()
        self.bin.mkdir()
        (self.root / "p" / ".claude-plugin" / "plugin.json").write_text('{"name": "p", "version": "0.1.0"}\n')
        (self.root / "p" / "hooks" / "hooks.json").write_text(HOOKS)
        self.code = self.root / "p" / "code.py"
        self.code.write_text(CODE)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.environment = {**os.environ, "PATH": f"{self.bin}{os.pathsep}/usr/bin{os.pathsep}/bin", "CLAUDE_CONFIG_DIR": str(work / "config"), "PYTHONDONTWRITEBYTECODE": "1"}

    def install(self, version, texts=TEXTS, verbs=VERBS, status=0):
        wide = b"".join(text.encode("utf-16-le") for text in texts if " wide " in text)
        plain = "\n".join(f"# {text}" for text in texts if " wide " not in text)
        options = " ".join(text for text in texts if text.startswith("--"))
        self.write("claude", f"#!/bin/sh\n[ $1 = --version ] && echo '{version} (Claude Code)' && exit {status}\necho 'Options: {options}'\nexit 0\n# --folder-only --name-only\n{plain}\n# ".encode() + wide)
        helps = "".join(f"'{verb} --help') echo 'Usage: herdr {verb} {option}';;\n" for verb, option in verbs.items())
        self.write("herdr", f"#!/bin/sh\necho \"$*\" >> {self.asked}\ncase \"$*\" in\n--version) echo 'herdr {version}'; exit {status};;\n{helps}*) exit 2;;\nesac\n".encode())

    def write(self, name, code):
        (self.bin / name).write_bytes(code)
        (self.bin / name).chmod(0o755)

    def call(self, script="compare-tool-versions.py", *flags):
        """(its note lines, its last line, its exit status)."""
        done = subprocess.run([sys.executable, str(SCRIPTS / script), *flags, str(self.root)], capture_output=True, text=True, env=self.environment)
        lines = done.stdout.splitlines() or [done.stderr[-300:]]
        return [line for line in lines if line.startswith("note ")], lines[-1], done.returncode


def missing(machine, version, *wanted):
    """What differs from one note for each of WANTED, (program, line or file, text)."""
    notes, last, status = machine.call()
    found = [f"note p/{where}: {'herdr ' if program == 'herdr' else ''}{version}{' (Claude Code)' if program == 'claude' else ''} of {program} no longer has `{text}`," for program, where, text in wanted]
    return None if status == 0 and len(notes) == len(found) and all(any(note.startswith(line) for note in notes) for line in found) and last.endswith(f", {len(found)} missing") else (notes, last, status)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    failed = 0

    def case(name, problem):
        nonlocal failed
        failed += bool(problem)
        print(f"FAIL {name}: {problem}" if problem else f"ok {name}")
    with tempfile.TemporaryDirectory() as work:
        machine = Machine(pathlib.Path(work))
        machine.install("1.0")
        case("both hold it all", missing(machine, "1.0"))
        machine.install("1.0", texts=())
        machine.asked.unlink()
        case("an unchanged version is not compared", missing(machine, "1.0") or (asked := machine.asked.read_text()) != "--version\n" and asked)
        machine.code.write_text(CODE + 'MORE = "a new text"  # relies on claude\n')
        case("a mark added since is", missing(machine, "1.0", ("claude", "code.py:9", "a new text")))
        machine.code.write_text(CODE)
        machine.install("2.0", texts=("Work is running", "--name"), verbs={"agent list": "", "pane close": ""})
        gone = [("claude", "hooks/hooks.json:3", "Stop"), ("claude", "code.py:2", "--folder"), ("claude", "code.py:3", "turnKind"), ("claude", "code.py:4", "CLAUDE_PID"),
                ("claude", "code.py:5", "a wide text"), ("herdr", "code.py:6", "agent list --json"), ("herdr", "code.py:8", "tab close"), ("herdr", "code.py:8", "tab close --now")]
        case("an update names each thing gone", missing(machine, "2.0", *gone))
        case("and again at the next call", missing(machine, "2.0", *gone))
        machine.install("2.1", texts=TEXTS[1:])
        case("a dialog that is back is no more named", missing(machine, "2.1", gone[0]))
        machine.install("2.2", texts=[text for text in TEXTS if text != "Work is running"])
        case("a dialog text gone is", missing(machine, "2.2", ("claude", "code.py:1", "Work is running")))
        notes, last, status = machine.call("check-repository.py", "--skip-fixtures")
        case("the whole check passes the note on and fails nothing for it", None if status == 0 and len(notes) == 1 and "p/code.py:1" in notes[0] and "tell your manager" in notes[0] else (notes, last, status))
        machine.code.write_text(CODE.partition("\n")[2])
        case("a text the code drops is no more named", missing(machine, "2.2"))
        machine.code.write_text("X = 1  # relies on claude\n")
        notes, last, status = machine.call()
        case("a mark with no text is said", None if status == 0 and len(notes) == 1 and "p/code.py:1" in notes[0] and "names no text" in notes[0] else (notes, last, status))
        machine.code.write_text(CODE)
        machine.install("3.0", status=1)
        notes, last, status = machine.call()
        case("a program with no version is said", None if status == 0 and len(notes) == 2 and all("could not be compared" in note for note in notes) else (notes, last, status))
        for name in ("claude", "herdr"):
            (machine.bin / name).unlink()
        notes, last, status = machine.call()
        case("a program not installed is said", None if status == 0 and len(notes) == 2 and all("is not installed" in note for note in notes) else (notes, last, status))
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
