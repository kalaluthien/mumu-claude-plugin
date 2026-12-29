#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that `use-board.py file` and `edit` refuse a body `run-criteria.py lint` refuses, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-body-gate.py

- `file <row>`, `edit <row>`: each row of BAD is refused with its message and changes nothing
- `warned`: a criterion with no `covers:` is stored with advice, one named by a label is refused
- `only-part`: filing the first part of a task with no criterion says that the task closes with its last part, a second part or a criterion does not
- `caps`: the help and a misread call state the caps the write refuses by
- `shared`: a refused filing and the lint print one fix from one copy of the rule
- `held <row>`: a body filed before a rule was can still be edited in another line
- `other`: a body with no Goal is filed, and an edit to a Goal with no path is refused
- `skipped-forms`: a heading, list form or open fence the grammar skips is refused by its line number, a fenced or indented example is not
- `opens a judge note <n>`, `mentions a judge note <n>`: a decision's text that opens a note is refused, one that mentions it is stored"""
import pathlib
import re
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
LIB = SKILL.parents[1] / "lib"
sys.path.insert(0, str(LIB))
import policy  # noqa: E402
import replay_probe  # noqa: E402

USE = SKILL / "scripts" / "use-board.py"
CHECKER = SKILL / "scripts" / "run-criteria.py"
GOOD = replay_probe.BODY
NAME = "The probe prints PASS when it runs"
UNCOVERED = GOOD.replace("; covers: `probe.py`", "")
PATHLESS = GOOD.replace("Path: caller: the probe run; meets: the owner\n\n", "")
BAD = (("criteria", GOOD + "".join(f"{n}. [check] **The probe prints PASS {n}**: `basename PASS` prints `PASS`; on base `FAIL`.\n" for n in range(2, 7)), "too many criteria"),
       ("label", GOOD.replace(NAME, "Four closed"), "at least 5 words"),
       ("goal", PATHLESS, "no path in the Goal"))


def main():
    replay_probe.no_words(__doc__)
    with replay_probe.scratch("body-gate-") as work:
        return replay(replay_probe.Sandbox(work, [replay_probe.agent("probe-worker", 1)]))


def replay(box):
    cases = replay_probe.Cases()
    step = cases.step

    def use(*argv, cwd=None, claude=None):
        return box.python(USE, *map(str, argv), cwd=cwd, claude=claude)

    def body(name, text):
        return replay_probe.write_text(box.work, f"{name}.md", text)

    def ref():
        return box.store("rev-parse", "refs/teamwork-blackboard").strip()

    def sha(number, cwd=None):
        return re.search(r"body sha: (\w+)", use("read", number, cwd=cwd).stdout).group(1)

    def number(url):
        return int(url.strip().rsplit("/", 1)[-1])

    def seed(name, text, cwd=None):
        """The number of a task written straight to the board, as a body filed before its rule was, which `file` would refuse."""
        code = "import board, sys; print(board.file('Probe a held body', open(sys.argv[1]).read()))"
        return box.evaluate(code, body(name, text), cwd=cwd)

    filed = use("file", "--title", "Probe the gate", "--body", body("good", GOOD))
    task = number(filed.stdout) if filed.returncode == 0 else None
    refusals = {}
    for row, bad, message in BAD:
        for verb in ("file", "edit"):
            before = ref()
            refusals[row, verb] = done = (use("file", "--title", "Probe the gate again", "--body", body(row, bad)) if verb == "file" else
                                          use("edit", task, "--body", body(row, bad), "--reason", f"adds a {row} defect", "--base", sha(task)))
            step(f"{verb} {row}", task and done.returncode == 2 and message in done.stderr and ref() == before,
                 f"filed: {filed.stderr}; exit {done.returncode}, board moved {ref() != before}, {done.stderr}")

    before = ref()
    long = use("file", "--title", "P" * (policy.TITLE_CHARS + 1), "--body", body("good", GOOD))
    caps = [f"at most {policy.TITLE_CHARS} characters", f"at most {policy.SENTENCE_WORDS} words and {policy.SENTENCE_BREAKS} `,`, `;` or `:`"]
    usages = [use("--help").stdout, use("file", "--title").stderr]
    step("caps", all(cap in usage for cap in caps for usage in usages) and long.returncode == 2 and ref() == before, [caps, usages[-1][-400:], long.returncode, long.stderr])

    advice = "posted, with advice to weigh"
    posted = use("file", "--title", "Probe an uncovered body", "--body", body("uncovered", UNCOVERED))
    child = use("file", "--title", "Probe an uncovered part", "--parent", task, "--body", body("uncovered-part", UNCOVERED))
    parent = use("file", "--title", "Probe a parent of parts", "--body", body("parent", "Probe it.\n")).stdout.strip().rsplit("/", 1)[-1]
    parts = [use("file", "--title", f"Probe part {name}", "--parent", parent, "--body", body("part", "Probe it.\n")) for name in ("one", "two")]
    closes = "closes by itself with its last part"
    step("only-part", all(done.returncode == 0 for done in parts) and f"#{parent} {closes}" in parts[0].stderr and [closes in done.stderr for done in (*parts, child)] == [True, False, False], [done.stderr for done in parts])
    edited = use("edit", task, "--body", body("uncovered", UNCOVERED), "--reason", "drops the covers clause", "--base", sha(task))
    before = ref()
    labelled = use("file", "--title", "Probe an uncovered label", "--body", body("uncovered-label", UNCOVERED.replace(NAME, "Four closed")))
    unsampled = UNCOVERED.replace("1. [check]", "1. [score]").replace("`basename PASS || echo FAIL` prints `PASS`; on base `FAIL`", "rubric: yes 2, no 0; base scores 0")
    lint_codes = [box.python(CHECKER, "lint", body(name, text)).returncode for name, text in (("lint-uncovered", UNCOVERED), ("lint-label", UNCOVERED.replace(NAME, "Four closed")), ("lint-unsampled", unsampled))]
    step("warned", posted.returncode == 0 and edited.returncode == 0 and all(advice in done.stderr and "no covers" in done.stderr for done in (posted, child, edited)) and not filed.stderr
         and "covers" not in use("read", task, "--body").stdout and labelled.returncode == 2 and ref() == before and lint_codes == [0, 1, 1],
         [(done.returncode, done.stderr) for done in (filed, posted, child, edited, labelled)] + [lint_codes])

    linted = box.python(CHECKER, "lint", body("lint", PATHLESS)).stdout
    fix = re.search(r"^- no path in the Goal: (.*)$", linted, re.M)
    copies = [path.name for path in (SKILL / "scripts").glob("*.py") if "PATH_LINE" in path.read_text() or "NOBODY" in path.read_text()]
    step("shared", fix and fix.group(1) in refusals["goal", "file"].stderr and not copies,
         f"the lint's fix {fix and fix.group(1)!r}, the refusal {refusals['goal', 'file'].stderr!r}, second copies in {copies}")

    for row, bad, _ in BAD:
        held = seed(f"held-{row}", bad)
        done = use("edit", held, "--body", body(f"reworded-{row}", bad.replace("A summary.", "A summary, reworded.")), "--reason", "rewords the summary", "--base", sha(held))
        step(f"held {row}", done.returncode == 0 and "reworded" in use("read", held, "--body").stdout, (done.returncode, done.stderr))

    no_goal = use("file", "--title", "Probe a root", "--body", body("root", "Root intent of the owner.\n\n## Definition of done\n\n" + replay_probe.CHECK))
    decided = use("decide", seed("decided", PATHLESS), "--decision", "the probe holds this.", "--holders", "probe-worker", claude=["--name", "probe-manager"])
    below = seed("old", GOOD)
    reworded = use("edit", below, "--body", body("old-pathless", PATHLESS), "--reason", "drops the path", "--base", sha(below))
    forms = (("indented", GOOD + "  2. [check] **The probe prints PASS twice**: `basename PASS` prints `PASS`; on base `FAIL`.\n", "indented criterion", "  2."),
             ("heading", GOOD + "\n## Notes\n\nA note.\n", "unknown heading", "## Notes"),
             ("rootless", "Root intent of the owner.\n\n## Criteria\n\n" + replay_probe.CHECK, "unknown heading", "## Criteria"),
             ("plus", GOOD + "+ [check] **The probe prints PASS twice**: `basename PASS` prints `PASS`; on base `FAIL`.\n", "unread list item", "+ [check]"),
             ("paren", GOOD + "2) [check] **The probe prints PASS twice**: `basename PASS` prints `PASS`; on base `FAIL`.\n", "unread list item", "2) [check]"),
             ("continued", GOOD + "   and the probe exits 0\n", "continuation line", "   and"),
             ("boxed-part", GOOD + "- [ ] [task] #1 a child\n", "malformed part", "- [ ] [task]"),
             ("untitled-part", GOOD + "2. [task] #1\n", "malformed part", "2. [task]"),
             ("indented-part", GOOD + "  2. [task] #1 a child\n", "indented criterion", "  2. [task]"),
             ("unclosed", GOOD + "\n```\n2. [check] **The probe prints PASS twice**: `basename PASS` prints `PASS`; on base `FAIL`.\n", "unclosed fence", "```"),
             ("boxed", GOOD + "  - [ ] [check] **The probe prints PASS twice**: `basename PASS` prints `PASS`; on base `FAIL`.\n", "indented criterion", "  - [ ]"))
    missed = []
    for name, text, defect, marker in forms:
        before = ref()
        done = use("file", "--title", "Probe a skipped form", "--body", body(f"form-{name}", text))
        linted = box.python(CHECKER, "lint", body(f"form-{name}", text))
        line = next(number for number, held in enumerate(text.splitlines(), 1) if held.startswith(marker))
        if not (done.returncode == 2 and f"line {line}: {defect}" in linted.stdout and f"line {line}: {defect}:" in done.stderr and ref() == before):
            missed.append((name, line, done.returncode, done.stderr, linted.stdout))
    shown = "```\nPASS\n```\n\n" + GOOD.replace("\n## Definition of done", "\n```\n1. [check] **An example**\n```\n\n  - [check] an indented example\n\n## Definition of done") + "\n```\nPASS\n```\n" \
        + "\n```\n## Example\n2. [task] #9999 an example part\n```\n\n~~~\n3. [task] #9998 another example\n~~~\n"
    examples = use("file", "--title", "Probe shown examples", "--body", body("form-examples", shown))
    if examples.returncode or "## Definition of done" not in shown:
        missed.append(("examples", examples.returncode, examples.stderr))
    step("skipped-forms", not missed, missed)
    step("other", no_goal.returncode == 0 and decided.returncode == 0 and reworded.returncode == 2 and "no path in the Goal" in reworded.stderr,
         [(done.returncode, done.stderr) for done in (no_goal, decided, reworded)])
    for case, texts, opens in (("opens a judge note", ("Judge note: check the empty body.", "Do it.\n\n## Judge note\n\nCheck the empty body.", "- **Judge-notes**: check the empty body.",
                                                       "Do it. The judge note (round 2): check the empty body.", "Judge note - check the empty body.", "## Judge note for round 2\nCheck it.", "Judge note (round 2) - watch.", "Judge note. Watch the base.",
                                                       "[Judge note] x", "`Judge note`: x", "<judge-note>x</judge-note>", "Do it\nJudge note for the judge\n- try x", "Do it\njudge note: try x", "1. _Judge note_ x", "Do it\n- judge note x", "Do it. Judge note\uff1ax", "judge note for the round\n- try x"), True),
                               ("mentions a judge note", ("Say it in the judge note, never here.", "Pass judge notes by `--judge-note <file>` of `decide`.", "A judge note holds at most 120 words.",
                                                          "Workers do not see the judge note: it is kept apart.", "The worker never reads the\njudge note\nof a round.", "As the worker, not the judge,\njudge notes stay unread.", "Judge noteworthy changes first."), False)):
        for n, text in enumerate(texts, 1):
            before = ref()
            done = use("decide", task, "--decision", "Ship the probe today.", "--text", body("note", text), claude=["--name", "probe-manager"])
            step(f"{case} {n}", done.returncode == 2 and "a sentence may mention" in done.stderr and ref() == before if opens else done.returncode == 0 and ref() != before,
                 f"exit {done.returncode}, board moved {ref() != before}, {done.stderr}")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
