#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay `estimate-task-time.py` over the closed tasks of the repository the current folder is in, in time order.

usage: backtest-estimate.py [--from-json <file>] [--repository <folder>]

The first 60% calibrate the range
levels, the last 40% only score: held-out coverage of the per-task range, its median width and median absolute error, for
the estimator and for the baseline (the p10-p90 of all earlier tasks), then how often the bootstrap total covers the
actual sum over 5 consecutive tasks. `--from-json` is {"<repository>": [tasks]} in place of the board."""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[5] / "lib"))
import data_folder  # noqa: E402
import task_backtest  # noqa: E402
import task_history  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = usage_parser.parser(__doc__, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from-json", type=usage_parser.json_file)
    options = parser.parse_args(data_folder.enter(args, __doc__))
    fixture = options.from_json
    if fixture and not isinstance(fixture, dict):
        sys.exit("backtest-estimate.py: --from-json: the file holds no object of histories by repository")
    repos = list(fixture) if fixture else [task_history.own_repository()]
    pooled = [0, 0]
    for repo in repos:
        rows = task_history.rows(fixture[repo] if fixture else task_history.fetch())
        result = task_backtest.backtest(rows)
        if result is None:
            print(f"{repo}\ttoo few closed tasks ({len(rows)}) to fit and score")
            continue
        estimator, baseline = result["estimator"], result["baseline"]
        print(f"{repo}\t{result['tasks']} tasks, {result['scored']} scored; fitted levels p{result['levels'][0]*100:.0f}-p{result['levels'][1]*100:.0f} "
              f"(fit coverage {result['fit_coverage']:.2f}); total levels p{result['total_levels'][0]*100:.0f}-p{result['total_levels'][1]*100:.0f} "
              f"(fit coverage {result['total_fit_coverage'] if result['total_fit_coverage'] is None else format(result['total_fit_coverage'], '.2f')})")
        print("\tcoverage\tmedian width h\tmedian abs error h")
        print(f"estimator\t{estimator['coverage']:.2f}\t{estimator['width']:.1f}\t{estimator['error']:.1f}")
        print(f"baseline\t{baseline['coverage']:.2f}\t{baseline['width']:.1f}\t{baseline['error']:.1f}")
        print(f"width estimator/baseline\t{estimator['width'] / baseline['width']:.2f}")
        print(f"total of 5 tasks covered\t{result['covered'] / result['runs']:.2f} over {result['runs']} runs "
              )
        pooled[0] += result["covered"]
        pooled[1] += result["runs"]
    if pooled[1]:
        print(f"pooled total coverage\t{pooled[0] / pooled[1]:.2f} over {pooled[1]} runs")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
