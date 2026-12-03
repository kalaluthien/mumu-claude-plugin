#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check which cases `replay_probe.Cases` runs and what its verdict says of a selected name no case holds, and print `ok <case>` or `fail <case>: <what it saw>`
per case, then `PASS case selection` or `FAIL case selection`; exit 1 on any failure:
- `missing`: of two missing names ahead of an existing one, the existing case runs, each missing name gets its own `fail` line and the verdict is `FAIL` with exit 1;
- `default`: with no selection, every case runs and the verdict is `PASS` with exit 0.

usage: replay-case-selection.py"""
import contextlib
import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402


def run(**selection):
    """(the exit code, the lines printed) of a runner holding the cases `one` and `two`, its `Cases` built with SELECTION."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        inner = replay_probe.Cases(**selection)
        for name in ("one", "two"):
            if inner.wanted(name):
                inner.step(name, True)
        code = inner.finish()
    return code, printed.getvalue().splitlines()


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    cases = replay_probe.Cases("case selection")
    missing = run(only=["gone", "lost", "two"])
    cases.step("missing", missing == (1, ["ok two", "fail gone: no case of this name", "fail lost: no case of this name", "FAIL"]), missing)
    default = run()
    cases.step("default", default == (0, ["ok one", "ok two", "PASS"]), default)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
