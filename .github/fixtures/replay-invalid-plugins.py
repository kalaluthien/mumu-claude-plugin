#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a two-plugin repository with a stand-in `claude` that refuses one plugin, and print `ok <case>` or `FAIL <case>: <detail>` per case,
then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-invalid-plugins.py

`.github/check-repository.py --skip-fixtures` must print one `invalid` line naming the refused plugin and the error the validator wrote, joined to
one line, or, for a validate that fails with no error item, its exit and last line, and exit 1; with a `claude` that refuses neither it must print
no `invalid` line; and with a `claude` that answers no `--version`, as a fixture runner's stand-in does, `list-invalid-plugins.py` must validate
nothing, say so and exit 0. With a hook command that leaves out the quotes and a folder of each name in LONE planted in one plugin, the whole check
must print for each a line that ends with what to do about it. Standard library only, Python 3.14."""

import os
import pathlib
import subprocess
import sys
import tempfile

REPOSITORY = pathlib.Path(__file__).resolve().parents[2]
CHECK = REPOSITORY / ".github" / "check-repository.py"
LISTER = REPOSITORY / ".github" / "list-invalid-plugins.py"
# the validator's own form: a heading, then each error as a `❯` item that may wrap onto indented lines
REFUSED = "✘ Found 1 error:\n\n  ❯ modules../draw.tsx: the event name passed\n    to on() is not a string literal\n\n✘ Validation failed\n"
STAND_IN = """#!/bin/sh
[ "$1" = --version ] && {{ [ {working} = 1 ] && echo 1.0 && exit 0; echo refused >&2; exit 1; }}
case "$3" in */{refused}) printf '%s' '{output}'; exit 1;; */{crashed}) echo boom >&2; exit 1;; esac
echo '✔ Validation passed'
"""

LONE = {
    "agents": "make each role a skill",
    "tests": "keep a case a runner replays in `fixtures/`, drop the rest",
    "evals": "keep a case a runner replays in `fixtures/`, drop the rest",
    "scripts": "move each script into the folder of the hook, monitor or skill that runs it",
    "extra": "move what it holds to where the other plugins keep theirs, or give REASONS what reads it",
}
BARE_HOOK = '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/hooks/say.py"}]}]}}\n'
JSON_FORM = r'written in JSON as "\"${CLAUDE_PLUGIN_ROOT}\"/<path>"'


def plant(root):
    for name in ("p", "q"):
        (root / name / ".claude-plugin").mkdir(parents=True)
        (root / name / ".claude-plugin" / "plugin.json").write_text('{{"name": "{}", "version": "0.1.0"}}\n'.format(name))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)


def run(command, root, bin_folder, refused, working=1, crashed="none"):
    (bin_folder / "claude").write_text(STAND_IN.format(working=working, refused=refused, crashed=crashed, output=REFUSED))
    (bin_folder / "claude").chmod(0o755)
    env = {**os.environ, "PATH": "{}{}{}".format(bin_folder, os.pathsep, os.environ.get("PATH", "")), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, str(command), *(["--skip-fixtures"] if command == CHECK else []), str(root)], capture_output=True, text=True, env=env)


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
        root, bin_folder = pathlib.Path(work, "root"), pathlib.Path(work, "bin")
        root.mkdir()
        bin_folder.mkdir()
        plant(root)
        result = run(CHECK, root, bin_folder, "p")
        lines = [line for line in result.stdout.splitlines() if line.startswith("invalid ")]
        wanted = ["invalid p: modules../draw.tsx: the event name passed to on() is not a string literal"]
        holds = case("the whole check names the refused plugin and its error", ([] if result.returncode == 1 else ["exit " + str(result.returncode)]) + [str(lines)] * (lines != wanted))
        result = run(CHECK, root, bin_folder, "none")
        lines = [line for line in result.stdout.splitlines() if line.startswith("invalid ")]
        holds = case("a plugin the validator passes is not named", [str(lines)] * bool(lines)) and holds
        result = run(CHECK, root, bin_folder, "none", crashed="q")
        lines = [line for line in result.stdout.splitlines() if line.startswith("invalid ")]
        holds = case("a validate that fails with no error item names the plugin and its last line",
                     ([] if result.returncode == 1 else ["exit " + str(result.returncode)]) + [str(lines)] * (lines != ["invalid q: validate exited 1: boom"])) and holds
        result = run(LISTER, root, bin_folder, "p", working=0)
        holds = case("a claude that answers no version validates nothing and says so",
                     ([] if result.returncode == 0 else ["exit " + str(result.returncode)]) + [result.stdout.strip()] * ("not validated" not in result.stdout)) and holds
        for name in (*LONE, "hooks"):
            (root / "p" / name).mkdir()
            (root / "p" / name / "note.md").write_text("A note.\n")
        (root / "p" / "hooks" / "hooks.json").write_text(BARE_HOOK)
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        lines = run(CHECK, root, bin_folder, "none").stdout.splitlines()
        wanted = {"lone p/{}/: ".format(name): "; " + advice for name, advice in LONE.items()} | {"hook p/hooks/hooks.json: ": JSON_FORM}
        missing = [start + end for start, end in wanted.items() if not any(line.startswith(start) and line.endswith(end) for line in lines)]
        holds = case("a lone folder and a bare hook command are named with what to do", missing) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
