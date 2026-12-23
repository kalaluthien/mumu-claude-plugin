#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Compare what the plugins rely on of Claude Code and herdr with the installed versions, and print one line per thing that no longer fits.

usage: compare-tool-versions.py [root]

root is a repository, this one by default. A plugin's code, its fixtures aside, says what it relies on:
- the events in its `hooks.json`, each `CLAUDE_<WORDS>` variable, and each call of `herdr` with its verbs and options are read as they stand
- any other text, such as a dialog's words or a transcript's field, is marked at the end of its line by `# relies on claude`, which takes the line's double-quoted strings, or by
  `# relies on claude: <text>`, each text in backticks, for one the line holds in another form; `# relies on herdr:` takes a command such as `pane close --flag` the same way

An option of Claude Code is looked for in its `--help`, since its bytes hold the name elsewhere too, any other text in the bytes of its program, all in one pass, and a command of herdr in the help of its verb. What was found is kept in `check-tool-versions.json` beside
the check's job slots, so an unchanged version is compared only on texts not yet kept; what is missing is printed at every call until the code or the program holds it no more or again.

Prints `note <path>:<line>: <what is missing>` per use, `note <program>: <why>` for a program it could not compare, then `<n> uses, <m> missing`, and exits 0 whatever it found,
since an update is nobody's change."""

import json
import mmap
import os
import pathlib
import pwd
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CODE = (".py", ".js", ".ts", ".tsx", ".cjs", ".sh")
MARK = re.compile(r"(?:#|//) relies on (claude|herdr)(?:: (.*))?$")
VARIABLE = re.compile(r"\bCLAUDE_[A-Z][A-Z_]*[A-Z]\b")
OPTION = re.compile(r"--[a-zA-Z-]+")
QUOTED = re.compile(r'"((?:[^"\\]|\\.)+)"')
# a call that starts herdr by its name, or by a function of that name, up to the first word that is no plain string, and the options after it
HERDR = re.compile(r'(?:"herdr",\s*|\bherdr\()((?:"[^"]*"(?:,\s*|(?=[\])])))+)(.*)')
SECONDS = 20  # for a program's answer to `--version` or `--help`


def kept_file():
    # the account's home, not HOME, as the check's job slots
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".claude")
    return pathlib.Path(home) / "check-tool-versions.json"


def command_uses(words):
    """The uses of a herdr command given as WORDS: its verbs, and each option with them."""
    verbs = []
    for word in words:
        if word.startswith("-") or len(verbs) == 2:
            break
        verbs.append(word)
    return [" ".join(filter(None, [*verbs, option])) for option in ["", *(word for word in words if re.fullmatch(r"--[a-z-]+", word))]] if verbs else []


def uses(root):
    """[(program, text, `<path>:<line>`)] that the plugins of ROOT rely on; a text of herdr is its verbs, and an option after them."""
    listed = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split("\0")
    plugins = {path.split("/")[0] for path in listed if path.endswith("/.claude-plugin/plugin.json") and path.count("/") == 2}
    found = []
    for path in listed:
        full = pathlib.Path(root, path)
        if path.split("/")[0] not in plugins or "/fixtures/" in path or not full.is_file():
            continue
        if path.endswith("/hooks/hooks.json"):
            lines = full.read_text().splitlines()
            events = json.loads("\n".join(lines)).get("hooks") or {}
            found += [("claude", event, f"{path}:{next((at for at, line in enumerate(lines, 1) if f'"{event}"' in line), 1)}") for event in events]
        if not path.endswith(CODE):
            continue
        for at, line in enumerate(full.read_text(errors="replace").splitlines(), 1):
            where, mark = f"{path}:{at}", MARK.search(line)
            found += [("claude", name, where) for name in VARIABLE.findall(line)]
            if call := HERDR.search(line):
                found += [("herdr", use, where) for use in command_uses([word.strip() for word in QUOTED.findall(call[1])] + [word for word in QUOTED.findall(call[2]) if word.startswith("--")])]
            if mark:
                texts = re.findall(r"`([^`]+)`", mark[2]) if mark[2] else [text for text in QUOTED.findall(line[:mark.start()]) if re.search("[a-z]", text)]
                found += [(mark[1], use, where) for text in texts for use in (command_uses(text.split()) if mark[1] == "herdr" else [text])] or [(mark[1], None, where)]
    return list(dict.fromkeys(found))


def in_program(program, texts):
    """Those of TEXTS that the bytes of PROGRAM hold, in either form its strings are stored in."""
    forms = {form: text for text in texts for form in (text.encode(), text.encode("utf-16-le"))}
    left, found = set(texts), set()
    # the longest first, since one text may begin another
    pattern = re.compile(b"|".join(map(re.escape, sorted(forms, key=len, reverse=True))))
    with open(program, "rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as held:
        for match in pattern.finditer(held):
            hit = {text for text in left if text in forms[match[0]]}
            found |= hit
            left -= hit
            if not left:
                break
    return found


def in_help(program, texts):
    """Those of TEXTS, a verb or two and an option, that the help of PROGRAM knows."""
    helps, found = {}, set()
    for text in texts:
        verbs = tuple(word for word in text.split() if not word.startswith("--"))
        if verbs not in helps:
            told = subprocess.run([program, *verbs, "--help"], capture_output=True, text=True, timeout=SECONDS, stdin=subprocess.DEVNULL)
            helps[verbs] = told.stdout if told.returncode == 0 else None
        option = text.split()[-1] if text.split()[-1].startswith("--") else ""
        if helps[verbs] is not None and (not option or re.search(rf"(?<![\w-]){option}(?![\w-])", helps[verbs])):
            found.add(text)
    return found


def compared(name, texts, kept):
    """(what KEPT now holds of the program NAME for TEXTS, as {version, texts: {text: whether it is there}}, why it could not be compared or None)."""
    program = os.path.realpath(shutil.which(name) or "")
    if not os.path.isfile(program):
        return None, "is not installed, so nothing was compared"
    try:
        version = subprocess.run([shutil.which(name), "--version"], capture_output=True, text=True, timeout=SECONDS, stdin=subprocess.DEVNULL, check=True).stdout.strip()
        before = kept.get(program) or {}
        known = before.get("texts", {}) if version and before.get("version") == version else {}
        if new := sorted(texts - known.keys()):
            helped = [text for text in new if name == "herdr" or OPTION.fullmatch(text)]
            there = (in_help(program, helped) if helped else set()) | (in_program(program, held) if (held := set(new) - set(helped)) else set())
            known = known | {text: text in there for text in new}
        kept[program] = {"version": version, "texts": known}
        return kept[program], None
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return None, f"could not be compared: {type(error).__name__}: {error}"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) > 1 or args and not os.path.isdir(args[0]):
        print(__doc__, file=sys.stderr)
        return 2
    found, file = uses(os.path.abspath(args[0] if args else ROOT)), kept_file()
    try:
        kept = {program: held for program, held in json.loads(file.read_text()).items() if os.path.isfile(program)}
    except (OSError, ValueError, AttributeError):
        kept = {}
    before, missing = json.dumps(kept), 0
    for name in ("claude", "herdr"):
        texts = {text for program, text, _ in found if program == name and text}
        held, why = compared(name, texts, kept) if texts else (None, None)
        if why:
            print(f"note {name}: {why}")
        for program, text, where in found:
            if program == name and (text is None or held and not held["texts"][text]):
                missing += 1
                print(f"note {where}: " + (f"{held['version']} of {name} no longer has `{text}`, which this line relies on; tell your manager" if text else
                                           f"the mark `relies on {name}` names no text, so nothing was compared"))
    if json.dumps(kept) != before:
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            draft = file.with_name(f"{file.name}.{os.getpid()}")
            draft.write_text(json.dumps(kept))
            draft.replace(file)
        except OSError as error:
            print(f"note {file}: {error}, so the next call compares again")
    print(f"{len(found)} uses, {missing} missing")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
