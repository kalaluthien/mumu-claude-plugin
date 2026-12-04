#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print the earlier tasks of this repository most related to WORDS and to the history of each PATH,
best first: each line is `#<n> <kind> <state> <title>`, then the first line of each of its comments
that is a question, report, decision or event of task-grammar.md.

usage: recall-work.py [<words>...] [--path <file>]... [--repository <folder>]

It prints the 10 best."""
import collections
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[5] / "lib"))
import board  # noqa: E402
import data_folder  # noqa: E402
import record_types  # noqa: E402
import task_links  # noqa: E402
import tool_call  # noqa: E402
import usage_parser  # noqa: E402

STOP = set("a an and as at be by for from in into is it its no not of on or the to with".split())
# a file's newest commits say what it is now, its oldest why it exists, so both ends of its history weigh most
PATH_WEIGHT = 3.0
# work continues what was filed just before it: an item's score grows up to 9x, halving per 5 items filed since;
# tuned by replaying 30 past tasks against the earlier tasks each cites
RECENT_GAIN, RECENT_HALF_LIFE = 8, 5
TOP = 10  # the tasks printed


def run(*argv, tries=3):
    for left in reversed(range(tries)):  # gh's list calls fail now and then, then pass on retry
        process = tool_call.run(argv, capture_output=True, text=True)
        if process.returncode == 0 or not left:
            break
    if process.returncode:
        sys.exit(f"recall-work.py: `{' '.join(argv[:3])}` failed: {process.stderr.strip()}")
    return process.stdout


def words(text):
    return [re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word
            for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP and len(word) > 1]


def load():
    found = board.tasks("all")
    if found is None:
        sys.exit("recall-work.py: the board read of the tasks failed")
    items = {}
    for item in found:
        comments = item["comments"]
        kind = "parent" if task_links.parts(item["body"]) else "task"
        items[item["number"]] = {
            "head": f"#{item['number']} {kind} {item['state']}: {item['title']}",
            "text": " ".join([item["title"]] * 3 + [item["body"], *map(record_types.shown, comments)]),
            "records": [record_types.shown(comment).strip().splitlines()[0][:160] for comment in comments if comment["kind"] != "note"],
        }
    return items


def text_scores(items, query):
    """BM25 of the query words over each item's title, body and comments."""
    docs = {number: collections.Counter(words(item["text"])) for number, item in items.items()}
    size = {number: sum(counts.values()) for number, counts in docs.items()}
    mean = sum(size.values()) / max(len(docs), 1)
    document_frequency = collections.Counter(word for counts in docs.values() for word in counts)
    scores = collections.Counter()
    for number, counts in docs.items():
        for word in set(query):
            if counts[word]:
                inverse_frequency = math.log(1 + (len(docs) - document_frequency[word] + .5) / (document_frequency[word] + .5))
                scores[number] += inverse_frequency * counts[word] * 2.2 / (counts[word] + 1.2 * (.25 + .75 * size[number] / mean))
    return scores


def path_scores(paths):
    """The tasks whose commits touched each path, across renames, by the `(#<n>)` each commit's subject cites."""
    scores = collections.Counter()
    for path in paths:
        log = run("git", "log", "--follow", "--format=%s", "--", path)
        subjects = log.splitlines()
        for rank, subject in enumerate(subjects):
            for number in map(int, re.findall(r"\(#(\d+)\)", subject)):
                scores[number] += PATH_WEIGHT / (1 + min(rank, len(subjects) - 1 - rank))
    return scores


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = usage_parser.parser(__doc__)
    parser.add_argument("words", nargs="*")
    parser.add_argument("--path", action="append", default=[])
    options = parser.parse_args(data_folder.enter(args, __doc__))
    items = load()
    newest = max(items, default=1)
    scores = text_scores(items, words(" ".join(options.words))) + path_scores(options.path)
    for number in scores:
        scores[number] *= 1 + RECENT_GAIN * .5 ** ((newest - number) / RECENT_HALF_LIFE)
    ranked = [number for number, _ in scores.most_common() if number in items][:TOP]
    if not ranked:
        print("No earlier task matches; widen the words or name a path.")
    for number in ranked:
        print(items[number]["head"])
        for record in items[number]["records"][:3]:
            print(f"  {record}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
