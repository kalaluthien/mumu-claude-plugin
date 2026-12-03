#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print one row per closed task that holds no parts: number, labels, criteria count, start, end, hours and where the start came
from (`change`: the first commit of the merged change that cites it; `created`: no such change, so its creation), then
the count of rows per start source.

usage: list-task-durations.py [--repository <folder>]

It reads the board of the repository the current folder is in."""
import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[5] / "lib"))
import data_folder  # noqa: E402
import task_history  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    tasks = task_history.fetch()
    table = task_history.rows(tasks)
    print("number\tlabels\tcriteria\tstart\tend\thours\tsource")
    for row in table:
        print(f"{row['number']}\t{','.join(row['labels'])}\t{row['criteria']}\t{row['start']}\t{row['end']}\t{row['hours']:.1f}\t{row['source']}")
    counts = collections.Counter(row["source"] for row in table)
    print(f"rows: {len(table)} (change {counts['change']}, created {counts['created']}); hours run from the start source to the close")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
