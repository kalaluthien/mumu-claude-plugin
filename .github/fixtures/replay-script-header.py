#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant throwaway repositories whose scripts open differently, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the
last line when all hold, else `FAIL`.

usage: replay-script-header.py

Each case runs `.github/check-repository.py --skip-fixtures` on a one-plugin repository: a script with the old python3 shebang, one with the uv
shebang and no block, one whose block says `>=3.9`, and an executable file with no shebang must each print a `header` line naming it and the template to follow; a script
with the full header and a `lib/` module with neither must print none; and this repository must print no `header` line. Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys
import tempfile

REPOSITORY = pathlib.Path(__file__).resolve().parents[2]
CHECK = REPOSITORY / ".github" / "check-repository.py"
SHEBANG = "#!/usr/bin/env -S uv run --script\n"
BLOCK = '# /// script\n# requires-python = "{}"\n# ///\n'
BODY = '"""Say."""\n'
SCRIPTS = {
    "old.py": ("#!/usr/bin/env python3\n" + BODY, True),
    "bare.py": (SHEBANG + BODY, True),
    "low.py": (SHEBANG + BLOCK.format(">=3.9") + BODY, True),
    "plain.py": (BODY, True),
    "good.py": (SHEBANG + BLOCK.format(">=3.14") + BODY, True),
}
MODULE = BODY


def header_lines(root):
    result = subprocess.run([sys.executable, str(CHECK), "--skip-fixtures", str(root)], capture_output=True, text=True)
    return result.returncode, sorted(line.split(":")[0] for line in result.stdout.splitlines() if line.startswith("header ") and line.endswith(", as .github/script-template.py does"))


def plant(root):
    (root / "p" / ".claude-plugin").mkdir(parents=True)
    (root / "p" / ".claude-plugin" / "plugin.json").write_text('{"name": "p", "version": "0.1.0"}\n')
    (root / "p" / "skills" / "s" / "scripts").mkdir(parents=True)
    (root / "p" / "lib").mkdir()
    (root / "p" / "skills" / "s" / "SKILL.md").write_text("---\nname: s\ndescription: Use when.\n---\n")
    for name, (source, executable) in SCRIPTS.items():
        path = root / "p" / "skills" / "s" / "scripts" / name
        path.write_text(source)
        path.chmod(0o755 if executable else 0o644)
    (root / "p" / "lib" / "module.py").write_text(MODULE)
    (root / "loose").mkdir()
    (root / "loose" / "old.py").write_text(SCRIPTS["old.py"][0])
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)


def case(name, problems):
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
        plant(pathlib.Path(work))
        code, lines = header_lines(work)
    wanted = ["header p/skills/s/scripts/" + name for name in ("bare.py", "low.py", "old.py", "plain.py")]
    holds = case("a script without the full header is named and a good script or module is not", ([] if code == 1 else ["exit " + str(code)]) + [str(lines)] * (lines != wanted))
    code, lines = header_lines(REPOSITORY)
    holds = case("every script of the repository has the header", lines) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
