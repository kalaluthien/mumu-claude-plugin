#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List each plugin Claude Code's own validator refuses, such as one whose hooks module it would not load.

usage: list-invalid-plugins.py [root]

A plugin is each folder of root (default: this repository) that holds `.claude-plugin/plugin.json`. Runs `claude plugin validate`
on each and prints `invalid <plugin>: <error>` for each error it names, then a summary, and exits 1 when it printed any, else 0.
A `claude` that is missing or answers no `--version`, as the stand-in a fixture runner gets does, validates nothing and says so
in the summary. Standard library only, Python 3.14."""

import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TIMEOUT = 120  # a validate reads and compiles the plugin's module, a few seconds at most


def errors(output):
    """The `❯` items under the validator's `✘ Found <n> error` heading, each joined to one line."""
    found, inside = [], False
    for line in output.splitlines():
        if line.startswith("✘ Found"):
            inside = "error" in line
        elif inside and line.startswith("  ❯ "):
            found.append(line[4:].strip())
        elif inside and found and line.startswith("    "):
            found[-1] += " " + line.strip()
        elif inside and line.strip() and not line.startswith(" "):
            inside = False
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    root = pathlib.Path(args[0] if args else ROOT)
    if len(args) > 1 or not root.is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    plugins = sorted(manifest.parent.parent for manifest in root.glob("*/.claude-plugin/plugin.json"))
    claude = shutil.which("claude")
    if not claude or subprocess.run([claude, "--version"], capture_output=True, timeout=TIMEOUT).returncode:
        print("{} plugins, 0 invalid, not validated: no working claude on PATH".format(len(plugins)))
        return 0
    lines = []
    for plugin in plugins:
        run = subprocess.run([claude, "plugin", "validate", str(plugin)], capture_output=True, text=True, errors="replace", timeout=TIMEOUT)
        if run.returncode:
            last = ((run.stderr or run.stdout).strip().splitlines() or ["no output"])[-1]
            lines += ["invalid {}: {}".format(plugin.name, error) for error in errors(run.stdout + run.stderr)] or [
                "invalid {}: validate exited {}: {}".format(plugin.name, run.returncode, last)]
    for line in lines:
        print(line)
    print("{} plugins, {} invalid".format(len(plugins), len(lines)))
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
