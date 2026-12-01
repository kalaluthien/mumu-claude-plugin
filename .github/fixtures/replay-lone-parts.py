#!/usr/bin/env python3
"""Build throwaway repositories of plugins whose parts differ, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS`
as the last line when all hold, else `FAIL`.

usage: replay-lone-parts.py

Each case runs `.github/list-lone-parts.py`: in three plugins where one adds a folder, a top-level file, a manifest key and a hooks key
the others lack, beside a folder and a key its reasons name and a folder two plugins share, it must list the four unnamed parts alone
and exit 1; one plugin alone has no lone part; and on this repository it must exit 0."""

import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
CHECK = REPOSITORY / ".github" / "list-lone-parts.py"


def plant(root, name, manifest_extra=None, hooks=None, files=()):
    manifest = {"name": name, "version": "0.1.0", **(manifest_extra or {})}
    (root / name / ".claude-plugin").mkdir(parents=True)
    (root / name / ".claude-plugin" / "plugin.json").write_text(json.dumps(manifest) + "\n")
    (root / name / "skills" / "echo").mkdir(parents=True)
    (root / name / "skills" / "echo" / "SKILL.md").write_text("---\nname: echo\ndescription: Use when a word must be echoed.\n---\n")
    if hooks is not None:
        (root / name / "hooks").mkdir()
        (root / name / "hooks" / "hooks.json").write_text(json.dumps(hooks) + "\n")
    for path in (".gitignore", *files):
        (root / name / path).parent.mkdir(parents=True, exist_ok=True)
        (root / name / path).write_text("scratch/\n" if path == ".gitignore" else "x\n")


def run(root, *args):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    result = subprocess.run([sys.executable, str(CHECK), *(args or [str(root)])], capture_output=True, text=True)
    return result, {line.split(":")[0] for line in result.stdout.splitlines() if line.startswith("lone ")}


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
    wanted = {"lone odd/extras/", "lone odd/NOTES.md", "lone odd/plugin.json extra", "lone odd/hooks.json extra"}
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        plant(root, "odd", {"extra": 1, "types": "./types/index.d.ts"}, {"hooks": {}, "extra": 1},
              ["extras/a.md", "NOTES.md", "monitors/monitors.json", "types/index.d.ts", "lib/a.py", "scratch/a.md"])
        plant(root, "even", hooks={"hooks": {}}, files=["lib/b.py"])
        plant(root, "plain")
        result, listed = run(root)
    problems = ["missing " + line for line in sorted(wanted - listed)] + ["wrongly lists " + line for line in sorted(listed - wanted)]
    problems += [] if result.returncode == 1 else ["exit {}".format(result.returncode)]
    problems += [] if "3 plugins, 4 lone" in result.stdout else ["no summary `3 plugins, 4 lone`"]
    problems += [] if [line.split(":")[0] for line in result.stdout.splitlines() if line.startswith("lone ")] == sorted(wanted) else ["not in sorted order"]
    holds = check("a part one plugin alone has is listed unless a reason names it, and a part two share is not", problems)
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        plant(root, "odd", {"extra": 1}, files=["extras/a.md"])
        result, listed = run(root)
    holds = check("one plugin alone has no lone part", [] if result.returncode == 0 and not listed else sorted(listed) or ["exit {}".format(result.returncode)]) and holds
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        plant(root, "odd", files=["extras/a.md"])
        plant(root, "even")
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        gate = subprocess.run([sys.executable, str(REPOSITORY / ".github" / "check-repository.py"), "--skip-fixtures", str(root)], capture_output=True, text=True)
        refused = [str(root), "--bogus"], [str(root), str(root)], [str(root / "missing")], [str(root / "odd" / ".gitignore")], ["--help"]
        codes = [run(root, *args)[0].returncode for args in refused]
    holds = check("the repository check prints the lone part", [] if "lone odd/extras/" in gate.stdout else ["no `lone odd/extras/` line"]) and holds
    holds = check("an unknown flag, two arguments or a missing folder exit 2 and help exits 0", [] if codes == [2, 2, 2, 2, 0] else [str(codes)]) and holds
    result, listed = run(REPOSITORY)
    holds = check("the repository lists nothing", [] if result.returncode == 0 else sorted(listed)[:5] or ["exit {}".format(result.returncode)]) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
