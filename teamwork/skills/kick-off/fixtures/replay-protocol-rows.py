#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that the protocol, its playbooks, its adapters and the board and landing commands name the same operations, and print
`ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-protocol-rows.py

It reads the ports and their operations in `references/adapters.md`, each adapter `references/adapters.md` names for a port, and the verbs of
`use-board.py` and `use-landing.py`, and lists each operation no playbook and no rule of the protocol's `## Rules` names, each operation no adapter of its
port has a row for, each adapter row that is no operation of its port, each command verb, of a usage line or of its `VERBS`, that no row of its
adapter and no playbook calls, and each adapter file a script of the plugin names that is not there. On this
skill it must list none; on a copy that adds an operation no playbook names, two named only in the Domain or the list itself (`rules-only`), a row outside its port and a verb with no row, it must
list those alone, with a verb added to `VERBS` only and a script naming a missing adapter. Standard library only, Python 3.14."""

import pathlib
import re
import shutil
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

SKILL = pathlib.Path(__file__).resolve().parents[1]
PORT = re.compile(r"^- \*\*(\w+)\*\*: (.*)$", re.M)
ADAPTER = re.compile(r"^\| (\w+) \| \[[^]]+\]\(([^)]+)\) \|", re.M)
OPERATION_ROW = re.compile(r"^\| `([a-z]+)` \|", re.M)
SCRIPTS = {port: (f"scripts/use-{port}.py", re.compile(rf"^usage: use-{port}\.py ([a-z]+)", re.M), f"use-{port}.py {{}}") for port in ("board", "landing")}


VERB_TABLE = re.compile(r"^VERBS = \{(.*?)\}$", re.M | re.S)
VERB_KEY = re.compile(r'"([\w-]+)": \([\w.]+, ')
NAMED_ADAPTER = re.compile(r"""(?:adapters/|["']adapters["'] / ["'])([\w-]+\.md)""")


def operation_rows(path):
    """The operations of an adapter's first table, the one headed `| operation | how |`."""
    text = path.read_text()
    start = text.find("| operation | how |")
    table = text[start:].split("\n\n")[0] if start >= 0 else ""
    return set(OPERATION_ROW.findall(table)), table


def mismatches(skill):
    references = skill / "references"
    protocol = (references / "protocol.md").read_text()
    operations = {(port, name) for port, line in PORT.findall((references / "adapters.md").read_text()) for name in re.findall(r"`([a-z]+)`", line)}
    playbooks = protocol.partition("\n## Rules\n")[2] + "".join(path.read_text() for path in references.rglob("*.md")
                                                if path.name not in ("protocol.md", "adapters.md") and "adapters" not in path.relative_to(references).parts)
    adapters = [(port, references / link) for port, link in ADAPTER.findall((references / "adapters.md").read_text())]
    found = ["{} `{}`: no playbook names it".format(port, name) for port, name in sorted(operations)
             if not re.search("`{}[` ]".format(name), playbooks)]
    rows = {}
    for port, path in adapters:
        names, table = operation_rows(path)
        rows.setdefault(port, set()).update(names)
        found += ["{} `{}`: no operation of the {} port".format(path.name, name, port) for name in sorted(names - {n for p, n in operations if p == port})]
        script, verb, call = SCRIPTS.get(port, ("", None, ""))
        if verb and call.format("") in table:
            found += ["{} `{}`: no row of {} calls it".format(pathlib.Path(script).name, name, path.name)
                      for name in sorted(verbs_of(skill / script, verb)) if call.format(name) not in table and not called(playbooks, call.format(""), name)]
    found += ["{} `{}`: no adapter of its port has a row".format(port, name) for port, name in sorted(operations) if name not in rows.get(port, set())]
    plugin = skill.parents[1]
    found += ["{}: names the missing adapter {}".format(source.name, name) for source in sorted(plugin.rglob("*.py")) if "fixtures" not in source.parts
              for name in sorted(set(NAMED_ADAPTER.findall(source.read_text()))) if not (references / "adapters" / name).is_file()]
    return found


def called(text, command, verb):
    """Whether TEXT calls VERB of COMMAND, as `use-board.py recall` or a link to the command then `` `recall``."""
    return re.search(rf"{re.escape(command.strip())}(?:\]\([^)]*\))? `?{verb}\b", text) is not None


def verbs_of(script, usage):
    text = script.read_text()
    table = VERB_TABLE.search(text)
    return set(usage.findall(text)) | set(VERB_KEY.findall(table.group(1)) if table else [])


def plant(skill):
    def add(path, after, line):
        text = (skill / path).read_text()
        assert after in text, (path, after)
        (skill / path).write_text(text.replace(after, after + line, 1))
    add("references/adapters.md", "- **board**: ", "`ghost`, ")
    # named only where no step is: the protocol's Domain and the list of ports
    add("references/adapters.md", "- **board**: ", "`mute`, `phantom`, ")
    add("references/protocol.md", "## Domain\n\n", "A `mute` task.\n\n")
    for name in ("mute", "phantom"):
        add("references/adapters/board-git.md", "| operation | how |\n| --- | --- |\n", f"| `{name}` | nowhere |\n")
    add("references/adapters/board-git.md", "| operation | how |\n| --- | --- |\n", "| `ghost` | `use-board.py ghost` |\n")
    add("references/adapters/landing-git.md", "| operation | how |\n| --- | --- |\n", "| `wander` | nowhere |\n")
    add("scripts/use-board.py", "usage: use-board.py reopen <task>\n", "usage: use-board.py drift <task>\n")
    add("scripts/use-board.py", "VERBS = {", '"stray": (None, True, []), ')
    (skill / "scripts" / "name-adapter.py").write_text('ROW = "references/adapters/gone.md"\n')


def check(name, problems):
    print("ok " + name if not problems else "FAIL {}: {}".format(name, "; ".join(problems)))
    return not problems


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    holds = check("the protocol, its playbooks, adapters and scripts name the same operations", mismatches(SKILL))
    wanted = {"board `mute`: no playbook names it", "board `phantom`: no playbook names it", "board `ghost`: no playbook names it", "landing-git.md `wander`: no operation of the landing port",
              "use-board.py `drift`: no row of board-git.md calls it", "use-board.py `stray`: no row of board-git.md calls it",
              "name-adapter.py: names the missing adapter gone.md"}
    with tempfile.TemporaryDirectory() as work:
        copy = pathlib.Path(work) / "teamwork" / "skills" / "kick-off"
        shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("fixtures", "__pycache__"))
        plant(copy)
        listed = set(mismatches(copy))
    problems = ["missing " + line for line in sorted(wanted - listed)] + ["wrongly lists " + line for line in sorted(listed - wanted)]
    holds = check("rules-only", [line for line in problems if "`mute`" in line or "`phantom`" in line]) and holds
    holds = check("a planted operation no playbook names, row outside its port and verb with no row are listed alone", problems) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
