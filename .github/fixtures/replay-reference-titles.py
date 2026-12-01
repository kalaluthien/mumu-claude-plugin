#!/usr/bin/env python3
"""Plant in a throwaway plugin playbooks titled by their file name's words and ones titled otherwise, and print `ok <case>` or
`FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-reference-titles.py

Each case runs `.github/list-misplaced-references.py`: on the planted plugin it must list `start-here.md` titled `# start`,
`lower.md` titled `# lower`, `other.md` titled `# Something`, `same-start.md` titled `# Same thing`, `domain/wrong.md` titled
`# Right`, `blank.md` opening with a blank line, `spaced.md` whose title ends in a space and `latin.md`, not UTF-8, alone, naming the title
`start-here.md` needs, and leave `stop.md` titled `# Stop`, `landing-github.md` titled `# Landing GitHub`, `domain/two-words.md`
titled `# Two words`, `café.md` titled `# Café`, `Upper.md` titled `# Upper` and a Markdown file under `examples/`; on this repository it must exit 0."""

import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
CHECK = REPOSITORY / ".github" / "list-misplaced-references.py"
REFERENCES = "planted/skills/echo/references/"
FILES = {
    "planted/.claude-plugin/plugin.json": '{"name": "planted", "version": "0.1.0"}\n',
    "planted/skills/echo/SKILL.md": "---\nname: echo\ndescription: Use when a word must be echoed.\n---\n",
    REFERENCES + "start-here.md": "# start\n\nBegin.\n",
    REFERENCES + "lower.md": "# lower\n",
    REFERENCES + "other.md": "# Something\n",
    REFERENCES + "same-start.md": "# Same thing\n",
    REFERENCES + "café.md": "# Café\n",
    "planted/skills/echo/examples/sample.md": "# Anything\n",
    REFERENCES + "domain/wrong.md": "# Right\n",
    REFERENCES + "blank.md": "\n# Blank\n",
    REFERENCES + "spaced.md": "# Spaced \n",
    REFERENCES + "latin.md": b"# Latin \xe9\n",
    REFERENCES + "Upper.md": "# Upper\n",
    REFERENCES + "stop.md": "# Stop\n\nEnd.\n",
    REFERENCES + "landing-github.md": "# Landing GitHub\n",
    REFERENCES + "domain/two-words.md": "# Two words\n",
}
WANTED = {REFERENCES + name for name in ("start-here.md", "lower.md", "other.md", "same-start.md", "domain/wrong.md", "blank.md", "spaced.md",
                                                   "latin.md")}
ADVICE = "misplaced {}start-here.md: titled '# start'; a playbook's title is `# Start here`, its file name's words".format(REFERENCES)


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
            (root / path).write_bytes(text if isinstance(text, bytes) else text.encode())
        result = subprocess.run([sys.executable, str(CHECK), str(root)], capture_output=True, text=True)
    listed = {line.split()[1].rstrip(":") for line in result.stdout.splitlines() if line.startswith("misplaced ")}
    problems = ["missing " + path for path in sorted(WANTED - listed)] + ["wrongly lists " + path for path in sorted(listed - WANTED)]
    problems += [] if ADVICE in result.stdout.splitlines() else ["no line " + ADVICE]
    problems += [] if result.returncode == 1 else ["exit {}".format(result.returncode)]
    problems += ["stderr " + result.stderr.strip()[-120:]] if result.stderr else []
    holds = check("a playbook titled unlike its file name is listed, one titled by it in any letter case past the first is not", problems)
    clean = subprocess.run([sys.executable, str(CHECK), str(REPOSITORY)], capture_output=True, text=True)
    problems = [] if clean.returncode == 0 else [line for line in clean.stdout.splitlines() if line.startswith("misplaced ")][:5] or ["exit {}".format(clean.returncode)]
    holds = check("the repository lists nothing", problems) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
