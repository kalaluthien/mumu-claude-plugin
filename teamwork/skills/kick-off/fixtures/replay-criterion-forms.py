#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Read criteria the way a worker writes them with `run-criteria.py lint`, and run them with `run-criteria.py run` on a scratch git repository, and print
`ok <case>` or `fail <case>: <what it saw>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `piped-grep`: a program that runs the system piped into a quiet grep is refused in every spelling, while a grep of a file, one behind a stage that
  reads all its input and the later stages of a replayed live check are kept;
- `substitution`: a scenario whose test runs the system inside `$(...)`, one holding parentheses, or backticks is no text scan, while a grep of a
  single-quoted `'$(...)'`, which is literal text, is one;
- `program-path`: a program named by a project path, such as `tools/probe/test`, runs the system though its name is a reader's or a wrapper's, while a
  reader alone by a system path, such as `/usr/bin/grep`, behind `/usr/bin/env` or not, is a text scan;
- `live-forms`: a check that starts `claude -p` inside a substitution, after a quoted `)`, a nested substitution or an escaped quote there, or inside backticks, or behind `npx`, `sudo` or a brace group, with no replayable
  first stage, is named `live stage not replayable`;
- `many`: a body of six criteria is named `too many criteria`;
- `quoted-words`: a scenario that greps a single- or double-quoted `<div>`, runs inline code holding a quoted `...`, hands a script a quoted `...` word or a double-quoted `<div>` behind an escaped quote, or
  hands a prompt naming `claude -p` to a script, is no placeholder, elided command or live session;
- `unquoted-elision`: a `...` or `…` standing as a word outside quotes is an elided command, named once;
- `once`: a check with no `on base` value is named `not a scenario` alone, and one that quotes `PASS` on base too;
- `one-grammar`: a check that quotes the base after `prints`, or `on main`, is `not a scenario`;
- `early-write`: a body whose criterion name is one word prints the `write:` line `use-board.py edit` would refuse it by;
- `fenced-path`: a Goal whose only `Path:` line sits in a fence has no path;
- `empty`: a Definition of done with no criterion and no part is named `no criterion`;
- `one-reading`: a part named twice counts once, and the criteria of a body are its `[check]` and its `[score]`, never a `[check]` its
  summary names or a fence shows;
- `score-base`: a `[score]` that names the base with no number before the next `;` or names only a `baseline`, is named `no base measure`, and one whose base scores a number, after a
  file name's dot, written `Base` or in a code span that holds only the measure, is not, while digits in a command's code span measure nothing;
- `watched-before-prints`: the paths after `watches:` end where `prints` starts, written before it with no `;`, as they end at the clause's end after it, and a path named `prints.py` stays a path;
- `last-line`: a scenario that prints a case's `PASS` and then fails another case, exit 1, is a `fail` row and the run exits 1, while one that prints
  its cases' lines and then `PASS`, exit 0, is a `pass` row, while one whose `FAIL` line a later stage sorted before its `PASS`, one that prints a line after its `PASS`, and one that prints a
  `fail <case>` line before its `PASS`, each exit 0, are `fail` rows;
- `status`: a scenario that prints `PASS` alone but exits 1 is a `fail` row, and one that prints nothing and exits 0 is a `fail` row with no traceback;
- `unclear-line`: a scenario printing a line that opens `UNCLEAR:` is an `unclear` row at the head, the run exiting 0, on the base, and on a sample;
- `joined-errors`: a sample replaces a first stage that holds `2>&1 before the pipe`, or `2>/dev/null`, a live one too, while one holding `&`, `&&`, `||`, `>file`,
  another redirection, a compound command or no pipe is refused, as is a missing sample, each row naming its one reason, and a quoted `2>&1` hides nothing;
- `slot`: a scenario whose `slot:` command fails, or whose `slot:` names no command in a code span, is an `unclear` row and never runs, while one whose `slot:` command passes runs and passes.

usage: replay-criterion-forms.py"""
import pathlib
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

RUNNER = SKILL / "scripts" / "run-criteria.py"
GOAL = "A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: the probe run; meets: the owner\n\n## Definition of done\n\n"


def criterion(command, base="on base `FAIL`", name="The probe prints PASS when it runs"):
    span = f"`` {command} ``" if "`" in command else f"`{command}`"  # a backtick in the command needs a longer fence, as Markdown writes it
    return f"1. [check] **{name}**: {span} prints `PASS`; {base}; covers: `probe.py`.\n"


def main(args):
    if args:
        shell.refuse(__doc__, f"replay-criterion-forms.py: unexpected argument {args[0]}")
    with replay_probe.scratch("criterion-forms-") as work:
        return replay(replay_probe.Sandbox(work, commit=False))


def replay(box):
    cases = replay_probe.Cases()
    step = cases.step
    (box.repository / "probe.py").write_text("print('PASS')\n")
    box.git("add", ".")
    box.git("commit", "-q", "-m", "base")

    def lint(text):
        return box.python(RUNNER, "lint", replay_probe.write_text(box.work, "body.md", GOAL + text))

    def lines(done):
        return [line for line in done.stdout.splitlines() if line.startswith("1:")]

    run_forms = [lint(criterion(command)) for command in ('[ "$(python3 probe.py)" = PASS ] && echo PASS || echo FAIL',
                                                          "[ \"$(python3 probe.py '(x)')\" = PASS ] && echo PASS || echo FAIL",
                                                          '[ "`python3 probe.py`" = PASS ] && echo PASS || echo FAIL')]
    literal = lint(criterion("grep -q '$(python3 probe.py)' probe.py && echo PASS || echo FAIL"))
    step("substitution", all(done.returncode == 0 and not lines(done) for done in run_forms) and lines(literal) == ["1: text scan"],
         [done.stdout for done in run_forms + [literal]])

    named = [lint(criterion(f"{command} | grep -cx PASS && echo PASS || echo FAIL")) for command in ("tools/probe/test", "./probe/grep -q x", "tools/probe/timeout", "/srv/probe/test")]
    system = [lint(criterion(f"{command} -q PASS probe.py && echo PASS || echo FAIL")) for command in ("/usr/bin/grep", "/usr/bin/env /opt/homebrew/bin/rg", "/bin/cat")]
    step("program-path", all(done.returncode == 0 and not lines(done) for done in named) and all(lines(done) == ["1: text scan"] for done in system),
         [done.stdout for done in named + system])

    live = [lint(criterion(command)) for command in ("""echo "$(claude -p 'say hi')" | grep -c hi && python3 probe.py""", "echo `claude -p hi` | grep -c hi && python3 probe.py",
                                                     "npx claude -p hi | grep -c hi && python3 probe.py", "sudo claude -p hi | grep -c hi && python3 probe.py",
                                                     "{ claude -p hi; } | grep -c hi && python3 probe.py",
                                                     """echo "$(printf ')'; claude -p hi)" | grep -c hi && python3 probe.py""",
                                                     'echo "$(echo $(claude -p hi))" | grep -c hi && python3 probe.py',
                                                     'echo "$(printf \\"x\\"; claude -p hi)" | grep -c hi && python3 probe.py')]
    step("live-forms", all(lines(done) == ["1: live stage not replayable"] for done in live), [done.stdout for done in live])

    piped = [lint(criterion(f"{command} && echo PASS || echo FAIL")) for command in (
        'python3 probe.py | grep -qx PASS', 'python3 probe.py 2>&1 | grep -Eq PASS', 'python3 probe.py |& /usr/bin/grep --quiet PASS',
        'python3 probe.py | egrep --silent PASS', 'python3 probe.py | cat | grep -q PASS', 'python3 probe.py | grep PASS | grep -q S',
        '(cd . && python3 probe.py) | grep -q PASS', 'python3 probe.py | { grep -q PASS; }', 'if python3 probe.py | grep -q PASS; then true; fi',
        'python3 probe.py | { grep -q PASS || cat >/dev/null; }', 'python3 probe.py | { grep -q PASS && exit 0; cat >/dev/null; }',
        'python3 probe.py | { grep -q PASS; cat >/dev/null & }', 'python3 probe.py | { grep -q PASS; cat < probe.py; }',
        'python3 probe.py | grep --color=never -q PASS', 'python3 probe.py | grep -q PASS 2>/dev/null', 'echo Q0Q; python3 probe.py | grep -q PASS',
        'python3 probe.py | fgrep -q PASS', 'python3 probe.py | grep -c -q PASS', 'python3 probe.py | 2>/dev/null grep -q PASS',
        'python3 probe.py | grep -q PASS || cat probe.py', 'python3 probe.py | grep -q PASS | cat', '{ python3 probe.py | grep -q PASS; cat; }',
        'python3 probe.py | { grep -q PASS; cat probe.py; }', "python3 probe.py | grep -q '{'", "python3 probe.py | grep -q '('",
        "python3 probe.py --sep ';' | grep -q PASS", 'python3 probe.py | grep -e done -q', 'case a in a) python3 probe.py;; esac | grep -q PASS',
        'true; ! python3 probe.py | LC_ALL=C grep -i -e x -q')]
    kept = [lint(criterion(f"{command} && echo PASS || echo FAIL")) for command in (
        'python3 probe.py | tail -1 | grep -qx PASS', 'python3 probe.py | sort | grep -q PASS', 'python3 probe.py > out; grep -q PASS out',
        'python3 probe.py > out && cat out | grep -q PASS', 'echo "$(python3 probe.py)" | grep -q PASS', 'python3 probe.py | grep -c PASS',
        'python3 probe.py | grep -q -e PASS probe.py', 'python3 probe.py | grep -q -- PASS probe.py',
        'python3 probe.py # | grep -q PASS', 'python3 probe.py | wc -l | grep -q 1', 'python3 probe.py | (cat > out; grep -q PASS out)',
        'python3 probe.py | { x=$(cat); grep -q PASS <<<"$x"; }', 'python3 probe.py | (sort) | grep -q PASS', 'python3 probe.py | { tail -1; } | grep -q PASS',
        '(cd . && cat probe.py) | grep -q PASS; python3 probe.py', 'for a in b c; do echo $a; done | grep -q b; python3 probe.py',
        'python3 probe.py || grep -q PASS probe.py', "python3 probe.py '| grep -q x'", 'for word in a b; do echo $word; done | grep -q a; python3 probe.py')]
    step("piped-grep", all(lines(done) == ["1: early-exiting grep"] for done in piped) and all("> out && grep -q" in done.stdout for done in piped)
         and all(done.returncode == 0 and not lines(done) for done in kept),
         [done.stdout for done in piped + kept])

    session = lint(criterion("claude -p 'say hi' | grep -q hi && python3 probe.py").replace("on base `FAIL`;", "on base `FAIL`; watches: probe.py;"))
    later = lint(criterion("claude -p 'say hi' | python3 probe.py | grep -q hi").replace("on base `FAIL`;", "on base `FAIL`; watches: probe.py;"))
    step("piped-live", session.returncode == 0 and not lines(session) and lines(later) == ["1: early-exiting grep"], session.stdout)

    many = lint("".join(criterion("python3 probe.py", name=f"The probe prints PASS on run {n}").replace("1. ", f"{n}. ", 1) for n in range(1, 7)))
    step("many", "6 criteria of at most 5: too many criteria" in many.stdout, many.stdout)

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

    early = [lint(criterion("python3 probe.py", base=base).replace("prints `PASS`", "prints ok")) for base in ("on base prints ok", "on main nothing")]
    step("one-grammar", all(lines(done) == ["1: not a scenario"] for done in early), [done.stdout for done in early])

    done = lint(criterion("python3 probe.py", name="Probe"))
    step("early-write", done.returncode == 1 and any(line.startswith("write: ") for line in done.stdout.splitlines()), done.stdout)

    done = box.python(RUNNER, "lint", replay_probe.write_text(box.work, "fenced.md", GOAL.replace("Path: caller: the probe run; meets: the owner", "```\nPath: caller: the probe run; meets: the owner\n```") + criterion("python3 probe.py")))
    step("fenced-path", "goal: no path in the Goal" in done.stdout, done.stdout)

    done = lint("")
    step("empty", "body: no criterion" in done.stdout and done.returncode == 1, done.stdout)

    two = GOAL.replace("A summary.", "A summary of a [check] and a [score].") + criterion("python3 probe.py") + "```\n9. [check] **An example**: `true` prints `PASS`.\n```\n" + "2. [score] **The probe reads well**: sample: a run; rubric: yes 2, no 0; base scores 0; covers: `probe.py`.\n" \
        + "3. [task] #7 a child\n4. [task] #7 the same child\n"
    code = "import json, sys, model; body = open(sys.argv[1]).read(); print(json.dumps([model.parts(body), len(model.done_items(body)[0])]))"
    read = box.evaluate(code, replay_probe.write_text(box.work, "two.md", two))
    step("one-reading", read == [[7], 2], read)

    score = "1. [score] **The probe reads well to the owner**: sample: three probe runs; rubric: yes 2, no 0 for each clear line; {base}; covers: `probe.py`.\n"
    vague = [lint(score.format(base=base)) for base in ("better than the base", "better than the base; 3 runs", "baseline 3", "better than the base on `run-criteria.py --base 3`")]
    measured = [lint(score.format(base=base)) for base in ("base scores 2 of 6", "base: draw.tsx scores 0 of 6", "Base measured 3.67 of 6", "base scores `0 of 6`")]
    step("score-base", all(lines(done) == ["1: no base measure"] for done in vague) and not any(lines(done) for done in measured),
         [done.stdout for done in vague + measured])

    watched = box.evaluate("import json, sys, rules; print(json.dumps([rules.watched(detail) for detail in sys.argv[1:]]))",
                           "`claude -p hi | grep -c hi` watches: probe.py prints `PASS`; on base `FAIL`.",
                           "`claude -p hi | grep -c hi` prints `PASS`; on base `FAIL`; watches: probe.py notes.md.",
                           "`claude -p hi | grep -c hi` watches: prints.py probe.py prints `PASS`; on base `FAIL`.",
                           "`claude -p hi | grep -c hi` watches: probe.py prints.py prints `PASS`; on base `FAIL`.")
    step("watched-before-prints", watched == [["probe.py"], ["probe.py", "notes.md"], ["prints.py", "probe.py"], ["probe.py", "prints.py"]], watched)

    def run(command):
        path = replay_probe.write_text(box.work, "run.md", GOAL + criterion(command))
        return box.python(RUNNER, "run", path, cwd=box.repository)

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
    unclear = run("printf 'case a: PASS\\nUNCLEAR: no slot (held by someone)\\n'; exit 3")
    path = replay_probe.write_text(box.work, "unclear.md", GOAL + criterion("python3 probe.py | sed 's/PASS/UNCLEAR: held/'"))
    base = box.python(RUNNER, "base", "--ref", "HEAD", path, cwd=box.repository)
    held = box.python(RUNNER, "sample", f"1={replay_probe.write_text(box.work, 'held.txt', 'PASS\\n')}", path, cwd=box.repository)
    step("unclear-line", unclear.returncode == 0 and "| unclear |" in unclear.stdout and base.returncode == 0 and "| unclear |" in base.stdout
         and "| unclear |" in held.stdout, (unclear.returncode, unclear.stdout, base.stdout, held.stdout))

    def sampled(command, given="1", text="PASS\n"):
        path = replay_probe.write_text(box.work, "joined.md", GOAL + criterion(command) + criterion("true").replace("1. ", "2. ", 1))
        done = box.python(RUNNER, "sample", f"{given}={replay_probe.write_text(box.work, 'joined.txt', text)}", path, cwd=box.repository)
        return next(line for line in done.stdout.splitlines() if line.startswith("| 1 |")).split("** |")[-1]

    split = [sampled(f"false{form} tail -1") for form in (" 2>&1 |", " 2>&1|", " 2>/dev/null |", " '2>&1' |", " 2>&1 x 2>/dev/null |", "\t2>&1\t|", " 2>&1<probe.py |")] + [sampled("2>&1 false | tail -1")]
    wrong = sampled("echo PASS 2>&1 | tail -1", text="no\n")
    refused = {command: sampled(command) for command in ("false & true | tail -1", "false && true | tail -1", "false || true | tail -1", "false >file | tail -1",
                                                         "false 2>file | tail -1", "false 2>&1>file | tail -1", "false 2>&12 | tail -1", "false x2>&1 | tail -1", "false 2>/dev/nullx | tail -1",
                                                         "false 1>/dev/null | tail -1", "false >&2 | tail -1", "false 2>&2 | tail -1", "false 1>&1 | tail -1",
                                                         "false 2>&1 & true | tail -1", "false 2>&1; true | tail -1", "false 2>/dev/null&& true | tail -1", 'echo "$(true)" | tail -1', "echo `true` | tail -1", "if true | tail -1; then true; fi", "echo PASS 2>&1")}
    reasons = ["`&` in", "`&&` in", "`\\|\\|` in", *["`>` in"] * 10, "`&` in", "`;` in", "`&&` in", "`$(` in", "a backtick in" , "`if` opens a compound", "has no pipe"]
    missing = sampled("false & true | tail -1", given="2")
    live = box.evaluate("import json, sys, rules; print(json.dumps(rules.live_stage(sys.argv[1])))", "`claude -p hi 2>&1 | grep -c hi` prints `PASS`; on base `FAIL`; watches: probe.py")
    step("joined-errors", all("pass ok" in row for row in split) and "wrong pass" in wrong
         and all("| unclear | not run: " + reason in row or "not run: the check " + reason in row for row, reason in zip(refused.values(), reasons, strict=True))
         and "not run: no sample given" in missing and live == ["claude -p hi 2>&1", " grep -c hi"], (split, wrong, refused, missing, live))

    def gated(gate):
        path = replay_probe.write_text(box.work, "slot.md", GOAL + criterion("touch ran.txt; echo PASS").replace("; covers:", f"; slot: {gate}; covers:"))
        return box.python(RUNNER, "run", path, cwd=box.repository)

    outside, bare = gated("`echo held by someone; exit 1`"), gated("tablet")
    ran_outside = (box.repository / "ran.txt").exists()
    inside = gated("`true`")
    step("slot", outside.returncode == 0 and "| unclear |" in outside.stdout and "| unclear |" in bare.stdout and not ran_outside and "| pass |" in inside.stdout and (box.repository / "ran.txt").exists(),
         (outside.stdout, bare.stdout, ran_outside, inside.stdout))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
