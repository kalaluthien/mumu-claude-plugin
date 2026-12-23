#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List the drift between a memory folder's index and its files, one line per finding, then the count.

usage: list-drift.py <memory folder>..."""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import credentials  # noqa: E402
import memory  # noqa: E402

LOADED_LINES, LOADED_BYTES = 200, 25_000  # what Claude Code loads of an index
TYPES = ("user", "feedback", "project", "reference")
TOLD = re.compile("^" + memory.index_line(r"[^)]+\.md"), re.M)
LINK = re.compile(r"\]\(([^)]+\.md)\)")


def drift(folder):
    index = folder / "MEMORY.md"
    text = index.read_text(encoding="utf-8") if index.exists() else ""
    linked, words = set(LINK.findall(text)), {match["file"]: match["when"].strip() for match in TOLD.finditer(text)}
    found = [f"dangling link: {index} -> {name}" for name in sorted(linked) if not (folder / name).exists()]
    lines, size = len(text.splitlines()), len(text.encode())
    if lines > LOADED_LINES or size > LOADED_BYTES:
        found.append(f"index past its load limit: {index}, {lines} lines, {size} bytes; only the first {LOADED_LINES} lines or {LOADED_BYTES} bytes load")
    for path in sorted(folder.glob("*.md")):
        if path == index or path.name.startswith("."):  # macOS keeps a file's attributes in `._<name>`
            continue
        body = path.read_text(encoding="utf-8")
        described = memory.field(body, "description")
        problems = [problem for wrong, problem in (
            (path.name not in linked, "no index line"),
            (memory.field(body, "name") != path.stem, f"its `name` is not {path.stem}"),
            (not described, "no `description`"),
            (memory.field(body, "[ \t]+type") not in TYPES, f"its `type` under `metadata:` is none of {', '.join(TYPES)}"),
            (described and words.get(path.name, described) != described, f"its index line says \"{words.get(path.name)}\", its `description` \"{described}\"; make both the same words"),
            ("When it applies:" not in body, "no `When it applies:` line"),
            ("When it is wrong:" not in body, "no `When it is wrong:` line")) if wrong]
        problems += [f"a credential at line {number}, a {kind}; keep its name alone" for number, kind in credentials.redact(body)[1]]
        found += [f"{path}: {problem}" for problem in problems]
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if not args or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    missing = [arg for arg in args if not pathlib.Path(arg).is_dir()]
    if missing:
        print(f"no folder: {' '.join(missing)}", file=sys.stderr)
        return 1
    found = [line for arg in args for line in drift(pathlib.Path(arg))]
    print("\n".join([*found, f"drift: {len(found)} findings in {len(args)} folders"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
