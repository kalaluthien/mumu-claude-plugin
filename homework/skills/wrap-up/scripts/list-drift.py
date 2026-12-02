#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List the drift of auto-memory pools that a shell can find, one line per finding.

usage: list-drift.py <config> [<pool>...]   every memory folder: the auto-memory home its
                                            settings name and each folder under it, then
                                            <config>/projects/*/memory; or only those named

A finding is a `MEMORY.md` link to a missing file, a memory file no index
links, a file name two pools share, an index past the load limit (only its
first 200 lines or 25KB load at start), a file whose header lacks a `name` that
is its file name, a `description` or a `metadata.type`, a `confirmed` or
`last-confirmed` kept outside `metadata:`, an index line whose words differ
from its file's `description`, a file missing a
`When it applies:` or `When it is wrong:` line, or a lesson never found again: `confirmed` 1 and
`last-confirmed` over STALE_DAYS days old. It ends with the count, so no
output is never mistaken for no drift. With no pool named and no `autoMemoryDirectory` in
<config>/settings.json it exits 1 with a message naming the setting.
"""
import glob
import os
import pathlib
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import memory  # noqa: E402
import memory_home  # noqa: E402

STALE_DAYS = 60
INDEX_LINES, INDEX_BYTES = 200, 25_000
LINK = re.compile(r"\]\(([^)]+\.md)\)")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def drift(pools, today):
    found, names = [], defaultdict(list)
    for pool in pools:
        index = os.path.join(pool, "MEMORY.md")
        text = read(index) if os.path.exists(index) else ""
        linked = set(LINK.findall(text))
        words = memory.index_words(text)
        found += [f"dangling link: {index} -> {name}" for name in sorted(linked)
                  if not os.path.exists(os.path.join(pool, name))]
        lines, size = len(text.splitlines()), len(text.encode())
        if lines > INDEX_LINES or size > INDEX_BYTES:
            found.append(f"index past its load limit: {index}, {lines} lines, {size} bytes; "
                         f"only the first {INDEX_LINES} lines or {INDEX_BYTES} bytes load")
        for path in sorted(glob.glob(os.path.join(glob.escape(pool), "*.md"))):
            name = os.path.basename(path)
            if name == "MEMORY.md":
                continue
            names[name].append(path)
            if name not in linked:
                found.append(f"unindexed: {path}")
            body = read(path)
            problems = memory.header_problems(path, body)
            if problems:
                found.append(f"bad header: {path}, {'; '.join(problems)}")
            outside = memory.counts_outside_metadata(body)
            if outside:
                found.append(f"count outside metadata: {path}, move {' and '.join(outside)} under `metadata:`")
            described = memory.description(body)
            if name in words and described and not memory.same_words(words[name], described):
                found.append(f"index unlike description: {path}, index \"{words[name]}\", "
                             f"description \"{described}\"; make both the same words")
            missing = [phrase for phrase in ("When it applies:", "When it is wrong:") if phrase not in body]
            if missing:
                found.append(f"missing {' and '.join(missing)} {path}")
            count, last = memory.fields(path, body)
            if count <= 1 and today - last > timedelta(days=STALE_DAYS):
                found.append(f"never found again: {path}, confirmed {count}, last-confirmed {last.isoformat()}")
    found += [f"one name in {len(paths)} pools: {' '.join(paths)}" for paths in names.values() if len(paths) > 1]
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if not args or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    pools = args[1:] or memory_home.pools(args[0])
    missing = [pool for pool in pools if not os.path.isdir(pool)]
    if missing or not pools:
        print(f"could not look: no memory pool at {' '.join(missing) or args[0]}", file=sys.stderr)
        return 1
    try:
        lines = drift(pools, date.today())
    except OSError as error:
        print(f"could not look: {error.filename}: {error.strerror}", file=sys.stderr)
        return 1
    print("\n".join(lines + [f"drift: {len(lines)} findings in {len(pools)} pools"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
