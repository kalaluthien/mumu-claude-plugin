#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start stand-in runners by `run_every` of `lib/replay_probe.py`, and print `ok <case>` or `fail <case>: <detail>` per case, then `PASS case runs` or `FAIL case runs`:
- `bound`: told by CHECK_CASES to run 2 cases at once, a runner of 6 runs each of them, never more than 2 at once, and with no such word all 6 at once
- `chain`: a runner that empties its arguments ends at its first child, with an error that names the script and why
- `nested`: a case may start the cases of another script

usage: replay-case-runs.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

HEAD = f"import os, pathlib, sys, time\nsys.path.insert(0, {str(pathlib.Path(replay_probe.__file__).parent)!r})\nimport replay_probe\nLOG = pathlib.Path(__file__).with_suffix('.log')\n"
# a case ends half a second after TEAMWORK_WIDE of them have started, so those that may run together are seen together, on a busy machine too
CROWD = HEAD + """
def cases():
    return LOG.read_text().split() if LOG.exists() else []
if not sys.argv[1:]:
    sys.exit(replay_probe.run_every(__file__, "--case", "abcdef"))
def note(word):
    with LOG.open("a") as handle:
        handle.write(word + "\\n")
note("start")
replay_probe.until(lambda: cases().count("start") >= int(os.environ["TEAMWORK_WIDE"]), 60)
time.sleep(0.5)
note("end")
"""
# it stops by itself after 5 starts, so a harness that lets it go on ends too
CHAIN = HEAD + """
with LOG.open("a") as handle:
    handle.write("start\\n")
if len(LOG.read_text().split()) > 5:
    sys.exit("no end")
sys.argv[1:] = []
sys.exit(replay_probe.run_every(__file__, "--case", ["only"]))
"""
OUTER = HEAD + """
import subprocess
if not sys.argv[1:]:
    sys.exit(replay_probe.run_every(__file__, "--case", ["outer"]))
sys.exit(subprocess.run([sys.executable, pathlib.Path(__file__).with_name("crowd.py")]).returncode)
"""


def most_at_once(notes):
    now = most = 0
    for note in notes:
        now += 1 if note == "start" else -1
        most = max(most, now)
    return most


def main():
    replay_probe.no_words(__doc__)
    cases = replay_probe.Cases("case runs")
    with replay_probe.scratch("case-runs-") as work:
        plain = {key: value for key, value in replay_probe.isolated(work).items() if key != "CHECK_CASES"}
        crowd, chain, outer = (replay_probe.write_text(work, f"{name}.py", text) for name, text in (("crowd", CROWD), ("chain", CHAIN), ("outer", OUTER)))

        def run(script, **told):
            log = script.with_suffix(".log")
            log.unlink(missing_ok=True)
            done = replay_probe.sh(sys.executable, script, cwd=work, environment=plain | told, check=False)
            return done, log.read_text().split() if log.exists() else []
        (few, notes), (all_, wide) = run(crowd, CHECK_CASES="2", TEAMWORK_WIDE="2"), run(crowd, TEAMWORK_WIDE="6")
        cases.step("bound", few.returncode == all_.returncode == 0 and notes.count("end") == wide.count("end") == 6 and (most_at_once(notes), most_at_once(wide)) == (2, 6), f"{few} {notes}; {all_} {wide}")
        done, notes = run(chain)
        cases.step("chain", done.returncode == 1 and len(notes) == 2 and f"{chain}: it was started for `--case only` alone" in done.stdout and "sys.argv" in done.stdout, f"{notes} {done}")
        done, _ = run(outer, TEAMWORK_WIDE="6")
        cases.step("nested", done.returncode == 0 and done.stdout == "PASS\n", done)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
