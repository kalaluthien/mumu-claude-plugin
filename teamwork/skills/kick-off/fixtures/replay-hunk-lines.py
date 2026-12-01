#!/usr/bin/env python3
"""Run run-criteria.py `--hunks` on a temporary git repository whose change adds, in one hunk each, a Python script, a shell script and a `.ts`,
`.tsx`, `.js`, `.cjs` and `.mjs` file run by bun that print a word a check reads and write a note beside it, each with a comment line and a blank
line, the Python script with a one-line docstring and a three-line text, the TypeScript file with a block comment over three lines, two lines
inserted before a line an older script keeps, a Python file the check reads as text whose function no run parses, scripts of 20 and 21 print
lines, and the checker under `fixtures/`. Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `unread-lines-named`: a check that reads what each prints, not the notes, makes `--hunks` name each note's line as an unneeded line, and no
  line the check needs, comment, blank line, docstring, line whose removal is no Python or line of the checker, exit 1, and each of the 20 print
  lines after the first, which the check never reads;
- `shell-and-module-lines`: that sweep names the shell script's and the `.mjs` file's note lines, and neither one's comments;
- `crowded-hunk-named`: that sweep names the 21 print lines' hunk as not judged one by one, and none of its lines;
- `all-read`: a check that also reads each note names nothing, exit 0, the crowded hunk still named as not judged one by one;
- `crowded-judged-each`: with `--each` the first check names each print line after the first, which it never reads, as an unneeded line, and not the first.

usage: replay-hunk-lines.py"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BODY = "## Definition of done\n\n1. [check] **The checker prints ok for the change**: `python3 fixtures/check-tool.py {mode}` prints `ok`; on base nothing.\n"
TOOL_PY = '''"""Print the word and note it."""
import pathlib

USAGE = """usage: tool.py
prints the word
and notes it"""

# the word the check reads
WORD = "ok"
pathlib.Path("note-py.txt").write_text(WORD)
print(WORD)
'''
TOOL_TS = '''import { writeFileSync } from "node:fs";

// the word the check reads
const word = "ok";
/*
 * noted for a later run
 */
writeFileSync("note-ts.txt", word);
console.log(word);
'''
TOOL_SH = '#!/bin/sh\n# the word the check reads\nprintf ok > note-sh.txt\necho ok\n'
KEPT = 'KEEP = 1\ndef unused():\n    return KEEP\n'
SCRIPT_JS = '''const word = "ok";

/* noted for a later run */
globalThis.note = word;
console.log(word);
'''
OLD_BASE = 'VALUE = "ok"\nTAIL = 1\nprint(VALUE)\n'
OLD = 'VALUE = "ok"\nVALUE = VALUE.upper()\nNOTE = "unused"\nTAIL = 1\nprint(VALUE)\n'
BIG = "".join(f'print("line {chr(97 + n)}")\n' for n in range(21))
EDGE = "".join(f'print("edge {chr(97 + n)}")\n' for n in range(20))
CHECKER = '''import pathlib
import subprocess
import sys

for name in ("note-py.txt", "note-ts.txt", "note-sh.txt"):
    pathlib.Path(name).unlink(missing_ok=True)
said = [subprocess.run(argv, capture_output=True, text=True).stdout for argv in ([sys.executable, "tool.py"], *(["bun", name] for name in ("tool.ts", "view.tsx", "script.js", "module.cjs", "module.mjs")), [sys.executable, "big.py"], [sys.executable, "old.py"], [sys.executable, "edge.py"], ["sh", "tool.sh"])]
passed = said[:6] == ["ok\\n"] * 6 and said[6].startswith("line a\\n") and said[7] == "OK\\n" and said[8].startswith("edge a\\n") and said[9] == "ok\\n" and pathlib.Path("kept.py").read_text().startswith("KEEP = 1")
if sys.argv[1] == "strong":
    passed = passed and said[6].count("\\n") == 21 and said[8].count("\\n") == 20 and all("globalThis.note = word" in text for text in (pathlib.Path(name).read_text() for name in ("view.tsx", "script.js", "module.cjs", "module.mjs"))) and "NOTE = " in pathlib.Path("old.py").read_text() and all(pathlib.Path(name).is_file() and pathlib.Path(name).read_text() == "ok" for name in ("note-py.txt", "note-ts.txt", "note-sh.txt"))
print("ok" if passed else "no")
'''
UNREAD = {
    "tool.py:10: unneeded line: no criterion fails when the line `pathlib.Path(\"note-py.txt\").write_text(WORD)` is removed, so drop it or make a criterion need it",
    "tool.ts:8: unneeded line: no criterion fails when the line `writeFileSync(\"note-ts.txt\", word);` is removed, so drop it or make a criterion need it",
    "old.py:3: unneeded line: no criterion fails when the line `NOTE = \"unused\"` is removed, so drop it or make a criterion need it",
    *(f"{name}:4: unneeded line: no criterion fails when the line `globalThis.note = word;` is removed, so drop it or make a criterion need it" for name in ("view.tsx", "script.js", "module.cjs", "module.mjs")),
    "tool.sh:3: unneeded line: no criterion fails when the line `printf ok > note-sh.txt` is removed, so drop it or make a criterion need it",
    *(f"edge.py:{n + 1}: unneeded line: no criterion fails when the line `print(\"edge {chr(97 + n)}\")` is removed, so drop it or make a criterion need it" for n in range(1, 20)),
}
SHELL_AND_MODULE = {line for line in UNREAD if line.startswith(("tool.sh:", "module.mjs:"))}
CROWDED = "big.py:1: 21 lines not judged one by one; --each judges each"


def sweep(box, mode, *flags):
    """(exit code, the lines naming a finding, whether the crowded hunk is named, all it printed) of a `--hunks` sweep whose check runs in MODE."""
    done = box.python(SCRIPT, "--hunks", *flags, "--ref", "main", replay_probe.write_text(box.work, "body.md", BODY.format(mode=mode)), timeout=900)
    text = done.stdout + done.stderr
    return done.returncode, {line for line in text.splitlines() if re.search(r": (unneeded|surviving mutant)", line)}, CROWDED in text.splitlines(), text


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases()
    with replay_probe.scratch("hunk-lines-") as work:
        box = replay_probe.Sandbox(work, commit=False)
        (box.repository / "README.md").write_text("tools\n")
        (box.repository / "old.py").write_text(OLD_BASE)
        box.git("add", "-A")
        box.git("commit", "-qm", "base")
        box.git("checkout", "-qb", "change")
        (box.repository / "fixtures").mkdir()
        for name, text in {"tool.py": TOOL_PY, "tool.ts": TOOL_TS, "view.tsx": SCRIPT_JS, "script.js": SCRIPT_JS, "module.cjs": SCRIPT_JS, "module.mjs": SCRIPT_JS, "tool.sh": TOOL_SH, "kept.py": KEPT, "old.py": OLD, "big.py": BIG, "edge.py": EDGE, "fixtures/check-tool.py": CHECKER}.items():
            (box.repository / name).write_text(text)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        code, weak, crowded, text = sweep(box, "weak")
        cases.step("unread-lines-named", (code, weak) == (1, UNREAD), text)
        cases.step("shell-and-module-lines", SHELL_AND_MODULE <= weak and len(SHELL_AND_MODULE) == 2, text)
        cases.step("crowded-hunk-named", crowded and not any(line.startswith("big.py") for line in weak), text)
        code, strong, crowded, text = sweep(box, "strong")
        cases.step("all-read", (code, strong, crowded) == (0, set(), True), text)
        code, each, crowded, text = sweep(box, "weak", "--each")
        named = {int(line.split(":")[1]) for line in each if line.startswith("big.py:") and ": unneeded line: " in line}
        cases.step("crowded-judged-each", code == 1 and not crowded and named == set(range(2, 22)) and each - UNREAD == {line for line in each if line.startswith("big.py:")}, text)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
