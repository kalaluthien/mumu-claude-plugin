#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print the tag to push for each plugin a merge changes, setting its `version` when given a folder, and refuse a merge that changes a plugin without a greater `version` or onto a taken tag.
A user's cached copy of a plugin updates only when `version` changes, so every merge that changes a plugin raises it. A change leaves `version` alone
unless its author picks a higher free one.

usage: plan-release.py <base-rev> <merge-rev> [<folder>]

A plugin is each top-level folder of the merge that holds `.claude-plugin/plugin.json`. A plugin with any file changed from
the base to the merge must read a `version` greater than its version at the base, and its tag is `<name>-v<version>`, `name`
from its manifest: no other plugin's tag can equal it, and the older `v<version>` tags, which several plugins share, never
reach it. With `<folder>`, a plugin whose `version` is not above the base's or whose tag is taken gets the next patch
version above both the base's and its highest tag's, written as its manifest under `<folder>` at the manifest's path, for
the merge to commit. Prints one tag per line, none when no plugin changed, and exits 0; prints each refusal on stderr and
exits 1. Standard library only, Python 3.14."""

import json
import pathlib
import re
import subprocess
import sys

VERSION = re.compile(r"\d+(?:\.\d+)*")
TOKEN = re.compile(rb'"(?:\\.|[^"\\])*"|[{}]')
VALUE = re.compile(rb'\s*:\s*"(?:\\.|[^"\\])*"')


def git(*argv):
    # a file name is any bytes, which `core.quotePath=false` lists as they are
    return subprocess.run(["git", *argv], capture_output=True, text=True, errors="surrogateescape")


def manifest(rev, folder):
    """The object plugin.json of FOLDER at REV holds; None when there is none; ValueError naming the file when it holds no JSON object in UTF-8."""
    path = f"{folder}/.claude-plugin/plugin.json"
    shown = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True)
    if shown.returncode:
        return None
    try:
        held = json.loads(shown.stdout.decode())
    except (ValueError, RecursionError) as e:
        raise ValueError(f"{path}: it cannot be read as JSON in UTF-8: {e}") from e
    if not isinstance(held, dict):
        raise ValueError(f"{path}: it holds no JSON object")
    return held


def number(version):
    """VERSION as a tuple of integers; None when it is no dotted number."""
    return tuple(int(part) for part in version.split(".")) if isinstance(version, str) and VERSION.fullmatch(version) else None


def next_version(before, name):
    """The patch version one above the greatest of BEFORE, the base's version as a tuple, and NAME's `<name>-v<version>` tags."""
    tags = [number(tag[len(name) + 2:]) for tag in git("tag", "--list", f"{name}-v*").stdout.split()]
    top = max([before, *filter(None, tags)])
    return ".".join(map(str, (*top[:-1], top[-1] + 1)))


def with_version(text, version):
    """TEXT, a manifest's bytes, with its top-level `version` string set to VERSION and every other byte kept, since a nested `version` is another object's."""
    depth = 0
    for token in TOKEN.finditer(text):
        depth += {b"{": 1, b"}": -1}.get(token.group(), 0)
        if depth == 1 and token.group() == b'"version"' and (value := VALUE.match(text, token.end())):
            return text[:token.end()] + value.group().rsplit(b'"', 2)[0] + b'"' + version.encode() + b'"' + text[value.end():]
    return text


def set_version(merge, folder, version, out):
    """Writes FOLDER's manifest at MERGE with VERSION as its `version`, under OUT at the manifest's path; False, writing nothing, when the byte edit does not
    parse as that manifest with that version, such as with an escaped or repeated `version` key, since a tag must name the version its manifest holds."""
    path = f"{folder}/.claude-plugin/plugin.json"
    text = subprocess.run(["git", "show", f"{merge}:{path}"], capture_output=True).stdout
    edited = with_version(text, version)
    if json.loads(edited) != {**json.loads(text), "version": version}:
        return False
    target = pathlib.Path(out, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(edited)
    return True


def plan(base, merge, out=None):
    """The tags to push and the refusals, for the plugins that changed from BASE to MERGE; with OUT, a version not above the base's or a taken tag is set anew under OUT instead of refused."""
    folders = git("ls-tree", "-d", "--name-only", "--full-tree", merge).stdout.split()
    tags, refusals = [], []
    for folder in folders:
        changed = git("diff", "--name-only", base, merge, "--", f":(top){folder}").stdout.split()
        if not changed:
            continue
        try:
            after = manifest(merge, folder)
        except ValueError as e:
            refusals.append(str(e))
            continue
        if after is None:
            continue
        try:
            before = manifest(base, folder)
        except ValueError:  # as with no manifest, so the merge that repairs it passes
            before = None
        version, name = number(after.get("version")), after.get("name")
        if version is None or not name:
            refusals.append(f"{folder}: its manifest holds no dotted `version` and `name`, so it cannot be released")
            continue
        before_version = number(before.get("version")) or () if before else ()
        stale = version <= before_version
        taken = git("rev-parse", "--verify", "--quiet", f"refs/tags/{name}-v{after['version']}").returncode == 0
        if out and (stale or taken):
            after["version"] = next_version(before_version, name)
            try:
                written = set_version(merge, folder, after["version"], out)
            except OSError as e:  # such as a folder name no filesystem here takes
                refusals.append(f"{folder}: its manifest with `version` {after['version']} could not be written: {e}")
                continue
            if written:
                tags.append(f"{name}-v{after['version']}")
            else:
                refusals.append(f"{folder}: its manifest's top-level `version` could not be set to {after['version']} in place; write it once as one plain `\"version\"` key")
        elif stale:
            refusals.append(f"{folder}: {len(changed)} files changed (first: {changed[0]}) but `version` stays {after['version']}, not above {before['version']}; bump it in the change")
        elif taken:
            refusals.append(f"{folder}: the tag {name}-v{after['version']} is taken; bump `version` to a free one")
        else:
            tags.append(f"{name}-v{after['version']}")
    return tags, refusals


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) not in (2, 3) or args[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    tags, refusals = plan(*args)
    for refusal in refusals:
        print(refusal, file=sys.stderr)
    if refusals:
        return 1
    for tag in tags:
        print(tag)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
