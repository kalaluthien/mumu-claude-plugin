#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run test-gap-features.py on the kept table of past `fix` rounds and on tables made from it. Print `ok <case>` or
`fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `history`: the kept table holds at least 150 rounds of at least 30 changes with a known later outcome; the script prints its counts,
  the missed rate with a 95% interval within 0.012 of the one this runner finds by resampling the changes, and the price of a fault
  from that interval's ends; then a line per feature (first round; 1, 2 to 3, 4 or more gaps; under 200, under 600 or more lines, a round of
  unknown size left out; each gap class) with the missed rounds of each value as this runner counts them, and ends
  `no feature predicts`, which is what the judge's flat verdict rule rests on;
- `planted`: the same table with `missed` planted on every round naming a document gap prints that class as predicting, its gain
  within 0.02 of the variance a perfect feature removes and reached by 0 of 400 shuffles;
- `refused`: a missing table, one with no missed round and an option print what was wrong, then the usage, exit 2.

usage: replay-gap-features.py"""
import pathlib
import random
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SKILL = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "references" / "judge" / "scripts" / "test-gap-features.py"
TABLE = SKILL / "assets" / "soft-rounds.tsv"
FEATURE = r"(predicts|no signal): ([^;]+); missed ([^;]+); Brier gain ([+-]\d\.\d{4}), reached by (\d+) of 400 shuffles"


def counted(rows, value):
    """The `<value>: <missed> of <rounds>` text of ROWS grouped by VALUE, a round it gives None left out."""
    groups = {}
    for row in rows:
        if row[2] != "unknown" and value(row) is not None:
            groups.setdefault(value(row), []).append(row[2] == "missed")
    return ", ".join(f"{key}: {sum(group)} of {len(group)}" for key, group in sorted(groups.items(), key=lambda pair: str(pair[0])))


def band(number, edges):
    return sum(number >= edge for edge in edges)


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    cases = replay_probe.Cases()
    header, *rows = [line.split("\t") for line in TABLE.read_text().splitlines()]
    with replay_probe.scratch("gap-features-") as work:
        box = replay_probe.Sandbox(work)

        def run(*argv):
            done = box.python(SCRIPT, *argv, cwd=work)
            return done.returncode, done.stdout, done.stderr

        def table(name, later, rows=rows):
            """A copy of ROWS whose known outcomes LATER gives, by row and index."""
            lines = [header] + [row[:2] + [later(row, index) if row[2] != "unknown" else "unknown"] + row[3:] for index, row in enumerate(rows)]
            return str(replay_probe.write_text(work, name, "".join("\t".join(line) + "\n" for line in lines)))

        def features(out):
            return {found[2]: found.groups() for found in map(re.compile(FEATURE).fullmatch, out.splitlines()[3:-1]) if found}

        code, out, error = run()
        lines = out.splitlines()
        known = [row for row in rows if row[2] != "unknown"]
        missed = [row for row in known if row[2] == "missed"]
        sampler = random.Random(7)
        by_change = {}
        for row in known:
            by_change.setdefault(row[0], []).append(row[2] == "missed")
        draws = []
        for _ in range(20000):
            drawn = [label for group in sampler.choices(list(by_change.values()), k=len(by_change)) for label in group]
            draws.append(sum(drawn) / len(drawn))
        low, high = sorted(draws)[500], sorted(draws)[19500]
        first = re.fullmatch(r"(\d+) past `fix` rounds named no code fault or failed scenario; (\d+) have no known later outcome\.", lines[0]) if lines else None
        rate = re.fullmatch(r"missed: (\d+) of (\d+) rounds in (\d+) of (\d+) changes, rate (0\.\d\d), 95% interval (0\.\d\d) to (0\.\d\d) by resampling changes\.", lines[1]) if first else None
        price = re.fullmatch(r"Another round pays only when a fault on main costs more than (\d+\.\d) to (\d+\.\d) judge rounds\.", lines[2]) if rate else None
        expected = {"first round": counted(rows, lambda row: row[1] == "1"),
                    "gaps (1, 2 to 3, 4 or more)": counted(rows, lambda row: band(sum(map(int, row[4:])), (2, 4))),
                    "lines (under 200, under 600, more)": counted(rows, lambda row: None if row[3] == "-" else band(int(row[3]), (200, 600))),
                    **{f"names a {name} gap": counted(rows, lambda row, at=at: int(row[at]) > 0) for at, name in enumerate(header[4:], 4)}}
        shown = features(out)
        cases.step("history", (code, error) == (0, "") and price is not None and len(header) == 10 and len(known) >= 150 and len({row[0] for row in known}) >= 30
                   and [int(first[1]), int(first[2])] == [len(rows), len(rows) - len(known)]
                   and [int(rate[index]) for index in (1, 2, 3, 4)] == [len(missed), len(known), len({row[0] for row in missed}), len({row[0] for row in known})]
                   and rate[5] == f"{len(missed) / len(known):.2f}" and abs(float(rate[6]) - low) < 0.012 and abs(float(rate[7]) - high) < 0.012
                   and 1 / (float(rate[7]) + 0.006) - 0.06 < float(price[1]) < 1 / (float(rate[7]) - 0.006) + 0.06
                   and 1 / (float(rate[6]) + 0.006) - 0.06 < float(price[2]) < 1 / (float(rate[6]) - 0.006) + 0.06
                   and list(shown) == list(expected) and len(lines) == 4 + len(expected) and {name: found[2] for name, found in shown.items()} == expected
                   and {found[0] for found in shown.values()} == {"no signal"} and lines[-1] == "no feature predicts",
                   (code, out, error, low, high, expected))  # the ends differ by the script's 2000 draws and its two printed places
        document = run(table("document.tsv", lambda row, index: "missed" if int(row[5]) else "none"))
        share = sum(int(row[5]) > 0 for row in known) / len(known)
        perfect = features(document[1]).get("names a document gap", ("", "", "", "0", "-1"))
        cases.step("planted", document[0] == 0 and perfect[0] == "predicts" and abs(float(perfect[3]) - share * (1 - share)) < 0.02 and perfect[4] == "0"
                   and re.fullmatch(r"features that predict: (.*, )?names a document gap(, .*)?", document[1].splitlines()[-1]),
                   document[1][-1500:])
        usage = SCRIPT.read_text().split('"""')[1] + "\n"
        refused = [run(str(pathlib.Path(work, "nowhere.tsv"))), run(table("calm.tsv", lambda row, index: "none")), run("--x")]
        cases.step("refused", all(code == 2 and not out and error.startswith("test-gap-features.py: ") and error.endswith(usage) for code, out, error in refused), refused)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
