#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a throwaway repository whose files call a script through python3 in the forms a path-only scan misses, and print `ok <case>` or `FAIL <case>:
<detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-call-forms.py

`.github/check-repository.py --skip-fixtures` on the planted repository must print a `call` line for a Markdown file that runs a placeholder
(`{script}` or `<runner>`) through python3 and for a `.cjs` file that spawns or spawnSyncs python3 on a script, and none for a `.cjs` file that spawns `python3 -c`, a
Markdown file that runs the placeholder by itself, or this repository. Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
PY = "python" + "3"
PLANTED = {
    "brace.md": "Run `" + PY + " {script}` once.\n",
    "angle.md": "Run `" + PY + " <runner>` for each.\n",
    "spawn.cjs": 'const made = spawnSync("' + PY + '", [script, file]);\n',
    "plain.cjs": 'const child = spawn("' + PY + '", [server, page]);\n',
    "inline.cjs": 'const tags = spawnSync("' + PY + '", ["-c", "print(1)"]);\n',
    "path.md": "Run `<runner>` for each.\n",
}
WANTED = ["call angle.md", "call brace.md", "call plain.cjs", "call spawn.cjs"]


def call_lines(root):
    result = subprocess.run([sys.executable, str(CHECK), "--skip-fixtures", str(root)], capture_output=True, text=True)
    return sorted(line.split(":")[0] for line in result.stdout.splitlines() if line.startswith("call "))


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
        for name, text in PLANTED.items():
            (root / name).write_text(text)
        subprocess.run(["git", "init", "-q", work], check=True)
        subprocess.run(["git", "-C", work, "add", "-A"], check=True)
        seen = call_lines(root)
    holds = case("a placeholder and a spawn through python3 are named, an inline command and a bare placeholder are not", [] if seen == WANTED else "got {}".format(seen))
    holds = case("this repository has none", call_lines(CHECK.parents[1])) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
