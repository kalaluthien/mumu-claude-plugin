#!/usr/bin/env python3
"""Check that the lint refuses a criterion that names no `covers:` clause, on a task numbered from 1610 and on a body not yet filed, run under
an isolated environment, and print `ok <case>` or `fail <case>: <what differed>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- refuse: a `[check]` and a `[score]` with no `covers:`, one whose `covers:` names nothing, one whose part stands in no code span and one whose clause is a longer word, `recovers:`, print `<n>: no covers`
  and exit 1, for a body given alone and for task 1610; of two criteria only the one without the clause is named, and a criterion's other defect stays before it on its line;
- pass: a criterion whose `covers:` names a path, a folder, a section, or several parts prints nothing and exits 0, and a `[task]` part needs none;
- dated: task 1609, with no `covers:`, prints nothing and exits 0;
- teach: the refusal prints the form to write, and the criterion with that form's first part added passes;
- kept: `run-criteria.py --since` on a repository whose fix touched one of two parts names the criterion of the other part `unchanged`, and with the
  clause taken from that criterion names it `judge again`, which is what the rule saves.

usage: replay-covers-rule.py"""
import pathlib
import re
import subprocess
import sys

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

HEAD = "## Definition of done\n\n"
CHECK = "{}. [check] **The probe prints PASS when it runs**: `python3 {}` prints `PASS`; on base `FAIL`{}.\n"
SCORE = "1. [score] **The page reads well to a newcomer**: sample: the page; rubric: yes 2, no 0; base scores 0 of 2; passes at 2 of 2{}.\n"


def lint(body, task=None):
    return subprocess.run([sys.executable, str(SCRIPTS / "check-criteria.py"), *(["--task", str(task)] if task else []), "-"], input=body, capture_output=True, text=True, env=ENVIRONMENT)


def case_refuse():
    bodies = {"a check": CHECK.format(1, "a.py", ""), "a score": SCORE.format(""), "an empty clause": CHECK.format(1, "a.py", "; covers:"),
              "a bare part": CHECK.format(1, "a.py", "; covers: a.py"), "a longer word": CHECK.format(1, "a.py", "; recovers: `a.py`")}
    for name, body in bodies.items():
        for task in (None, 1610):
            done = lint(HEAD + body, task)
            if done.returncode != 1 or done.stdout.splitlines()[:1] != ["1: no covers"]:
                return f"{name} with no covers, task {task}, was not refused: exit {done.returncode}, {done.stdout!r}"
    done = lint(HEAD + CHECK.format(1, "a.py", "; covers: `a.py`") + CHECK.format(2, "b.py", ""))
    if done.returncode != 1 or [line for line in done.stdout.splitlines() if line[:1].isdigit()] != ["2: no covers"]:
        return f"of two criteria the one without covers was not the one named: exit {done.returncode}, {done.stdout!r}"
    done = lint(HEAD + CHECK.format(1, "a.py", "").replace("; on base `FAIL`", "") + CHECK.format(2, "b.py", "; covers: `b.py`").replace("; on base `FAIL`", ""))
    if done.returncode != 1 or [line for line in done.stdout.splitlines() if line[:1].isdigit()] != ["1: no base output, not a scenario, no covers", "2: no base output, not a scenario"]:
        return f"a criterion with another defect did not keep it beside no covers: exit {done.returncode}, {done.stdout!r}"
    return None


def case_pass():
    for parts in ("`a.py`", "`lib/`", "`notes.md#usage`", "`a.py`, `lib/`, `notes.md#usage`"):
        for body in (CHECK.format(1, "a.py", "; covers: " + parts), SCORE.format("; covers: " + parts)):
            done = lint(HEAD + body)
            if done.returncode or done.stdout:
                return f"a criterion covering {parts} was refused: exit {done.returncode}, {done.stdout!r}"
    done = lint(HEAD + CHECK.format(1, "a.py", "; covers: `a.py`") + "2. [task] #7 Build the second half of it\n")
    return None if not done.returncode and not done.stdout else f"a part was asked for covers: exit {done.returncode}, {done.stdout!r}"


def case_dated():
    done = lint(HEAD + CHECK.format(1, "a.py", ""), 1609)
    return None if not done.returncode and not done.stdout else f"a task below the cut-off was refused: exit {done.returncode}, {done.stdout!r}"


def case_teach():
    done = lint(HEAD + CHECK.format(1, "a.py", ""))
    form = re.search(r"`(covers: `[^`]+`)", done.stdout)
    if not form:
        return f"the refusal prints no `covers:` form: {done.stdout!r}"
    again = lint(HEAD + CHECK.format(1, "a.py", "; " + form.group(1)))
    return None if not again.returncode and not again.stdout else f"the criterion fixed by `{form.group(1)}` was still refused: exit {again.returncode}, {again.stdout!r}"


def case_kept(work):
    def git(*argv):
        return subprocess.run(["git", "-C", str(work), *argv], capture_output=True, text=True, env=ENVIRONMENT).stdout.strip()

    def since(body):
        replay_probe.write_text(work, "body.md", body)
        done = subprocess.run([sys.executable, str(SCRIPTS / "run-criteria.py"), "--since", first, "--repository", str(work), str(work / "body.md")], capture_output=True, text=True, env=ENVIRONMENT)
        return [line for line in done.stdout.splitlines() if line.startswith("2: ")], done

    work.mkdir()
    git("init", "-q", "-b", "main")
    for name in ("a.py", "b.py"):
        replay_probe.write_text(work, name, "print('PASS')\n")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "first")
    first = git("rev-parse", "HEAD")
    replay_probe.write_text(work, "a.py", "print('PASS')  # fixed\n")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "fix")
    named, done = since(HEAD + CHECK.format(1, "a.py", "; covers: `a.py`") + CHECK.format(2, "b.py", "; covers: `b.py`"))
    if len(named) != 1 or not named[0].startswith("2: unchanged since"):
        return f"the criterion of the untouched part was not kept: exit {done.returncode}, {done.stdout!r} {done.stderr[-300:]!r}"
    named, done = since(HEAD + CHECK.format(1, "a.py", "; covers: `a.py`") + CHECK.format(2, "b.py", ""))
    if len(named) != 1 or not named[0].startswith("2: judge again"):
        return f"the criterion with no covers was not judged again: exit {done.returncode}, {done.stdout!r} {done.stderr[-300:]!r}"
    return None


def main(args):
    global ENVIRONMENT
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases()
    with replay_probe.scratch("covers-rule-") as work:
        ENVIRONMENT = replay_probe.isolated(work)
        for name, case in (("refuse", case_refuse), ("pass", case_pass), ("dated", case_dated), ("teach", case_teach), ("kept", lambda: case_kept(work / "repository"))):
            why = case()
            cases.step(name, not why, why)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
