#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Read criteria the way a worker writes them with check-criteria.py, and run them with run-criteria.py on a scratch git repository, and print
`ok <case>` or `fail <case>: <what it saw>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `substitution`: a scenario whose test runs the system inside `$(...)`, one holding parentheses, or backticks is no text scan, while a grep of a
  single-quoted `'$(...)'`, which is literal text, is one;
- `live-forms`: a check that starts `claude -p` inside a substitution, after a quoted `)`, a nested substitution or an escaped quote there, or inside backticks, or behind `npx`, `sudo` or a brace group, with no replayable
  first stage, is named `live stage not replayable`;
- `many`: an early task's body of six criteria is named `more than 5 criteria`;
- `quoted-words`: a scenario that greps a single- or double-quoted `<div>`, runs inline code holding a quoted `...`, hands a script a quoted `...` word or a double-quoted `<div>` behind an escaped quote, or
  hands a prompt naming `claude -p` to a script, is no placeholder, elided command or live session;
- `unquoted-elision`: a `...` or `…` standing as a word outside quotes is an elided command, named once;
- `once`: a check with no `on base` value is named `not a scenario` alone, and one that quotes `PASS` on base too;
- `one-grammar`: an early task's check that quotes the base after `prints`, or `on main`, is `not a scenario`, as a new task's is;
- `early-write`: an early task's body whose criterion name is one word prints the `write:` line `use-board.py edit` would refuse it by;
- `fenced-path`: a Goal whose only `Path:` line sits in a fence has no path;
- `empty`: a Definition of done with no criterion and no part is named `no criterion`;
- `one-reading`: a part named twice counts once, and the criteria count of a closed task counts its `[check]` and its `[score]`, never a `[check]` its
  summary names or a fence shows;
- `score-base`: a `[score]` that names the base with no number before the next `;` or names only a `baseline`, is named `no base measure`, and one whose base scores a number, after a
  file name's dot, written `Base` or in a code span that holds only the measure, is not, while digits in a command's code span measure nothing;
- `watched-before-prints`: the paths after `watches:` end where `prints` starts, written before it with no `;`, as they end at the clause's end after it, and a path named `prints.py` stays a path;
- `last-line`: a scenario that prints a case's `PASS` and then fails another case, exit 1, is a `fail` row and the run exits 1, while one that prints
  its cases' lines and then `PASS`, exit 0, is a `pass` row, while one whose `FAIL` line a later stage sorted before its `PASS`, one that prints a line after its `PASS`, and one that prints a
  `fail <case>` line before its `PASS`, each exit 0, are `fail` rows;
- `stray-kept`: a run at the head in a folder under the temporary folder leaves alive a process that names a file of that folder, since only the copies a
  run makes have their leftover processes killed, while a `--base` run kills the process a check left naming a file of the base copy it made;
- `status`: a scenario that prints `PASS` alone but exits 1 is a `fail` row, and one that prints nothing and exits 0 is a `fail` row with no traceback.

usage: replay-criterion-forms.py"""
import os
import pathlib
import subprocess
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

CHECKER = SKILL / "scripts" / "check-criteria.py"
RUNNER = SKILL / "scripts" / "run-criteria.py"
GOAL = "A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: the probe run; meets: the owner\n\n## Definition of done\n\n"


def criterion(command, base="on base `FAIL`", name="The probe prints PASS when it runs"):
    span = f"`` {command} ``" if "`" in command else f"`{command}`"  # a backtick in the command needs a longer fence, as Markdown writes it
    return f"1. [check] **{name}**: {span} prints `PASS`; {base}; covers: `probe.py`.\n"


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    with replay_probe.scratch("criterion-forms-") as work:
        return replay(replay_probe.Sandbox(work, commit=False))


def replay(box):
    cases = replay_probe.Cases()
    step = cases.step
    (box.repository / "probe.py").write_text("print('PASS')\n")
    box.git("add", ".")
    box.git("commit", "-q", "-m", "base")

    def lint(text, task=None):
        path = replay_probe.write_text(box.work, "body.md", GOAL + text)
        return box.python(CHECKER, *(["--task", str(task)] if task else []), path)

    def lines(done):
        return [line for line in done.stdout.splitlines() if line.startswith("1:")]

    run_forms = [lint(criterion(command)) for command in ('[ "$(python3 probe.py)" = PASS ] && echo PASS || echo FAIL',
                                                          "[ \"$(python3 probe.py '(x)')\" = PASS ] && echo PASS || echo FAIL",
                                                          '[ "`python3 probe.py`" = PASS ] && echo PASS || echo FAIL')]
    literal = lint(criterion("grep -q '$(python3 probe.py)' probe.py && echo PASS || echo FAIL"))
    step("substitution", all(done.returncode == 0 and not lines(done) for done in run_forms) and lines(literal) == ["1: text scan"],
         [done.stdout for done in run_forms + [literal]])

    live = [lint(criterion(command)) for command in ("""echo "$(claude -p 'say hi')" | grep -q hi && python3 probe.py""", "echo `claude -p hi` | grep -q hi && python3 probe.py",
                                                     "npx claude -p hi | grep -q hi && python3 probe.py", "sudo claude -p hi | grep -q hi && python3 probe.py",
                                                     "{ claude -p hi; } | grep -q hi && python3 probe.py",
                                                     """echo "$(printf ')'; claude -p hi)" | grep -q hi && python3 probe.py""",
                                                     'echo "$(echo $(claude -p hi))" | grep -q hi && python3 probe.py',
                                                     'echo "$(printf \\"x\\"; claude -p hi)" | grep -q hi && python3 probe.py')]
    step("live-forms", all(lines(done) == ["1: live stage not replayable"] for done in live), [done.stdout for done in live])

    many = lint("".join(criterion("python3 probe.py", name=f"The probe prints PASS on run {n}").replace("1. ", f"{n}. ", 1) for n in range(1, 7)), task=1000)
    step("many", "body: more than 5 criteria" in many.stdout, many.stdout)

    quoted = [lint(criterion(command)) for command in ("python3 probe.py > out.html; grep -q '<div>' out.html || python3 probe.py",
                                                       'python3 probe.py > out.html; grep -q "<div>" out.html || python3 probe.py',
                                                       'python3 probe.py "..."',
                                                       'python3 probe.py "a \\"<div>\\" b"',
                                                       "python3 -c 'import subprocess; print(\"...\")' && python3 probe.py",
                                                       "python3 probe.py 'now run claude -p on it'")]
    step("quoted-words", all(done.returncode == 0 and not lines(done) for done in quoted), [done.stdout for done in quoted])

    elided = [lint(criterion(command)) for command in ("python3 probe.py ...", "python3 probe.py …")]
    step("unquoted-elision", all(lines(done) == ["1: elided command"] for done in elided), [done.stdout for done in elided])

    bare = lint(criterion("python3 probe.py", base="it runs"))
    passing = lint(criterion("python3 probe.py", base="on base `PASS`"))
    step("once", lines(bare) == ["1: not a scenario"] and lines(passing) == ["1: not a scenario"], (bare.stdout, passing.stdout))

    early = [lint(criterion("python3 probe.py", base=base).replace("prints `PASS`", "prints ok"), task=1000) for base in ("on base prints ok", "on main nothing")]
    step("one-grammar", all(lines(done) == ["1: not a scenario"] for done in early), [done.stdout for done in early])

    done = lint(criterion("python3 probe.py", name="Probe"), task=1000)
    step("early-write", done.returncode == 1 and any(line.startswith("write: ") for line in done.stdout.splitlines()), done.stdout)

    done = box.python(CHECKER, replay_probe.write_text(box.work, "fenced.md", GOAL.replace("Path: caller: the probe run; meets: the owner", "```\nPath: caller: the probe run; meets: the owner\n```") + criterion("python3 probe.py")))
    step("fenced-path", "goal: no path in the Goal" in done.stdout, done.stdout)

    done = lint("")
    step("empty", "body: no criterion" in done.stdout and done.returncode == 1, done.stdout)

    two = GOAL.replace("A summary.", "A summary of a [check] and a [score].") + criterion("python3 probe.py") + "```\n9. [check] **An example**: `true` prints `PASS`.\n```\n" + "2. [score] **The probe reads well**: sample: a run; rubric: yes 2, no 0; base scores 0; covers: `probe.py`.\n" \
        + "3. [task] #7 a child\n4. [task] #7 the same child\n"
    code = ("import json, sys, task_history, task_links; body = open(sys.argv[1]).read(); "
            "row = task_history.rows([dict(number=9, labels=[], body=body.replace('3. [task] #7 a child\\n4. [task] #7 the same child\\n', ''), createdAt='2026-01-01T00:00:00Z', closedAt='2026-01-02T00:00:00Z')]); "
            "print(json.dumps([task_links.parts(body), row[0]['criteria']]))")
    read = box.evaluate(code, replay_probe.write_text(box.work, "two.md", two))
    step("one-reading", read == [[7], 2], read)

    score = "1. [score] **The probe reads well to the owner**: sample: three probe runs; rubric: yes 2, no 0 for each clear line; {base}; covers: `probe.py`.\n"
    vague = [lint(score.format(base=base)) for base in ("better than the base", "better than the base; 3 runs", "baseline 3", "better than the base on `run-criteria.py --base 3`")]
    measured = [lint(score.format(base=base)) for base in ("base scores 2 of 6", "base: draw.tsx scores 0 of 6", "Base measured 3.67 of 6", "base scores `0 of 6`")]
    step("score-base", all(lines(done) == ["1: no base measure"] for done in vague) and not any(lines(done) for done in measured),
         [done.stdout for done in vague + measured])

    watched = box.evaluate("import json, sys, criteria_check; print(json.dumps([criteria_check.watched(detail) for detail in sys.argv[1:]]))",
                           "`claude -p hi | grep -q hi` watches: probe.py prints `PASS`; on base `FAIL`.",
                           "`claude -p hi | grep -q hi` prints `PASS`; on base `FAIL`; watches: probe.py notes.md.",
                           "`claude -p hi | grep -q hi` watches: prints.py probe.py prints `PASS`; on base `FAIL`.",
                           "`claude -p hi | grep -q hi` watches: probe.py prints.py prints `PASS`; on base `FAIL`.")
    step("watched-before-prints", watched == [["probe.py"], ["probe.py", "notes.md"], ["prints.py", "probe.py"], ["probe.py", "prints.py"]], watched)

    def run(command):
        path = replay_probe.write_text(box.work, "run.md", GOAL + criterion(command))
        return box.python(RUNNER, "--fresh", path, cwd=box.repository)

    failed = run("printf 'case a: PASS\\ncase b: FAIL\\nFAIL\\n'; exit 1")
    passed = run("printf 'case a: PASS\\ncase b: PASS\\nPASS\\n'")
    sorted_out = run("printf 'PASS\\nFAIL\\n' | sort")
    trailing, case_failed = run("printf 'PASS\\nok x\\n'"), run("printf 'fail x\\nPASS\\n'")
    step("last-line", failed.returncode == 1 and "| fail |" in failed.stdout and passed.returncode == 0 and "| pass |" in passed.stdout
         and all(done.returncode == 1 and "| fail |" in done.stdout for done in (sorted_out, trailing, case_failed)),
         (failed.returncode, failed.stdout, passed.returncode, passed.stdout, sorted_out.stdout, trailing.stdout, case_failed.stdout))

    done, empty = run("echo PASS; exit 1"), run("true")
    step("status", done.returncode == 1 and "| fail | PASS |" in done.stdout and empty.returncode == 1 and "| fail |" in empty.stdout and "Traceback" not in empty.stderr,
         (done.returncode, done.stdout, empty.returncode, empty.stdout, empty.stderr))
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(box.repository / "probe.py")], start_new_session=True)
    try:
        run("echo PASS")
        alive = sleeper.poll() is None
    finally:
        sleeper.kill()
    replay_probe.write_text(box.repository, "spawn.py", "import os, subprocess, sys\n"
                            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', os.path.abspath('spawn.py')], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                            "open(sys.argv[1], 'w').write(str(child.pid))\nprint('PASS')\n")
    box.git("add", "spawn.py")
    box.git("commit", "-q", "-m", "spawn")
    pid_file = box.work / "spawned.pid"
    box.python(RUNNER, "--fresh", "--base", "--ref", "HEAD", replay_probe.write_text(box.work, "spawn.md", GOAL + criterion(f"python3 spawn.py {pid_file}")), cwd=box.repository)
    pid = int(pid_file.read_text()) if pid_file.exists() else None
    try:
        os.kill(pid, 0) if pid else None
        copy_alive = bool(pid)
    except ProcessLookupError:
        copy_alive = False
    finally:
        os.kill(pid, 9) if pid and copy_alive else None
    step("stray-kept", alive and str(box.repository.resolve()).startswith(str(pathlib.Path(tempfile.gettempdir()).resolve())) and pid and not copy_alive,
         (alive, box.repository, pid, copy_alive))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
