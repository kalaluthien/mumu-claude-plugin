#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Read criteria with `run-criteria.py lint`, run them with `run` on a scratch repository, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-criterion-forms.py

- `piped-grep`: a run of the system piped into a quiet grep is refused; a grep of a file, behind a stage that reads all its input or after a live first stage, is not
- `substitution`: a test that runs the system inside `$(...)` or backticks is no text scan; a grep of a quoted `'$(...)'` is one
- `program-path`: a program by a project path runs the system whatever its name; a reader by a system path is a text scan
- `live-forms`: a `claude -p` inside a substitution or behind a wrapper is `live stage not replayable`
- `no-failure-path`: a command with no `FAIL` that passes a script an option, or a word beside one, that its text lacks, or any argument to a script with no `FAIL`, or pipes into another program, is posted by `file` and `edit` with advice showing `|| echo FAIL`; a `FAIL`
  branch, a script run bare, a missing script, a script holding `FAIL` and the words passed, and a criterion an edit left as it was are not
- `many`: six criteria are `too many criteria`
- `quoted-words`: a quoted `<div>`, `...` or `claude -p` is no placeholder, elided command or live session
- `unquoted-elision`: a `...` or `…` outside quotes is an elided command, named once
- `once`: a check with no `on base` value, or with `PASS` there, is named `not a scenario` alone
- `one-grammar`: so is one that quotes the base in another form
- `early-write`: a one-word criterion name prints the `write:` line `edit` would refuse it by
- `fenced-path`: a `Path:` line in a fence is no path
- `empty`: a Definition of done with no criterion and no part is `no criterion`
- `loose`: a `[check]` or `[score]` outside a Definition of done is named, with that section or without; one in a sentence, a quote or a fence is not
- `open-fence`: a fence never closed is named by the line that opens it
- `one-reading`: a part named twice counts once, and a `[check]` in the summary or a fence is no criterion
- `score-base`: a `[score]` whose base has no number is `no base measure`; digits in a command measure nothing
- `watched-before-prints`: the paths after `watches:` end where `prints` or the clause ends
- `last-line`: a `PASS` that is not the last line, or comes with a `FAIL` or `fail <case>` line, is a `fail` row
- `status`: `PASS` with exit 1, or no output, is a `fail` row
- `unclear-line`: a line that opens `UNCLEAR:` makes an `unclear` row at the head, on the base and on a sample
- `old-script-new-word`: a check that passes on the base since the script ignores a new word is told to match a line only the new code prints
- `joined-errors`: a sample replaces a first stage with `2>&1` or `2>/dev/null` before the pipe, and no compound or other redirection
- `slot`: a check whose `slot:` command fails, or names none, is `unclear` and never runs"""
import pathlib
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402

RUNNER = SKILL / "scripts" / "run-criteria.py"
GOAL = "A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: the probe run; meets: the owner\n\n## Definition of done\n\n"


def criterion(command, base="on base `FAIL`", name="The probe prints PASS when it runs"):
    span = f"`` {command} ``" if "`" in command else f"`{command}`"  # a backtick in the command needs a longer fence, as Markdown writes it
    return f"1. [check] **{name}**: {span} prints `PASS`; {base}; covers: `probe.py`.\n"


def main():
    replay_probe.no_words(__doc__)
    with replay_probe.scratch("criterion-forms-") as work:
        return replay(replay_probe.Sandbox(work, commit=False))


def replay(box):
    cases = replay_probe.Cases()
    step = cases.step
    (box.repository / "probe.py").write_text("print('PASS')\n")
    (box.repository / "modes.py").write_text("# usage: modes.py [--case known] [--case login] new-mode known,login\nprint('PASS' or 'FAIL')\n")
    (box.repository / "near.py").write_text("print('PASS' or 'FAILED')\n")
    (box.repository / "folder.py").mkdir()
    (box.work / "outside.py").write_text("print('PASS')\n")
    box.git("add", ".")
    box.git("commit", "-q", "-m", "base")

    def lint(text):
        return box.python(RUNNER, "lint", replay_probe.write_text(box.work, "body.md", GOAL + text))

    def lines(done, silent=", no failure path"):
        # most cases here write no `FAIL` branch and judge another defect, so `no-failure-path` alone reads that warning
        # and `replay-own-time.py --case criterion` alone judges the warning of a bare timeout, which some commands here hold as a wrapper
        told = [line.replace(", bare timeout", "") for line in done.stdout.splitlines() if line != "1: bare timeout"]
        return [line.replace(silent, "") for line in told if line.startswith("1:") and line != "1: no failure path" or not silent and line.startswith("1:")]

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
    quoted = lint(criterion("claude -p hi | grep -c hi").replace("on base `FAIL`;", "on base `FAIL`; watches: `probe.py`;"))
    step("live-forms", all(lines(done) == ["1: live stage not replayable"] for done in live + [quoted]) and "outside backticks" in quoted.stdout, [done.stdout for done in live + [quoted]])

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

    mute = [lint(criterion(command)) for command in ("python3 probe.py new-mode", "probe.py --case new | tail -1", "uv run --script probe.py --only new",
                                                     "python3 probe.py | grep -x PASS", "sh -c 'python3 probe.py new-mode && echo PASS'",
                                                     "python3 modes.py --case unknown", "python3 modes.py --quick | tail -1", "python3 modes.py | head -1",
                                                     "python3 modes.py --case=log", "python3 near.py new-mode", "python3 modes.py x | grep PASS", "pytest", "python3 probe.py | cut -d' ' -f1",
                                                     "python3 probe.py | tail -1 | cat", 'python3 "probe.py',
                                                     "python3 'modes.py' --case unknown", "python3 modes.py --case in", "python3 modes.py --case mode", "python3 modes.py --case k.own",
                                                     'sh -c "test -f probe.py"')]
    # these two are refused for another defect as well
    refused = [lint(criterion(command)) for command in ("LC_ALL=C grep -q x probe.py", "claude -p 'Read probe.py'")]
    heard = [lint(criterion(command)) for command in ("python3 probe.py new-mode | grep -x PASS || echo FAIL", "sh -c 'if python3 probe.py x; then echo PASS; else echo FAIL; fi'",
                                                      "python3 probe.py", "uv run --script probe.py 2>&1 | tail -1", "probe.py && python3 other.py", "sh -c 'python3 probe.py | tail -1'",
                                                      "python3 modes.py --case known 2>/dev/null | tail -1", "python3 modes.py --case=known 3 out/x.txt 'a b'", "python3 absent.py new-mode", "python3 modes.py unknown",
                                                      "LC_ALL=C timeout 60 python3 -u modes.py --case known", "python3 'modes.py' --case known | tail -n 1", "uv run --script modes.py --case known",
                                                      "bash modes.sh", "sh modes.sh", "zsh modes.sh", "node modes.js", "bun modes.js", "bash -c 'python3 probe.py'",
                                                      "python3 probe.py | tail -1 | cut -d' ' -f1", "python3 ../outside.py new-mode", "python3 folder.py new-mode",
                                                      "uv run --no-project --python 3.14 python modes.py --case known", "python3 -X dev -W error modes.py --case known", "timeout -s KILL 60 modes.py --case known",
                                                      "PYTHONPATH=a:b python3 modes.py --case known", 'sh -c "python3 probe.py"', "python3 modes.py --case known | tail -n1",
                                                      "sh -c 'python3 modes.py --case \"known\" | tail -1'", "python3 modes.py --case known,login")]
    (box.repository / "sub").mkdir()
    from_below, elsewhere = (box.python(RUNNER, "lint", replay_probe.write_text(box.work, "body.md", GOAL + criterion("python3 probe.py new-mode")), cwd=folder)
                             for folder in (box.repository / "sub", box.work))
    manager = {"claude": ["--name", "probe-manager"]}
    body = replay_probe.write_text(box.work, "mute.md", GOAL + criterion("python3 probe.py new-mode"))
    filed = box.python(replay_probe.PLUGIN / "skills" / "kick-off" / "scripts" / "use-board.py", "file", "--title", "Probe a mute check", "--body", body, **manager)
    number = filed.stdout.strip().rsplit("/", 1)[-1]

    def edited(text):
        sha = box.evaluate("import json, sys, board; print(json.dumps(board.body_sha(board.body(int(sys.argv[1])))))", number)
        return box.python(replay_probe.PLUGIN / "skills" / "kick-off" / "scripts" / "use-board.py", "edit", number, "--body", replay_probe.write_text(box.work, "next.md", text),
                          "--base", sha, "--reason", "the probe changed", **manager)

    kept_line = edited(GOAL.replace("Do it.", "Do it again.") + criterion("python3 probe.py new-mode"))
    changed = edited(GOAL.replace("Do it.", "Do it again.") + criterion("python3 probe.py other-mode"))
    step("no-failure-path", all(done.returncode == 0 and lines(done, "") == ["1: no failure path"] for done in mute) and all("no failure path" in done.stdout for done in refused) and all(done.returncode == 0 and not lines(done, "") for done in heard)
         and all(done.returncode == 0 and "no failure path" in done.stderr and "|| echo FAIL" in done.stderr for done in (filed, changed))
         and lines(from_below, "") == ["1: no failure path"] and elsewhere.returncode == 0 and not lines(elsewhere, "")
         and kept_line.returncode == 0 and "no failure path" not in kept_line.stderr,
         [done.stdout + done.stderr for done in mute + heard + [from_below, elsewhere, filed, kept_line, changed]])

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

    check = "[check] Both pages name it: `true` prints `PASS`.\n"
    loose = [box.python(RUNNER, "lint", replay_probe.write_text(box.work, "loose.md", text)) for text in (
        f"Name a thing.\n\n{check}", f"Name a thing.\n\n1. {check}", f"Name a thing.\n\n- [ ] {check.replace('check', 'score')}", *(f"Name a thing.\n\n{marker} {check}" for marker in ("1)", "*", "+")), GOAL.replace("Do it.", f"Do it.\n\n{check}") + criterion("python3 probe.py"))]
    plain = [box.python(RUNNER, "lint", replay_probe.write_text(box.work, "plain.md", text)) for text in (
        "Name a thing by a [check] here.\n", f"Name a thing.\n\n> {check}", f"Name a thing.\n\n```\n{check}```\n",
        *(GOAL.replace("Do it.", f"Do it.\n\n{outer}\n{inner}\n{check}{inner}\n{check}{outer}") + criterion("python3 probe.py") for outer, inner in (("````", "```"), ("~~~", "```"))))]
    step("loose", all("loose criterion: move it" in done.stdout and done.returncode == 1 for done in loose) and not any("loose" in done.stdout for done in plain), [done.stdout for done in loose + plain])

    done = lint(criterion("python3 probe.py") + "```\nan example\n")
    step("open-fence", f"line {(GOAL + criterion('x')).count(chr(10)) + 1}: unclosed fence" in done.stdout, done.stdout)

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

    word = replay_probe.write_text(box.work, "word.md", GOAL + criterion("python3 probe.py --new-word >/dev/null; echo PASS"))
    ignored = box.python(RUNNER, "base", "--ref", "HEAD", word, cwd=box.repository)
    step("old-script-new-word", ignored.returncode == 1 and "wrong base" in ignored.stdout and "match a line only the new code prints" in ignored.stdout, (ignored.returncode, ignored.stdout, ignored.stderr))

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
    sys.exit(main())
