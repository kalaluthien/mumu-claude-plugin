#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask the teamwork scripts what sessions looked up most in December 2026, in a scratch repository, and print `ok <case>` or `fail <case>: <what it saw>` per step, then `PASS` or `FAIL`; exit 1 on any fail.

usage: replay-first-answer.py [--case <name>]   (no argument: every one in turn)
- verb-help: for every verb of every script, `<verb> --help` prints that verb's usage lines, each sentence that opens with it, and no other verb's usage or sentence; a call of it with an unknown flag prints the same
  on stderr, exit 2; `verdict` names its classes; `take-turn --help` prints the turn's; `--repository` before the verb changes nothing; `verdict`, `mend`, `edit` and `file` hold the lines on them that open otherwise; a small text shows each rule of `shell.about`; and without a verb the whole text comes
- next-call: `use-board.py read` of a change's url names `use-landing.py read <n>`, with `--repository` from another repository; a task's url is read from a folder of no repository and of another one, where a write names `--repository`;
  a decision whose `--answers` names no question lists the open ones, or says that there is none; and the text `run-criteria.py run` prints is posted with its line once, given again in part or with more words, bare, or beside another line, where `run-criteria.py` still finds the table"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
BOARD = SCRIPTS / "use-board.py"
CLASSES = ("code-fault", "failed-scenario", "not-run", "fixture-gap", "document", "form", "scope", "release", "other")
PANE = "w1:p1"


def usages(text):
    return re.findall(r"^usage: \S+ ([a-z][a-z-]*)\b.*$", text, re.M)


def flat(text):
    return " ".join(text.split())


def verb_help(sandbox, cases):
    wrong, seen = [], 0
    for script in sorted(SCRIPTS.glob("*.py")):
        whole = sandbox.python(script, "--help").stdout
        prose = flat(re.sub(r"^usage: .*$", "", whole.partition("\n\n")[2], flags=re.M))
        opened = {sentence: re.match(r"`([a-z-]+)[ `]", sentence) for sentence in re.split(r"(?<=\.) (?=[A-Z`])", prose)}  # by the verb each opens with
        for verb in dict.fromkeys(usages(whole)):
            seen += 1
            told, misread = sandbox.python(script, verb, "--help"), sandbox.python(script, verb, "--no-such-flag")
            led = [sandbox.python(script, *flag, verb, "--help") for flag in (("--repository", sandbox.repository), (f"--repository={sandbox.repository}",))] if "`--repository <folder>`" in whole else []
            lines = [line for line in whole.splitlines() if re.match(rf"usage: \S+ {verb}\b", line)]
            named = [sentence for sentence, by in opened.items() if by and by[1] == verb]
            others = [sentence for sentence, by in opened.items() if by and by[1] in usages(whole) and not re.search(rf"`{verb}[ `]", sentence)]
            wrong += [f"{script.name} {verb}: {what}" for what, right in {
                "its usage lines": [line for line in told.stdout.splitlines() if line.startswith("usage: ")] == lines,
                "a sentence that opens with it": all(sentence in flat(told.stdout) for sentence in named),
                "no sentence that opens with another": not any(sentence in flat(told.stdout) for sentence in others),
                "the same after --repository": all(one.stdout == told.stdout for one in led),
                "shorter than the whole": len(told.stdout) < len(whole),
                "the same on a misread call": misread.returncode == 2 and misread.stderr.partition("\n")[2] == told.stdout and misread.stderr.startswith(f"{script.name}"),
            }.items() if not right]
    cases.step("verb-help", seen > 40 and not wrong, f"{seen} verbs; {wrong}")
    verdict = sandbox.python(SCRIPTS / "use-landing.py", "verdict", "--help").stdout
    cases.step("verdict-classes", all(f"`{name}`" in verdict for name in CLASSES), verdict)
    turn = sandbox.run([SCRIPTS.parents[2] / "bin" / "take-turn", "--help"]).stdout
    missing = [f"{verb}: {text}" for script, verb, text in (("use-landing.py", "verdict", "`--text <k>`"), ("use-landing.py", "mend", "one that passed since"), ("use-board.py", "edit", "a plain words cap"),
                                                            ("use-board.py", "file", "a plain words cap")) if text not in flat(sandbox.python(SCRIPTS / script, verb, "--help").stdout)]
    cases.step("own-lines", not missing, missing)
    doc = ("Do it.\n\nusage: x.py\nusage: x.py add <name> [--size <n>]\nusage: x.py drop <name> [--now]\n\nIt keeps one list. `add` writes a line. The line stays. `--now` skips the wait, unlike `add`. "
           "A call with `x --size 3` is wide. `drop <name>` ends it. `<name>` is one word.")
    said = {verb: shell.about(doc, verb).split("\n\n", 2)[-1].splitlines() for verb in ("add", "drop")}
    wanted = {"add": ["It keeps one list.", "`add` writes a line.", "The line stays.", "A call with `x --size 3` is wide.", "`<name>` is one word."], "drop": ["It keeps one list.", "`--now` skips the wait, unlike `add`.", "`drop <name>` ends it.", "`<name>` is one word."]}
    cases.step("sentence-rules", said == wanted and shell.about(doc, None) == doc, said)
    cases.step("take-turn", set(usages(turn)) == {"turn"} and "take-turn <resource>" in turn, turn)


def next_call(sandbox, cases):
    def use(*argv, **options):
        done = sandbox.python(BOARD, *argv, pane=PANE, **options)
        return done.returncode, done.stdout.strip(), done.stderr.strip()
    (sandbox.repository / "x").mkdir()
    body = replay_probe.write_text(sandbox.work, "body.md", "Do it.\n")
    task = use("file", "--title", "Build the first part", "--body", body, "--scope", "x")[1].splitlines()[0]
    change = use("read", task.replace("refs/teamwork-blackboard/x/1", "refs/teamwork-changes/7"))
    cases.step("change-url", change[0] == 2 and "`use-landing.py read 7`" in change[2].splitlines()[0], change)
    outside, other = sandbox.work / "outside", sandbox.init(sandbox.work / "other")
    outside.mkdir()
    read = [use("read", task, cwd=folder) for folder in (outside, other)]
    write = use("hold", task, "--holders", "x-worker", cwd=other)
    far = use("read", task.replace("refs/teamwork-blackboard/x/1", "refs/teamwork-changes/7"), cwd=other)
    cases.step("change-elsewhere", far[0] == 2 and f"`use-landing.py read 7 --repository {sandbox.repository.resolve()}`" in far[2].splitlines()[0], far)
    cases.step("other-folder", all(code == 0 and out.startswith("#1 Build the first part") for code, out, _ in read) and write[0] == 2 and f"--repository {sandbox.repository.resolve()}" in write[2], f"{read}; {write}")
    decide = ("decide", task, "--decision", "the small one", "--answers", f"{task}#comment-9")
    none = use(*decide)
    asked = use("comment", task, "--blocked", "which parser?")[1].splitlines()[0]
    some = use(*decide)
    cases.step("answers", none[0] == some[0] == 2 and "no open question" in none[2] and asked in some[2] and "which parser?" in some[2] and use(*decide[:-1], asked)[0] == 0, f"{none}; {some}")
    table = replay_probe.write_text(sandbox.work, "table.md", "REPORTED: criteria at 0123456789\n\n| # | result |\n| 1 | pass |\n")
    posted = [use("comment", task, "--reported", *line, "--text", table) for line in (["criteria at 0123456"], [], ["criteria at 0123456789, all pass"], ["built, its table below"])]
    kept = [use("read", task, "--since", str(int(url.splitlines()[0].rsplit("-", 1)[-1]) - 1))[1] if not code else "" for code, url, _ in posted]
    kept = [text.split("\n--- ")[1] if "\n--- " in text else text for text in kept]
    cases.step("table", all(text.count("criteria at 0123456789") == 1 and text.count("REPORTED:") == 1 and "| 1 | pass |" in text for text in kept) and "REPORTED: criteria at 0123456789, all pass" in kept[2] and "REPORTED: built, its table below" in kept[3], f"{posted}; {kept}")
    later = use("file", "--title", "Build the second part", "--body", body, "--scope", "x")[1].splitlines()[0]
    rows = replay_probe.write_text(sandbox.work, "rows.md", "REPORTED: criteria at 0123456789\n\n| # | criterion | result | output | sha-256 |\n| --- | --- | --- | --- | --- |\n| 1 | An older one | pass | PASS | 0123 |\n")
    use("comment", later, "--reported", "built, its table below", "--text", rows)
    ran = sandbox.python(SCRIPTS / "run-criteria.py", "run", later, pane=PANE)
    cases.step("table-found", "dropped since the first table: 1" in ran.stdout, ran)


CASES = {"verb-help": verb_help, "next-call": next_call}


def main(args):
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    if len(args) != 2 or args[0] != "--case" or args[1] not in CASES:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args) if args[0] != "--case" else "--case: wants a name of " + ", ".join(CASES))
    cases = replay_probe.Cases()
    with replay_probe.scratch("first-answer-") as work:
        CASES[args[1]](replay_probe.Sandbox(work, [replay_probe.agent("x-manager", 1, "working")]), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
