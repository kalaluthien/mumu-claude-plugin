#!/usr/bin/env python3
"""Plant in a throwaway plugin a fixture folder whose runner reads some data files and not others, and reference lines naming paths
that exist, are missing, or are no file path at all, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the last
line when all hold, else `FAIL`.

usage: replay-unread-fixtures.py

Each case runs `.github/list-unreached.py`: on the planted plugin it must list the unread data file, the nested file a runner names only
by its common file name, a folder only a data file names, a file another fixture folder's runner names, a nested file its runner's glob
matches, a file only another folder's glob matches, a `fixtures` call outside `scripts/`, and the missing `${CLAUDE_PLUGIN_ROOT}` and
`<plugin>/<part>` paths alone, leaving the data a runner names by its last two parts, a folder it names, its own glob pattern but not a
checker's, a program of each kind a skill names, a path of a second plugin, a path closing a sentence, a path inside a longer word, a
placeholder, brace, variable or extension after a missing folder, a record, a placeholder, a glob and a path a fixture plants; on this
repository it must exit 0."""

import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
SCAN = REPOSITORY / ".github" / "list-unreached.py"
FIXTURES = "planted/skills/echo/fixtures/"
RUNNER = '''import pathlib  # plants ${CLAUDE_PLUGIN_ROOT}/skills/echo/planted-gone.py
HERE = pathlib.Path(__file__).parent
cases = sorted(HERE.glob("*.case"))
read = (HERE / "read.json").read_text(), (HERE / "pool" / "MEMORY.md"), sorted((HERE / "named").iterdir())
index = "MEMORY.md"  # and reads nest/b.json, inner/c.json and other/fixtures/kept.json
OTHER = pathlib.Path("/tmp")
old = sorted(OTHER.glob("*.old"))
'''
FILES = {
    "planted/.claude-plugin/plugin.json": '{"name": "planted", "version": "0.1.0"}\n',
    "planted/skills/echo/SKILL.md": "---\nname: echo\ndescription: Use when a word must be echoed.\n---\n\n"
    "Run `${CLAUDE_PLUGIN_ROOT}/skills/echo/fixtures/drive-echo.cjs` and read ${CLAUDE_PLUGIN_ROOT}/skills/echo/SKILL.md.\n"
    "never `${CLAUDE_PLUGIN_ROOT}/skills/echo/scripts/gone.py`, nor `planted/skills/lost/`; `planted/1213` is a record,\n"
    "`planted/skills/<name>/` a placeholder and `planted/skills/echo/scripts/run-*.py` a glob.\n"
    "Drive it by drive-echo.ts, drive-echo.tsx, drive-echo.js or drive-echo.sh, never by ${CLAUDE_PLUGIN_ROOT}/GONE.md.\n"
    "Borrow second/skills/tool/SKILL.md; unplanted/skills/gone, planted/skills/gone/<name>, planted/skills/gone/{name},\n"
    "planted/skills/gone/$NAME and planted/skills/gone.<ext> name nothing to check.\n",
    "second/.claude-plugin/plugin.json": '{"name": "second", "version": "0.1.0"}\n',
    "second/skills/tool/SKILL.md": "---\nname: tool\ndescription: Use when a tool is lent.\n---\n",
    FIXTURES + "stale.old": "old\n",
    FIXTURES + "replay-echo.py": RUNNER,
    FIXTURES + "drive-echo.cjs": "// drives the page\n",
    FIXTURES + "read.json": '{"folder": "/hidden/"}\n',
    FIXTURES + "hidden/h.json": "{}\n",
    FIXTURES + "nest/second.case": "2\n",
    FIXTURES + "deep/inner/c.json": "{}\n",
    **{FIXTURES + "drive-echo" + extension: "// drives the page\n" for extension in (".ts", ".tsx", ".js", ".sh")},
    "planted/skills/echo/notes/check-notes.py": '"""Check.\n\nusage: check-notes.py fixtures"""\n',
    "planted/skills/other/fixtures/replay-other.py": "print('PASS')\n",
    "planted/skills/other/fixtures/kept.json": "{}\n",
    FIXTURES + "unread.json": "{}\n",
    FIXTURES + "first.case": "1\n",
    FIXTURES + "pool/MEMORY.md": "named by its folder\n",
    FIXTURES + "stray/MEMORY.md": "named by its file name alone\n",
    FIXTURES + "named/a.json": "{}\n",
    FIXTURES + "nest/b.json": "{}\n",
    "planted/skills/echo/scripts/check-echo.py": '"""Check.\n\nusage: check-echo.py fixtures"""\nimport pathlib\nHERE = pathlib.Path(__file__).parent\nprint(sorted(HERE.glob("*.json")))\n',
}
WANTED = {
    "unreached {}unread.json".format(FIXTURES),
    "unreached {}stray/MEMORY.md".format(FIXTURES),
    "unreached planted/skills/echo/SKILL.md:7 path planted/skills/echo/scripts/gone.py",
    "unreached planted/skills/echo/SKILL.md:7 path planted/skills/lost",
    "unreached planted/skills/echo/SKILL.md:9 path planted/GONE.md",
    "unreached {}hidden/h.json".format(FIXTURES),
    "unreached {}nest/second.case".format(FIXTURES),
    "unreached {}stale.old".format(FIXTURES),
    "unreached planted/skills/echo/notes/check-notes.py",
    "unreached planted/skills/other/fixtures/kept.json",
}


def check(name, problems):
    print("ok " + name if not problems else "FAIL {}: {}".format(name, "; ".join(problems)))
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
        for path, text in FILES.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        result = subprocess.run([sys.executable, str(SCAN), str(root)], capture_output=True, text=True)
    listed = {line for line in result.stdout.splitlines() if line.startswith("unreached ")}
    problems = ["missing " + line for line in sorted(WANTED - listed)] + ["wrongly lists " + line for line in sorted(listed - WANTED)]
    problems += [] if result.returncode == 1 else ["exit {}".format(result.returncode)]
    problems += ["stderr " + result.stderr.strip()[-120:]] if result.stderr else []
    holds = check("unread fixture data and a missing path are listed, and data a runner names, globs or reads by folder is not", problems)
    clean = subprocess.run([sys.executable, str(SCAN), str(REPOSITORY)], capture_output=True, text=True)
    problems = [] if clean.returncode == 0 else [line for line in clean.stdout.splitlines() if line.startswith("unreached ")][:5] or ["exit {}".format(clean.returncode)]
    holds = check("the repository lists nothing", problems) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
