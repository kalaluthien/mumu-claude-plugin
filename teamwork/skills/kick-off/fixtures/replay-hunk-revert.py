#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py `--hunks` on a temporary git repository whose change has two hunks. Print `ok <case>` or
`fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `one-needed`: a sole check that needs only the first hunk, beside a score, makes `--hunks` name the second hunk's file and line and exit 1;
- `both-needed`: a check that needs both hunks makes it name none and exit 0;
- `unseen`: a change to a Markdown document and to a JSON file's `version` line alone, which no check reads, makes `--hunks` name each as an unseen hunk,
  none unneeded, counts them in its summary line, and exits 0, while a JSON hunk that changes a line beside `version` too, which no check reads, is an unneeded hunk;
- `table-same`: the call without `--hunks` prints the criteria table alone, its five columns and no hunk line;
- `line-in-needed-hunk`: a later commit deletes a Python file the check needs gone, adds a Python template that does not
  parse, and adds to a Python file with a condition of its own one hunk holding a print the sole check needs, a one-line refusal it does not and an `if` line inside a
  string, and a text file whose
  `if` line, valid Python, the check needs only to exist, and `--hunks` against the commit before names the refusal's line as an unneeded
  condition, not the hunk, the old condition, the string's line, the text file's line or the template, and exits 1;
- `condition-needed`: a check that runs through that refusal makes it name none, two mutants made, the refusal's number and the script raising at its first line, not its test again, and exit 0;
- `mutant-survives`: a later commit adds to a Python file with a comparison and numbers of its own a line whose comparison and two numbers, one a float, set a bound, printed with a
  `True` flag, and an exit with 0 on the same line, and a runner under `fixtures/` with an unused number that tries only a value far above the bound makes `--hunks` name
  each number of the bound as a surviving mutant and the 0 as made 1, not the comparison, the flag, the old line or the runner's number, and exit 1;
- `mutant-killed`: a check that also tries a value just below the bound and needs the exit makes it name none, six mutants made, the script raising at its first line among them, the index of the
  argument among them, and exit 0;
- `first-break-stops`: of two checks, one that needs the first hunk, listed first, and one that counts its runs and prints an extra line when the second
  hunk is reverted, swept one revert at a time in hunk order, since parallel reverts end in any order and reorder the checks the next one tries,
  the second runs at the head and on the second revert only, and that revert counts as needed;
- `score-held-by-runner`: a task of one score, over a change to a Python file and the Python runner that replays it, to a text file and a new
  TypeScript runner that reads it, to a second text file, and adding a runner that fails and three Python files that pass but are no runner, a
  script, a helper under `fixtures/` and a `replay-` file in a `replay-` folder below it, makes `--hunks` hold the two passing runners, so it names the second
  text file's hunk, the failing runner's and each of the three files' as unneeded, not a failure at the head, makes three mutants that the runner kills,
  and exits 1.

- `stray-gone`: a check that starts, in a session of its own, a process that exits once `ps` has listed it, as a stray can end between the
  listing and its kill, makes `--hunks` name none and exit 0, not end by a traceback;
- `while-condition`: a change adding a `while` loop whose test no check reaches makes `--hunks` name that test as an unneeded condition, never
  negating it again as a comparison, and a check that runs through the loop makes it name none;
- `capped-live`: with three of the four live runs used, a live check watching both files, beside a plain check that needs the second, makes
  `--hunks` print that the first file was not swept by the live check, and not the second, which the plain check needs, name no hunk unneeded and exit 0;
- `live-pass-kept`: on a change to three files, a plain check of the second, tried first, and a live check of the first, a second sweep one revert at a
  time replays the revert of the second file, which the plain check fails, and of the third, which both pass with the live check run last, and
  runs again the revert of the first, which the live check fails, printing the same findings;
- `score-left`: a check covering the second file by `covers:` beside a score covering the first makes `--hunks` name the first file as left to the
  score and revert it not, while the third, which no criterion covers, is reverted; with a check that names no `covers:` it reverts the first too.
- `score-left-parts`: a score covering the first file by a section and a folder by its name and a trailing `/` leaves the first file and the folder's file to the score.
- `read-docs`: a change rewording three Markdown files, one a Python check reads, one that a second Python check reads through `cat`, and one that no check reads,
  makes `--hunks` name the third alone, as an unseen hunk, and exit 0, the first check running only at the head, under the trace and for the first file's revert.
- `read-forms`: a change rewording one Markdown file per way a Python check's child reads it, by `sh -c`, `env`, `xargs`, `find -exec`, `nice`, `timeout`,
  `time` and `os.system`, one read by `grep` in a check's own command beside a swept Python file, and adding one a check only lists, makes `--hunks` name none unneeded or unseen.
- `shell-only`: a change adding only a shell script, which no trace follows, makes `--hunks` revert it, name none unneeded and exit 0.
- `link-typed`: a change turning a text file into a link to another, beside a Python file, under a check that only asks whether it is a link, makes `--hunks`
  name none unneeded, since a revert that rewrites a link runs every check.
- `runner-reads`: a runner whose own process reads one file and whose first case reads a second, beside a runner of no cases, makes `--hunks` name none
  unneeded, run for the second file's revert the first case alone, and run both runners' rows at once at the head
  and under the trace.
- `mise-trust`: with `mise` installed, a repository whose `mise.toml` pins the toolchain, and a check that runs `mise` and needs the first file, makes `--hunks` name the second file's
  hunk as the one unneeded, not a failure at the head, with an existing `MISE_TRUSTED_CONFIG_PATHS` entry still set in the check, else it prints a `skip` line.

usage: replay-hunk-revert.py"""
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BODY = ("## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; before: nothing prints; after: it prints ok; meets: the caller's need.\n\n"
        "## Definition of done\n\n1. [check] **The probe prints ok when it runs**: `{command}` prints `ok`; on base nothing.\n")
LIB = str(pathlib.Path(__file__).resolve().parents[3] / "lib")
RUN_SECONDS = 600  # a `--hunks` call runs the checks once per revert


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    with replay_probe.scratch("hunk-revert-") as folder:
        return replay(folder)


def replay(folder):
    cases = replay_probe.Cases()
    sandbox = replay_probe.Sandbox(folder, commit=False)
    work, git = sandbox.repository, sandbox.git

    git("init", "-q", "-b", "main")
    (work / "a.txt").write_text("old\n")
    (work / "b.txt").write_text("one\nold\n")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("checkout", "-q", "-b", "change")
    (work / "a.txt").write_text("new\n")
    (work / "b.txt").write_text("one\nnew\n")
    git("commit", "-qam", "change")

    def call(command, *options, more=""):
        body = folder / "body.md"
        body.write_text(BODY.format(command=command) + more)
        done = sandbox.python(SCRIPT, *options, body, timeout=RUN_SECONDS)
        return done.returncode, done.stdout, done.stderr

    code, out, error = call("grep -q new a.txt && echo ok", "--hunks", "--ref", "main", more="2. [score] **The probe reads well**: sample: a.txt; rubric: yes 2, no 0.\n")
    cases.step("one-needed", code == 1 and "b.txt:2: unneeded hunk" in out and "a.txt" not in out.replace("hunks:", ""), (code, out, error))
    code, out, error = call("grep -q new a.txt && grep -q new b.txt && echo ok", "--hunks", "--ref", "main")
    cases.step("both-needed", code == 0 and "0 unneeded" in out and ": unneeded hunk" not in out, (code, out, error))
    code, out, error = call("grep -q new a.txt && echo ok")
    lines = out.splitlines()
    cases.step("table-same", code == 0 and lines[0].startswith("REPORTED: criteria at ") and lines[2] == "| # | criterion | result | output | sha-256 |"
         and lines[4].startswith("| 1 | The probe prints ok when it runs | pass | ok | ") and len(lines) == 5, (code, out, error))
    git("checkout", "-q", "-b", "docs")
    (work / "notes.md").write_text("# Notes\n\nOld words.\n")
    (work / "plugin.json").write_text('{\n  "name": "probe",\n  "version": "1.0.0"\n}\n')
    git("add", ".")
    git("commit", "-qm", "docs")
    (work / "notes.md").write_text("# Notes\n\nNew words.\n")
    (work / "plugin.json").write_text('{\n  "name": "probe",\n  "version": "1.0.1"\n}\n')
    git("commit", "-qam", "bump")
    code, out, error = call("grep -q new a.txt && echo ok", "--hunks", "--ref", "docs~1")
    unseen = (code, out)
    (work / "plugin.json").write_text('{\n  "name": "probe-two",\n  "version": "1.0.2"\n}\n')
    git("commit", "-qam", "rename")
    code, out, error = call("grep -q new a.txt && echo ok", "--hunks", "--ref", "docs~1")
    cases.step("unseen", unseen[0] == 0 and "notes.md:3: unseen hunk" in unseen[1] and "plugin.json:3: unseen hunk" in unseen[1] and "unneeded hunk" not in unseen[1]
               and ", 2 unseen" in unseen[1] and code == 1 and "plugin.json:2: unneeded hunk" in out, (unseen, code, out, error))
    git("checkout", "-q", "change")
    git("checkout", "-q", "-b", "lines")
    (work / "e.py").write_text("print('gone')\n")
    (work / "c.py").write_text("import sys\nif True: pass\nprint('old')\n")
    git("add", "e.py", "c.py")
    git("commit", "-qm", "kept")
    (work / "e.py").unlink()
    (work / "c.py").write_text("import sys\nif True: pass\nUSAGE = '''Run it.\nif the caller asks:\n'''\nif len(sys.argv) > 1: sys.exit('refused')\nprint('new')\n")
    (work / "d.txt").write_text("if ready: pass\n")
    (work / "g.py").write_text("def (:\nif ready: pass\n")
    git("add", "-A")
    git("commit", "-qm", "lines")
    code, out, error = call("python3 c.py | grep -q new && test -s d.txt && test -s g.py && test ! -e e.py && echo ok", "--hunks", "--each", "--ref", "lines~1")
    cases.step("line-in-needed-hunk", code == 1 and "c.py:6: unneeded condition" in out and "c.py:4" not in out and "c.py:2" not in out and "g.py" not in out and "unneeded hunk" not in out and "d.txt" not in out, (code, out, error))
    code, out, error = call("python3 c.py | grep -q new && test -s d.txt && test -s g.py && test ! -e e.py && python3 c.py x 2>&1 | grep -q refused && echo ok", "--hunks", "--each", "--ref", "lines~1")
    cases.step("condition-needed", code == 0 and "0 unneeded" in out and "1 conditions made False, 2 mutants made" in out, (code, out, error))
    git("checkout", "-q", "-b", "bound")
    (work / "h.py").write_text("import sys\nLIMIT = 7 if len(sys.argv) > 0 else 8\n")
    git("add", "h.py")
    git("commit", "-qm", "limit")
    (work / "h.py").write_text("import sys\nLIMIT = 7 if len(sys.argv) > 0 else 8\nprint('big' if int(sys.argv[1]) > 10 * 2.0 else 'small', flush=True); sys.exit(0)\n")
    (work / "fixtures").mkdir()
    (work / "fixtures" / "check-h.py").write_text("import subprocess, sys\nTRIES = 3\n"
                                                  "out = subprocess.run([sys.executable, 'h.py', sys.argv[1]], capture_output=True, text=True).stdout\n"
                                                  "sys.exit(0 if out == 'big\\n' else 1)\n")
    git("add", "h.py", "fixtures")
    git("commit", "-qm", "bound")
    code, out, error = call("python3 fixtures/check-h.py 30 && echo ok", "--hunks", "--each", "--ref", "bound~1")
    cases.step("mutant-survives", code == 1 and "h.py:3: surviving mutant: no criterion fails when the number `10` becomes `0`" in out
         and "the number `2.0` becomes `0`" in out and "h.py:3: surviving mutant: no criterion fails when the number `0` becomes `1`" in out
         and "comparison" not in out and "fixtures/" not in out and "h.py:2" not in out and "6 mutants made" in out, (code, out, error))
    code, out, error = call("python3 fixtures/check-h.py 30 && python3 h.py 15 > out.txt && grep -qx small out.txt && echo ok", "--hunks", "--each", "--ref", "bound~1")
    cases.step("mutant-killed", code == 0 and "0 unneeded" in out and "6 mutants made" in out, (code, out, error))
    git("checkout", "-q", "change")
    runs = folder / "runs"
    body = folder / "two.md"
    body.write_text(BODY.format(command="grep -q new a.txt && echo ok")
                    + f"2. [check] **The probe counts its runs**: `echo run >> {runs} && {{ grep -q new b.txt || echo old; }} && echo ok` prints `ok`; on base nothing.\n")
    done = sandbox.python(SCRIPT, "--hunks", "--jobs", "1", "--ref", "main", body, timeout=RUN_SECONDS)
    count = runs.read_text().count("run") if runs.exists() else 0
    cases.step("first-break-stops", done.returncode == 0 and "0 unneeded" in done.stdout and count == 2, (done.returncode, count, done.stdout, done.stderr))
    git("checkout", "-q", "main")
    (work / "p" / "fixtures").mkdir(parents=True)
    replay = "import pathlib, subprocess, sys\nout = subprocess.run([sys.executable, str(pathlib.Path(__file__).parents[1] / 'tool.py')], capture_output=True, text=True).stdout\nsys.exit(0 if out == '{}\\n' else 1)\n"
    (work / "p" / "tool.py").write_text("import sys\nprint('old')\n")
    (work / "p" / "fixtures" / "replay-tool.py").write_text(replay.format("old"))
    (work / "p" / "notes.txt").write_text("old\n")
    (work / "p" / "other.txt").write_text("old\n")
    git("add", "-A")
    git("commit", "-qm", "tool")
    git("checkout", "-q", "-b", "scored")
    (work / "p" / "tool.py").write_text("import sys\nprint('new' if len(sys.argv) > 0 else 'none')\n")
    (work / "p" / "fixtures" / "replay-tool.py").write_text(replay.format("new"))
    (work / "p" / "notes.txt").write_text("new\n")
    (work / "p" / "other.txt").write_text("new\n")
    (work / "p" / "fixtures" / "replay-notes.ts").write_text("import { readFileSync } from \"fs\";\nprocess.exit(readFileSync(new URL(\"../notes.txt\", import.meta.url), \"utf8\") === \"new\\n\" ? 0 : 1);\n")
    (work / "p" / "fixtures" / "replay-broken.py").write_text("import sys\nsys.exit(1)\n")
    (work / "p" / "fixtures" / "replay-deep").mkdir()
    for file in ("lib.py", "fixtures/helper.py", "fixtures/replay-deep/replay-deep.py"):
        (work / "p" / file).write_text("print('here')\n")
    git("add", "-A")
    git("commit", "-qm", "scored")
    body.write_text(BODY.split("1. [check]")[0] + "1. [score] **The probe reads well**: sample: p/tool.py; rubric: yes 2, no 0.\n")
    done = sandbox.python(SCRIPT, "--hunks", "--each", "--ref", "scored~1", body, timeout=RUN_SECONDS)
    cases.step("score-held-by-runner", done.returncode == 1 and "p/other.txt:1: unneeded hunk" in done.stdout and "p/fixtures/replay-broken.py:1: unneeded hunk" in done.stdout
         and all(f"p/{file}:1: unneeded hunk" in done.stdout for file in ("lib.py", "fixtures/helper.py", "fixtures/replay-deep/replay-deep.py"))
         and "p/tool.py" not in done.stdout and "notes" not in done.stdout and "fails at the head" not in done.stdout and "3 mutants made, 5 unneeded" in done.stdout, (done.returncode, done.stdout, done.stderr))
    mark = folder / "brief"
    mark.mkdir()
    git("checkout", "-q", "-b", "strays", "main")
    (work / "brief.py").write_text("import os, pathlib, sys, time\nmark = pathlib.Path(sys.argv[1])\n(mark / 'pid').write_text(str(os.getpid()))\n"
                                   "for _ in range(1200):\n    if (mark / 'listed').exists():\n        break\n    time.sleep(0.05)\n")
    (work / "start.py").write_text("import os, pathlib, subprocess, sys, time\nmark = pathlib.Path(sys.argv[1])\n(mark / 'pid').unlink(missing_ok=True)\n"
                                   "subprocess.Popen([sys.executable, os.path.abspath('brief.py'), str(mark)], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                                   "while not (mark / 'pid').exists():\n    time.sleep(0.01)\n")
    git("add", "-A")
    git("commit", "-qm", "strays")
    (work / "a.txt").write_text("new\n")
    git("commit", "-qam", "change")
    shim = sandbox.bin / "ps"  # lists a stray, then answers only once it has exited, as a stray that ends between the listing and its kill
    shim.write_text(f"#!/bin/sh\nlisted=$(/bin/ps \"$@\")\nif [ -f {mark}/pid ] && [ ! -f {mark}/listed ]; then\n  touch {mark}/listed\n"
                    f"  while kill -0 \"$(cat {mark}/pid)\" 2>/dev/null; do sleep 0.05; done\n  kill -0 \"$(cat {mark}/pid)\" 2>/dev/null || touch {mark}/gone\nfi\nprintf '%s\\n' \"$listed\"\n")
    shim.chmod(0o755)
    code, out, error = call(f"python3 start.py {mark} && grep -q new a.txt && echo ok", "--hunks", "--jobs", "1", "--ref", "strays~1")
    shim.unlink()
    cases.step("stray-gone", code == 0 and "0 unneeded" in out and (mark / "gone").exists() and "Traceback" not in error, (code, out, error))
    git("checkout", "-q", "-b", "loop", "main")
    (work / "w.py").write_text("import sys\nwhile len(sys.argv) > 9: sys.exit('many')\nprint('new')\n")
    git("add", "w.py")
    git("commit", "-qm", "loop")
    code, out, error = call("python3 w.py | grep -q new && echo ok", "--hunks", "--each", "--ref", "main")
    unreached = code == 1 and "w.py:2: unneeded condition" in out and "1 conditions made False, 2 mutants made" in out
    code, out, error = call("python3 w.py | grep -q new && python3 w.py 1 2 3 4 5 6 7 8 9 2>&1 | grep -q many && echo ok", "--hunks", "--each", "--ref", "main")
    cases.step("while-condition", unreached and "w.py:2: unneeded condition" not in out, (code, out, error))
    git("checkout", "-q", "change")
    claude = replay_probe.write_text(sandbox.bin, "claude", "#!/bin/sh\ncat a.txt\n")
    claude.chmod(0o755)
    counted = work / ".git" / "teamwork-live-runs"
    counted.write_text("one\ntwo\nthree\n")  # the head's live run is the last the default cap of four allows
    body = folder / "live.md"
    body.write_text(BODY.format(command="claude -p probe | grep -q new && echo ok").replace("on base nothing.", "watches: a.txt b.txt; on base nothing.")
                    + "2. [check] **The probe reads the second file**: `grep -q new b.txt && echo ok` prints `ok`; on base nothing.\n")
    done = sandbox.python(SCRIPT, "--hunks", "--ref", "main", body, timeout=RUN_SECONDS)
    claude.unlink()
    counted.unlink()
    cases.step("capped-live", done.returncode == 0 and "a.txt: not swept by 1" in done.stdout and "0 unneeded" in done.stdout and "b.txt" not in done.stdout,
               (done.returncode, done.stdout, done.stderr))
    git("checkout", "-q", "-b", "kept", "change")
    (work / "c.txt").write_text("new\n")
    git("add", "c.txt")
    git("commit", "-qm", "kept")
    claude = replay_probe.write_text(sandbox.bin, "claude", "#!/bin/sh\ncat a.txt\n")
    claude.chmod(0o755)
    body = folder / "kept.md"
    body.write_text(BODY.format(command="grep -q new b.txt && echo ok")
                    + "2. [check] **The probe reads the first file**: `claude -p probe | grep -q new && echo ok` prints `ok`; watches: a.txt b.txt; on base nothing.\n")
    swept = [sandbox.python(SCRIPT, "--hunks", "--jobs", "1", "--ref", "main", body, timeout=RUN_SECONDS) for _ in range(2)]
    claude.unlink()
    findings = [[line for line in done.stdout.splitlines() if line.startswith("hunks:") or ": unneeded" in line] for done in swept]
    cases.step("live-pass-kept", [done.returncode for done in swept] == [1, 1] and findings[0] == findings[1] == ["hunks: 3 reverted against main, 0 conditions made False, 0 mutants made, 1 unneeded",
               "c.txt:1: unneeded hunk: a hunk whose revert fails no criterion is unneeded, or its criterion is vacuous"]
               and "cached: 2 reverts and mutants replayed" in swept[1].stdout,
               "\n--\n".join(done.stdout + done.stderr for done in swept))
    body = folder / "left.md"
    for covers, more in (("`b.txt`", "`a.txt`"), ("", "`a.txt`")):
        body.write_text(BODY.format(command="grep -q new b.txt && echo ok").replace("on base nothing.", f"on base nothing{'; covers: ' + covers if covers else ''}.")
                        + f"2. [score] **The first file reads well**: sample: a.txt; rubric: yes 2, no 0; covers: {more}\n")
        swept.append(sandbox.python(SCRIPT, "--hunks", "--ref", "main", body, timeout=RUN_SECONDS))
    cases.step("score-left", "left to the judge's [score]: a.txt, c.txt" not in swept[2].stdout and "left to the judge's [score]: a.txt:" in swept[2].stdout
               and "hunks: 2 reverted" in swept[2].stdout and "a.txt:1: unneeded hunk" not in swept[2].stdout and "c.txt:1: unneeded hunk" in swept[2].stdout
               and "left to" not in swept[3].stdout and "a.txt:1: unneeded hunk" in swept[3].stdout, "\n--\n".join(done.stdout + done.stderr for done in swept[2:]))
    git("checkout", "-q", "-b", "parts", "kept")
    (work / "sub").mkdir()
    (work / "sub" / "d.txt").write_text("new\n")
    git("add", "sub")
    git("commit", "-qm", "parts")
    body.write_text(BODY.format(command="grep -q new b.txt && echo ok").replace("on base nothing.", "on base nothing; covers: `b.txt`.")
                    + "2. [score] **The other files read well**: sample: a.txt; rubric: yes 2, no 0; covers: `a.txt#intro`, `sub/`\n")
    parts = sandbox.python(SCRIPT, "--hunks", "--ref", "main", body, timeout=RUN_SECONDS)
    cases.step("score-left-parts", "left to the judge's [score]: a.txt, sub/d.txt:" in parts.stdout and "c.txt:1: unneeded hunk" in parts.stdout, parts.stdout + parts.stderr)
    git("checkout", "-q", "-b", "reads", "main")
    runs = folder / "runs.log"
    (work / "show.py").write_text(f"import pathlib\nwith open({str(runs)!r}, 'a') as out:\n    out.write('.')\n"
                                  "print('ok' if pathlib.Path('guide.md').read_text().splitlines()[2] == 'New guide.' else 'no')\n")
    (work / "lister.py").write_text("import subprocess\nprint('ok' if 'New other.' in subprocess.run(['cat', 'other.md'], capture_output=True, text=True).stdout else 'no')\n")
    for name in ("guide", "other", "notes"):
        (work / f"{name}.md").write_text(f"# {name}\n\nOld {name}.\n")
    git("add", ".")
    git("commit", "-qm", "docs")
    for name in ("guide", "other", "notes"):
        (work / f"{name}.md").write_text(f"# {name}\n\nNew {name}.\n")
    git("commit", "-qam", "reworded")
    body.write_text(BODY.format(command="python3 show.py") + "2. [check] **The lister prints ok**: `python3 lister.py` prints `ok`; on base nothing.\n")
    reads = sandbox.python(SCRIPT, "--hunks", "--ref", "reads~1", body, timeout=RUN_SECONDS)
    cases.step("read-docs", reads.returncode == 0 and "hunks: 3 reverted" in reads.stdout and "notes.md:3: unseen hunk" in reads.stdout
               and "guide.md" not in reads.stdout and "other.md" not in reads.stdout and runs.read_text() == "...", (runs.read_text(), reads.stdout + reads.stderr))
    git("checkout", "-q", "-b", "forms", "main")
    ways = {"sh": "['sh', '-c', 'cat sh.md']", "env": "['env', 'cat', 'env.md']", "xargs": "['xargs', 'cat']", "find": "['find', '.', '-name', 'find.md', '-exec', 'cat', '{}', ';']",
            "nice": "['nice', 'cat', 'nice.md']", "timeout": "['timeout', '60', 'cat', 'timeout.md']", "time": "['time', 'cat', 'time.md']"}
    (work / "form.py").write_text("import os, subprocess, sys\nway = sys.argv[1]\nWAYS = {" + ", ".join(f"{way!r}: {argv}" for way, argv in ways.items()) + "}\n"
                                  "if way == 'system':\n    sys.exit(os.system('cat system.md'))\n"
                                  "subprocess.run(WAYS[way], input=b'xargs.md' if way == 'xargs' else b'', stderr=subprocess.DEVNULL)\n")
    (work / "listing.py").write_text("import os\nprint('ok' if 'added.md' in os.listdir('.') else 'no')\n")
    names = [*ways, "system", "grep"]
    for name in names:
        (work / f"{name}.md").write_text(f"Old {name}.\n")
    git("add", ".")
    git("commit", "-qm", "forms")
    for name in names:
        (work / f"{name}.md").write_text(f"New {name}.\n")
    (work / "added.md").write_text("Added.\n")
    (work / "tool.py").write_text("import sys\n")
    git("add", ".")
    git("commit", "-qm", "reworded")
    body.write_text("## Definition of done\n\n" + "".join(f"{n}. [check] **The {way} way reads**: `python3 form.py {way}` prints `New {way}.`; on base nothing.\n"
                                                         for n, way in enumerate([*ways, "system"], 1))
                    + "9. [check] **The tool and grep read**: `python3 -c \"import tool\" && grep -q 'New grep.' grep.md && echo ok` prints `ok`; on base nothing.\n"
                    + "10. [check] **The listing holds**: `python3 listing.py` prints `ok`; on base nothing.\n")
    forms = sandbox.python(SCRIPT, "--hunks", "--ref", "forms~1", body, timeout=RUN_SECONDS)
    cases.step("read-forms", forms.returncode == 0 and "hunks: 11 reverted" in forms.stdout and "unneeded hunk" not in forms.stdout and "unseen hunk" not in forms.stdout, forms.stdout + forms.stderr)
    git("checkout", "-q", "-b", "shell", "main")
    (work / "run.sh").write_text("echo ok\n")
    git("add", ".")
    git("commit", "-qm", "shell")
    body.write_text(BODY.format(command="sh run.sh"))
    shell = sandbox.python(SCRIPT, "--hunks", "--ref", "main", body, timeout=RUN_SECONDS)
    cases.step("shell-only", shell.returncode == 0 and "hunks: 1 reverted" in shell.stdout and "unneeded" not in shell.stdout.replace("0 unneeded", ""), shell.stdout + shell.stderr)
    git("checkout", "-q", "-b", "linked", "main")
    (work / "current").write_text("v1\n")
    (work / "v2.txt").write_text("v2\n")
    git("add", ".")
    git("commit", "-qm", "unlinked")
    (work / "current").unlink()
    (work / "current").symlink_to("v2.txt")
    (work / "probe.py").write_text("import os\nprint('ok' if os.path.islink('current') else 'no')\n")
    git("add", "-A")
    git("commit", "-qm", "linked")
    body.write_text(BODY.format(command="python3 probe.py"))
    linked = sandbox.python(SCRIPT, "--hunks", "--ref", "linked~1", body, timeout=RUN_SECONDS)
    cases.step("link-typed", linked.returncode == 0 and "current" not in linked.stdout.replace("hunks:", ""), linked.stdout + linked.stderr)
    git("checkout", "-q", "-b", "runners", "main")
    log = folder / "runner.log"
    for name in ("own", "one"):
        (work / f"{name}.md").write_text(f"Old {name}.\n")
    git("add", ".")
    git("commit", "-qm", "runners")
    (work / "own.md").write_text("New own.\n")
    (work / "one.md").write_text("New one, longer.\n")
    (work / "fixtures").mkdir(exist_ok=True)
    # a stat, which no trace sees, tells a run beside the second file's revert, whose old text is shorter, without reading it
    head = (f"import os, pathlib, sys, time\nsys.path.insert(0, {LIB!r})\nimport replay_probe\nwanted = sys.argv[2::2]\n\n\n"
            "def note(name):\n    # the trace's sitecustomize names the case it runs, so a run tells the trace from a plain run\n"
            "    phase = 'trace' if hasattr(sys.modules.get('sitecustomize'), 'CASE') else 'plain'\n    start = time.time()\n    time.sleep(1)\n"
            f"    with open({str(log)!r}, 'a') as out:\n        out.write(f'{{name}} {{phase}} {{os.stat(\"one.md\").st_size}} {{start}} {{time.time()}}\\n')\n\n\n")
    (work / "fixtures" / "replay-reads.py").write_text(head + "if not wanted:\n    if pathlib.Path('own.md').read_text() != 'New own.\\n':\n        sys.exit('FAIL own')\n"
                                                       "    sys.exit(replay_probe.run_every(__file__, '--case', ['one', 'two']))\n"
                                                       "note(wanted[0])\nif wanted == ['one'] and pathlib.Path('one.md').read_text() != 'New one, longer.\\n':\n    sys.exit(1)\n")
    (work / "fixtures" / "replay-other.py").write_text(head + "note('other')\nprint('PASS')\n")
    git("add", ".")
    git("commit", "-qm", "read")
    log.write_text("")
    # a score alone, so the sweep holds the two runners as its rows
    body.write_text(BODY.split("1. [check]")[0] + "1. [score] **The notes read well**: sample: own.md; rubric: yes 2, no 0.\n")
    read = sandbox.python(SCRIPT, "--hunks", "--jobs", "1", "--ref", "runners~1", body, timeout=RUN_SECONDS)
    notes = [line.split() for line in log.read_text().splitlines()]
    reverted = [name for name, phase, size, _, _ in notes if phase == "plain" and size == "9"]

    def overlapped(phase):
        spans = [(name, float(start), float(end)) for name, at, _, start, end in notes if at == phase]
        return any(start < other_end and other_start < end for name, start, end in spans if name == "other"
                   for other, other_start, other_end in spans if other != "other")
    cases.step("runner-reads", read.returncode == 0 and "hunks: 4 reverted" in read.stdout and "unneeded hunk" not in read.stdout
               and reverted == ["one"] and overlapped("plain") and overlapped("trace"),
               (notes, read.stdout + read.stderr))
    if shutil.which("mise"):
        git("checkout", "-q", "-b", "pinned", "main")
        (work / "a.txt").write_text("old\n")
        (work / "b.txt").write_text("one\nold\n")
        (work / "mise.toml").write_text('[env]\nPROBE = "1"\n')
        git("add", "-A")
        git("commit", "-qm", "pin")
        (work / "a.txt").write_text("new\n")
        (work / "b.txt").write_text("one\nnew\n")
        git("commit", "-qam", "change")
        body = folder / "body.md"
        body.write_text(BODY.format(command=r"mise -C . env >/dev/null && case $MISE_TRUSTED_CONFIG_PATHS in kept:*) grep -q new a.txt && echo ok;; esac"))
        done = sandbox.python(SCRIPT, "--hunks", "--ref", "pinned~1", body, timeout=RUN_SECONDS, MISE_TRUSTED_CONFIG_PATHS="kept")
        cases.step("mise-trust", done.returncode == 1 and "b.txt:2: unneeded hunk" in done.stdout and "a.txt:1" not in done.stdout and "fails at the head" not in done.stdout,
                   (done.returncode, done.stdout, done.stderr))
    else:
        print("skip mise-trust: mise is not installed")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
