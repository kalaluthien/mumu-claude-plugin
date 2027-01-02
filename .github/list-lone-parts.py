#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List each part only one plugin has that no reason below names.

usage: list-lone-parts.py [root]

A plugin is each folder of root (default: this repository) that holds `.claude-plugin/plugin.json`. Its parts are its top-level
folders and files, the keys of its `plugin.json` and the keys of its `hooks/hooks.json`. With more than one plugin, a part only
one of them has is lone, and `REASONS` names each lone part kept with what reads it, by the part alone, never by the plugin that
has it. Prints `lone <plugin>/<part>: <detail>` lines, then a summary, and exits 1 when it printed any, else 0. Standard library
only, Python 3.14."""

import collections
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).parent.parent
REASONS = {  # a part only one plugin may have, with what reads it
    "monitors/": "Claude Code starts each monitor `monitors/monitors.json` names",
    "workflows/": "Claude Code offers each workflow script `workflows/<name>.js` as `<plugin>:<name>`",
    "bin/": "Claude Code puts it on the PATH of each session the plugin serves, where another repository's instructions name its command",
    "types/": "the file the manifest key `types` names lives here",
    "plugin.json types": "Claude Code reads the types-only contract it names for the plugin's pane state",
    "hooks.json modules": "Claude Code loads each pane hook module it names",
}

PLACES = {  # where what a lone folder holds goes
    "agents/": "; make each role a skill",
    "tests/": "; keep a case a runner replays in `fixtures/`, drop the rest",
    "evals/": "; keep a case a runner replays in `fixtures/`, drop the rest",
    "scripts/": "; move each script into the folder of the hook, monitor or skill that runs it",
}
ELSEWHERE = "; move what it holds to where the other plugins keep theirs, or give REASONS what reads it"


def list_files(folder):
    listing = subprocess.run(["git", "-C", str(folder), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True)
    return listing.stdout.splitlines()


def keys(path):
    return set(json.loads(path.read_text()))


def parts_of(plugin):
    """The plugin's top-level folders (`name/`) and files, and its manifest and hooks keys as `plugin.json <key>`, `hooks.json <key>`."""
    files = list_files(plugin)
    found = {path.split("/")[0] + "/" if "/" in path else path for path in files}
    found |= {"plugin.json " + key for key in keys(plugin / ".claude-plugin" / "plugin.json")}
    if "hooks/hooks.json" in files:
        found |= {"hooks.json " + key for key in keys(plugin / "hooks" / "hooks.json")}
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    root = pathlib.Path(args[0] if args else ROOT)
    if len(args) > 1 or not root.is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    plugins = {manifest.parent.parent.name: parts_of(manifest.parent.parent) for manifest in root.glob("*/.claude-plugin/plugin.json")}
    holders = collections.defaultdict(list)
    for name, parts in plugins.items():
        for part in parts:
            holders[part].append(name)
    lines = []
    if len(plugins) > 1:
        lines = ["lone {}/{}: no other plugin has it, and no reason names it{}".format(names[0], part, PLACES.get(part, ELSEWHERE))
                 for part, names in sorted(holders.items()) if len(names) == 1 and part not in REASONS]
    for line in lines:
        print(line)
    print("{} plugins, {} lone".format(len(plugins), len(lines)))
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
