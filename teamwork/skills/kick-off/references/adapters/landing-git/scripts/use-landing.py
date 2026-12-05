#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one operation of the local git landing, which keeps each change in the main checkout's `.teamwork/changes`.

usage: use-landing.py <operation> <args> [--repository <folder>]

  change <branch> <title> <body-file> [base]   file BRANCH as a change into BASE, by default the main checkout's branch; print its url
  merge <change> <sha>                         squash SHA, a head a judge approved by `pick-verdict.py --change`, onto the base; print the new commit
  abandon <change> <reason>                    close an open change unmerged, a worker only its own; print its url
  find <task>...                               print the url of each open change citing one of the tasks"""
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[6] / "lib"))
import board_writers  # noqa: E402
import data_folder  # noqa: E402
import landing_git  # noqa: E402
import usage_parser  # noqa: E402


def wrong_operands(verb, operands):
    """Why the OPERANDS of VERB, a call that fits no operation, are refused."""
    takes = {"change": ("branch", "title", "body-file", "base"), "merge": ("change", "sha"), "abandon": ("change", "reason"), "find": ("task",)}.get(verb)
    if takes is None:
        return f"unknown operation {verb}" if verb else "missing <operation>"
    needed = takes[:3] if verb == "change" else takes
    if len(operands) < len(needed):
        return f"{verb}: missing <{needed[len(operands)]}>"
    if verb == "find":
        return f"find: <task> {next(operand for operand in operands if not re.fullmatch(r'[0-9]{1,18}', operand))}: is no task number"
    return f"{verb}: unexpected argument {operands[len(takes)]}"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    verb, *operands = args or [""]
    if any(argument.startswith("--") for argument in args):
        usage_parser.refuse_call(__doc__, usage_parser.misfit([argument for argument in args if argument.startswith("--")]))
    for argument in args:
        # what is kept on a record or in a commit is UTF-8
        if any("\udc80" <= letter <= "\udcff" for letter in argument):
            sys.exit(f"use-landing: the argument {argument!r} is not UTF-8")
    try:
        if verb == "change" and len(operands) in (3, 4):
            if landing_git.folder() is None:
                sys.exit("use-landing: run it inside the repository")
            common, base = data_folder.common_folder(), operands[3] if operands[3:] else None
            # the HEAD file of a main checkout's `.git` names its branch, read without a git start, when the branch is a loose ref file; a detached HEAD,
            # a git folder with no checkout beside it, a packed branch and a reftable repository, whose HEAD names no branch, are git's to explain
            if base is None and common.name == ".git" and (head := os.fsdecode((common / "HEAD").read_bytes()).strip()).startswith("ref: refs/heads/") \
                    and (common / head.removeprefix("ref: ")).exists():
                base = head.removeprefix("ref: refs/heads/")
            if base is None:
                read = landing_git.git("symbolic-ref", "--short", "HEAD", cwd=common.parent)
                if not (base := read.stdout.strip()):
                    sys.exit(f"use-landing: no branch read from the HEAD of {common.parent}: {read.stderr.strip()}; name the base")
            try:
                body = pathlib.Path(operands[2]).read_text()
            except UnicodeError as e:
                sys.exit(f"use-landing: cannot read {operands[2]}: {e}")
            print(landing_git.change(operands[0], operands[1], body, base))
        elif verb == "merge" and len(operands) == 2:
            print(landing_git.merge(*operands))
        elif verb == "abandon" and len(operands) == 2:
            print(landing_git.abandon(operands[0], operands[1], board_writers.writer()))
        elif verb == "find" and operands and all(re.fullmatch(r"\d{1,18}", operand) for operand in operands):
            for url in landing_git.find(operands):
                print(url)
        else:
            usage_parser.refuse_call(__doc__, wrong_operands(verb, operands))
    except (OSError, LookupError) as e:
        sys.exit(f"use-landing: {e}")
    except Exception as e:  # an input no check above foresaw still ends in its cause, never a traceback
        sys.exit(f"use-landing: {type(e).__name__}: {e}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
