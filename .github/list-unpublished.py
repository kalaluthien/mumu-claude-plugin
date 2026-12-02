#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List each plugin release tag that has no GitHub release.

usage: list-unpublished.py [root]

A plugin release tag is a tag `<name>-v<version>` of root (default: this repository); the older `v<version>` tags several plugins
share are no plugin's. A repository with no `origin` remote prints a summary of 0 and exits 0, since it has no GitHub releases. The releases come from `gh release list` run in root. A tag whose commit is under an hour old is skipped,
since the workflow that publishes it is still running. Prints `unpublished <tag>: <detail>` lines, then `<n> tags, <n> unpublished`,
and exits 1 when it printed any `unpublished` line, else 0. When `gh` cannot list the releases, prints one `unpublished` line saying
so and no summary. Standard library only, Python 3.14."""

import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLUGIN_TAG = re.compile(r"[a-z0-9][a-z0-9-]*-v\d+(?:\.\d+)*")
RELEASE_LIMIT = 5000  # `gh release list` stops at this many, far above the tags a repository holds
WAIT_SECONDS = 3600  # the workflow that publishes a pushed tag finishes well within it


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__, file=sys.stderr)
        return 2
    root = pathlib.Path(args[0]).resolve() if args else ROOT
    if not subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True).returncode == 0:
        print("0 tags, 0 unpublished")  # a fixture's copy of the repository has no origin
        return 0
    listed = subprocess.run(["git", "-C", str(root), "for-each-ref", "--format=%(refname:short) %(creatordate:unix)", "refs/tags"], capture_output=True, text=True)
    tags = {}
    for line in listed.stdout.splitlines():
        name, _, created = line.rpartition(" ")
        if PLUGIN_TAG.fullmatch(name):
            tags[name] = int(created)
    try:
        shown = subprocess.run(["gh", "release", "list", "--limit", str(RELEASE_LIMIT), "--json", "tagName"], cwd=root, capture_output=True, text=True)
        released = {found["tagName"] for found in json.loads(shown.stdout)} if shown.returncode == 0 else None
    except (OSError, ValueError):
        released = None
    if released is None:
        print("unpublished gh: it cannot list the GitHub releases; sign in with `gh auth login` and run it in a clone whose remote is on GitHub")
        return 1
    lines = [f"unpublished {tag}: no GitHub release; run `gh release create {tag} --verify-tag --title {tag}`" for tag in tags
             if tag not in released and time.time() - tags[tag] > WAIT_SECONDS]
    for line in lines:
        print(line)
    print(f"{len(tags)} tags, {len(lines)} unpublished")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
