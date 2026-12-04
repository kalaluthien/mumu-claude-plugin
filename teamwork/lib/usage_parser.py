"""Makes an argparse parser that answers a call it cannot read as AGENTS.md's Script form says, and refuses one a script reads itself the same way."""
import argparse
import json
import pathlib
import re
import sys


def report_failure(kind, error, _trace):
    """One line naming the cause of an exception no script caught, in place of a traceback."""
    said = getattr(error, "stderr", None) or ""  # a failed command's own words are the cause
    print(f"{pathlib.Path(sys.argv[0]).name}: {kind.__name__}: {' '.join(f'{error} {said}'.split())}", file=sys.stderr)


sys.excepthook = report_failure  # every script imports this module before it can fail


def parser(doc, **options):
    """An ArgumentParser that prints DOC on stderr and exits 2 on a call it cannot read, instead of argparse's own usage line."""
    made = argparse.ArgumentParser(add_help=False, **options)
    made.error = lambda message: refuse(doc, f"{made.prog}: {message}")
    return made


def json_file(path):
    """An argparse `type` that reads the JSON file at PATH, refusing one that is not JSON by its path; one it cannot open ends the script, exit 1."""
    try:
        return json.loads(pathlib.Path(path).read_text())
    except OSError as e:
        sys.exit(f"{pathlib.Path(sys.argv[0]).name}: cannot read {path or repr(path)}: {e}")
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"cannot read {path} as JSON: {e}") from e


def refuse(doc, reason=None):
    if reason:  # the docstring alone hides which argument was missing or wrong
        print("".join(letter if letter.isprintable() else repr(letter)[1:-1] for letter in reason), file=sys.stderr)  # an argument holding a newline must not cut the line
    print(doc, file=sys.stderr)
    sys.exit(2)


def refuse_call(doc, reason):
    """`refuse` for a call a script reads itself, REASON naming the wrong argument."""
    usage = re.search(r"^usage:.*?(?=\n\s*\n|\Z)", doc, re.S | re.M)
    unknown = re.search(r"unknown option (\S+)$", reason)
    if unknown and unknown[1] in re.findall(r"--[a-z][\w-]*", usage[0]):  # a flag the usage names is never unknown
        reason = f"{reason[:unknown.start()]}{unknown[1]}: out of place, given twice or without its value"
    refuse(doc, f"{pathlib.Path(sys.argv[0]).name}: {reason}")


def misfit(words, *names, known=()):
    """Why WORDS, refused where one word for each of NAMES fits beside the flags KNOWN, do not: their first other flag, else the first of NAMES with no word, else the first word past them."""
    option = next((word for word in words if word.startswith("-") and word not in known), None)
    if option is not None:
        return f"unknown option {option}"
    if len(words) < len(names):
        return f"missing <{names[len(words)]}>"
    return f"unexpected argument {words[len(names)]}"
