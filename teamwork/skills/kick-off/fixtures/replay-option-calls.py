#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Call every teamwork script that takes words with `--help` and with an unknown `--x` at each word position of a valid call, on a throwaway git board in the fixtures' sandbox, with the fake herdr, and list each call not answered as AGENTS.md's Script form says.

usage: replay-option-calls.py [--named | --case named-failures] [root]

A help call is answered when the script exits 0, prints `usage:` on stdout and nothing on stderr; an unknown option when it exits 2, prints `usage:` on stderr and nothing on stdout; either leaves the folder, the git refs and worktrees, and the herdr call log as they were. Prints one `option <script>: <call> gave <answer>` line per call not answered, and a script that takes words but has no valid call in CALLS, then a summary line `<n> scripts, <n> calls, <n> not answered`, and exits 0 only when none failed. A refusal's first stderr line must name the unknown option, or the flag before it that the option left without a value; `run-criteria.py --jobs 0` and `--hunks --base`, and `--repository` with no folder and given twice, and each call a script reads itself must name there the argument that is wrong or missing; a `--from-json` input that cannot be used ends in one such line, exit 1; and `run-criteria.py --base`, alone or with `--jobs 2`, and `--from-json` on an empty history are not refused and end in no traceback. `--named` prints `ok named` when every call is answered. Each valid call of a script is also run outside any repository, and `route-event.py` on empty and garbled input: none may print a traceback, and one that fails without refusing the call, exit 2, says why in one stderr line; `--case named-failures` runs only these and prints `ok named-failures` when all hold."""
import concurrent.futures
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

PLUGIN = "teamwork"
UNKNOWN = ("--help", "--x")
# the valid calls of each script, each word either a file the sandbox holds (`body`, `diff`) or a name; an option goes in at every position
CALLS = {
    "hooks/list-task-board.py": [["project", "--width", "80"], ["--nodes", "body", "--json"]],
    "hooks/print-task-markdown.py": [["1"], ["--nodes", "body", "1"]],
    "skills/kick-off/scripts/add-worktree.py": [["name", "main", "branch"]],
    "skills/kick-off/scripts/answer-prompt.py": [["name", "1"]],
    "skills/kick-off/references/estimation/scripts/backtest-estimate.py": [["--from-json", "history"]],
    "skills/kick-off/scripts/check-criteria.py": [["--task", "1", "body"]],
    "skills/kick-off/scripts/close-session.py": [["name"]],
    "skills/kick-off/scripts/convert-records.py": [["--repository", "."]],
    "skills/kick-off/references/estimation/scripts/estimate-task-time.py": [["--from-json", "history", "--expect-restarts", "1", "--wait", "name=1", "--seed", "1", "url"]],
    "skills/kick-off/references/worker/scripts/list-additions.py": [["1"]],
    "skills/kick-off/references/estimation/scripts/list-session-restarts.py": [["name"]],
    "skills/kick-off/scripts/list-sessions.py": [["--me"]],
    "skills/kick-off/references/estimation/scripts/list-task-durations.py": [[]],
    "skills/kick-off/references/manager/scripts/print-scope-folder.py": [["name"], ["--me"]],
    "skills/kick-off/scripts/pick-verdict.py": [["--gaps", "document"], ["--since", "abc"]],
    "skills/kick-off/scripts/print-steering.py": [["key"]],
    "monitors/print-team-gaps.py": [["--polls", "1"]],
    "skills/kick-off/references/recall/scripts/recall-work.py": [["words", "--path", "file"]],
    "skills/kick-off/scripts/remove-worktree.py": [["name", "other"]],
    "skills/kick-off/references/adapters/session-herdr/scripts/rename-session.py": [["name"]],
    "skills/kick-off/scripts/run-criteria.py": [["--timeout", "5", "--base", "--ref", "main", "1"], ["--pass", "1=body", "1"]],
    "skills/kick-off/scripts/run-on-refs.py": [["true", "main", "main"]],
    "skills/kick-off/scripts/pick-check-strategy.py": [["--ref", "main"]],
    "skills/kick-off/scripts/start-session.py": [["name", ".", "worker name", "--model", "m", "--effort", "low", "--allow", "Bash", "--steer", "key"]],
    "skills/kick-off/references/judge/scripts/test-gap-features.py": [["table"]],
    "skills/kick-off/references/adapters/message-herdr/scripts/tell-session.py": [["name", "body"]],
    "skills/kick-off/scripts/use-board.py": [
        ["read", "1", "--as", "worker", "--full"], ["comment", "1", "--blocked", "which", "--text", "body", "--asks", "owner", "--option", "x", "--option", "y"],
        ["hold", "1", "--holders", "name"], ["depend", "1", "--depends", "2"], ["file", "--title", "Add thing", "--body", "body", "--scope", "", "--depends", "1", "--parent", "1"],
        ["edit", "1", "--body", "diff", "--reason", "x", "--base", "abc"], ["title", "1", "--title", "Add thing"], ["resolve", "1", "--summary", "done", "--text", "body", "--not-planned"],
        ["reopen", "1"], ["decide", "1", "--decision", "ship it", "--text", "body", "--by", "owner", "--owner-said", "said", "--judge-note", "body", "--supersedes", "url", "--answers", "url", "--holders", "name",
                          "--live-runs", "1"]],
    "skills/kick-off/references/adapters/landing-git/scripts/use-landing.py": [["change", "branch", "Add thing", "body", "main"], ["merge", "1", "abc"], ["abandon", "1", "reason"]],
}


def scripts_of(root):
    """The scripts of the plugin that Claude Code or a session runs: those of hooks/, monitors/, each skill's scripts/ and each scripts/ under its references/,
    leaving out a skill that keeps its own replay of these calls, since that skill must change without an edit here."""
    replayed = {path.parent.parent.name for path in (root / PLUGIN).glob(f"skills/*/fixtures/{pathlib.Path(__file__).name}")} - {HERE.parent.name}
    found = []
    for pattern in ("hooks/*.py", "monitors/*.py", "skills/*/scripts/*.py", "skills/*/references/**/scripts/*.py"):
        found += sorted(name for name in (path.relative_to(root / PLUGIN).as_posix() for path in (root / PLUGIN).glob(pattern))
                        if name.split("/")[:2] not in [["skills", skill] for skill in replayed])
    return found


def takes_words(path):
    """Whether a usage line of the script's docstring names anything after the script's name."""
    text = pathlib.Path(path).read_text()
    docstring = re.match(r'(?:#!.*\n)?"""(.*?)"""', text, re.S)
    name = re.escape(pathlib.Path(path).name)
    return bool(docstring and re.search(rf"^(?:usage:[ \t]*(?:python3?[ \t]+)?)?[ \t]*(?:\S*/)?{name}[ \t]+\S", docstring.group(1), re.M))


def build_sandbox(root, work):
    """The sandbox of WORK, whose repository holds the files the calls name and a board holding task 1."""
    sandbox = replay_probe.Sandbox(work)
    for name, text in (("body", "A body.\n"), ("diff", "--- a\n+++ b\n@@ -1 +1 @@\n-A\n+B\n"), ("file", "x\n"), ("history", "{}\n"), ("empty", '{"history": [], "tasks": []}\n'), ("list", "[1]\n"), ("columns", "x\ny\n"), ("nothing", ""), ("nobody", "[]\n"), ("repos", '{"o/r": []}\n')):
        replay_probe.write_text(sandbox.repository, name, text)
    seeded = sandbox.python(root / PLUGIN / "skills/kick-off/scripts/use-board.py", "file", "--title", "Seed the board", "--body", "body", timeout=30)
    if seeded.returncode:
        sys.exit(f"replay-option-calls: the throwaway board did not start: {seeded.stderr.strip()}")
    return sandbox


def snapshot(sandbox):
    """What a call could change: files, the herdr call log among them, and the git files that hold refs and worktrees, read without starting git."""
    work, git = sandbox.work, sandbox.repository / ".git"
    kept = [git / "HEAD", git / "packed-refs", *git.glob("refs/**/*"), *git.glob("worktrees/**/*")]
    files = [path for path in work.rglob("*") if ".git" not in path.relative_to(work).parts[:2]] + kept
    return sorted((str(path.relative_to(work)), path.stat().st_size, path.stat().st_mtime_ns) for path in files if path.is_file())


def calls_with_option(words):
    """Each call that puts an unknown option into WORDS before a word or after the last, so it stands where each word would be read."""
    for position in range(len(words) + 1):
        for option in UNKNOWN:
            yield words[:position] + [option] + words[position:]


def wrong_answer(call, answered):
    """Whether ANSWERED is not the answer to CALL: a help call's usage on stdout and exit 0, else a refusal's on stderr and exit 2."""
    if "--help" in call:
        return answered.returncode != 0 or answered.stderr or "usage:" not in answered.stdout
    if answered.returncode != 2 or answered.stdout or "usage:" not in answered.stderr:
        return True
    first = answered.stderr.splitlines()[0]
    at = call.index("--x")
    return not any(word in first for word in ["--x", *[word for word in call[:at][-1:] if word.startswith("--")]])


K, ADAPTERS, ESTIMATION = "skills/kick-off/scripts/", "skills/kick-off/references/adapters/", "skills/kick-off/references/estimation/scripts/"
LANDING, TELL = ADAPTERS + "landing-git/scripts/use-landing.py", ADAPTERS + "message-herdr/scripts/tell-session.py"
GAPS, SCOPE = "skills/kick-off/references/judge/scripts/test-gap-features.py", "skills/kick-off/references/manager/scripts/print-scope-folder.py"
# a refused call and what its first stderr line must hold after the script's name
NAMED = ((K + "run-criteria.py", ["--jobs", "0", "--hunks", "body"], "--jobs 0"),
         (K + "run-criteria.py", ["--hunks", "--base", "body"], "--base"),
         (K + "run-criteria.py", ["--since", "abc", "--base", "body"], "--base"),
         (K + "run-criteria.py", ["--each", "--ref", "nosuch", "body"], "--each"),
         (K + "run-criteria.py", ["--pass", "1=body", "--hunks", "body"], "--hunks"),
         (K + "run-criteria.py", ["--jobs", "2", "--base", "body"], "--jobs"),
         (K + "run-criteria.py", ["--ref", "main", "body"], "--ref"),
         (K + "use-board.py", ["read", "1", "--repository"], "--repository: names no folder"),
         (K + "use-board.py", ["--repository", ".", "--repository", ".", "read", "1"], "--repository: given twice"),
         ("hooks/list-task-board.py", [], "missing <project>"),
         ("hooks/list-task-board.py", ["a", "b"], "unexpected argument b"),
         ("hooks/list-task-board.py", ["a", "--width", "abc"], "--width abc: wants a number"),
         ("hooks/list-task-board.py", ["a", "--width"], "--width: wants a number"),
         ("hooks/list-task-board.py", ["a", "--width", ""], "--width '': wants a number"),
         ("hooks/list-task-board.py", ["--nodes"], "--nodes: missing its file"),
         ("hooks/print-task-markdown.py", ["1", "--x"], "unknown option --x"),
         ("hooks/print-task-markdown.py", [], "missing <number>"),
         ("hooks/print-task-markdown.py", ["1x"], "<number> 1x: is no number"),
         ("hooks/print-task-markdown.py", ["--nodes", "body"], "--nodes: takes <file> <number>"),
         ("hooks/wait-team-change.py", ["x"], "unexpected argument x"),
         ("monitors/print-team-gaps.py", ["x"], "unexpected argument x"),
         ("monitors/print-team-gaps.py", ["--polls"], "--polls: wants a number"),
         ("monitors/print-team-gaps.py", ["--polls", ""], "--polls '': wants a number"),
         ("monitors/print-team-gaps.py", ["--polls", "-1"], "--polls -1: wants a number"),
         ("monitors/print-team-gaps.py", ["x", "--polls"], "unexpected argument x"),
         ("monitors/print-team-gaps.py", ["--polls", "1", "--polls"], "--polls: out of place"),
         ("monitors/print-team-gaps.py", ["--polls", "0"], "print-team-gaps.py: --polls 0: wants a number"),
         ("monitors/print-team-gaps.py", ["--polls", "1", "y"], "unexpected argument y"),
         (LANDING, ["find", "--x"], "unknown option --x"),
         (LANDING, [], "missing <operation>"),
         (LANDING, ["frob"], "unknown operation frob"),
         (LANDING, ["merge", "1"], "merge: missing <sha>"),
         (LANDING, ["change", "a", "b"], "change: missing <body-file>"),
         (LANDING, ["change", "a", "b", "c", "d", "e"], "change: unexpected argument e"),
         (LANDING, ["abandon", "1", "why", "more"], "abandon: unexpected argument more"),
         (LANDING, ["find", "1", "1x"], "find: <task> 1x: is no task number"),
         (ADAPTERS + "message-claude/scripts/print-remote-control.py", ["x"], "unexpected argument x"),
         (TELL, ["x"], "missing <text-file>"),
         (TELL, ["probe-codex", "nonexist"], "<text-file> nonexist: cannot read it"),
         (TELL, ["probe-codex", "line one\nline two"], "line one\\nline two: cannot read it"),
         (ADAPTERS + "session-herdr/scripts/rename-session.py", [], "missing <name>"),
         (ESTIMATION + "estimate-task-time.py", ["--seed", "1"], "missing <url> or --from-json"),
         (ESTIMATION + "estimate-task-time.py", ["1x"], "<url> 1x"),
         (ESTIMATION + "backtest-estimate.py", ["--from-json", "body"], "cannot read body as JSON"),
         (ESTIMATION + "list-task-durations.py", ["--repository", ".", "x"], "unexpected argument x"),
         (GAPS, ["a", "b"], "unexpected argument b"),
         (GAPS, ["nonexist"], "<table.tsv> nonexist: cannot read it: FileNotFoundError"),
         (GAPS, ["calm"], "<table.tsv> calm: needs both"),
         (SCOPE, [], "missing <manager-name>"),
         (SCOPE, ["--me", "x"], "unexpected argument x"),
         (SCOPE, ["x"], "x: is no manager name"),
         (SCOPE, ["--me"], "--me: this session has no manager name"),
         ("skills/kick-off/references/worker/scripts/list-additions.py", [], "missing <task>"),
         (K + "add-worktree.py", ["--repository", ".", "name"], "missing <base>"),
         (K + "answer-prompt.py", ["name"], "missing <choice>"),
         (K + "check-criteria.py", ["--task", "1"], "--task: takes <task> <body-file>"),
         (K + "check-criteria.py", ["a", "b"], "unexpected argument b"),
         (K + "close-session.py", ["--repository", "."], "missing <name>"),
         (K + "convert-records.py", ["x"], "unexpected argument x"),
         (K + "list-sessions.py", ["--me", "x"], "unexpected argument x"),
         (K + "list-sessions.py", ["x"], "unexpected argument x"),
         (K + "pick-check-strategy.py", ["--ref"], "--ref : wants a base"),
         (K + "pick-check-strategy.py", ["-y"], "unknown option -y"),
         (K + "pick-verdict.py", [], "missing --gaps or --since"),
         (K + "pick-verdict.py", ["--gaps", "document", "bogus"], "--gaps: unknown class bogus"),
         (K + "pick-verdict.py", ["nonsense"], "unexpected argument nonsense"),
         (K + "pick-verdict.py", ["--change", "x"], "--change x: wants a change number"),
         (K + "pick-verdict.py", ["--gaps", "--change", "1"], "--change: wants the judged <head>"),
         (K + "pick-verdict.py", ["--since"], "--since : wants a sha"),
         (K + "pick-verdict.py", ["--since", "abc", "more"], "unexpected argument more"),
         (K + "pick-verdict.py", ["--since", "abc", "--ref"], "--ref : wants a ref"),
         (K + "pick-verdict.py", ["--since", "abc", "--ref", "main", "more"], "unexpected argument more"),
         (K + "print-steering.py", ["a", "-y"], "unknown option -y"),
         (K + "raise-task-pane.py", ["x"], "unexpected argument x"),
         (K + "remove-worktree.py", [], "missing <name>"),
         (K + "remove-worktree.py", ["a", "-y"], "unknown option -y"),
         (K + "run-on-refs.py", ["true", "main"], "missing <ref>"),
         (K + "run-on-refs.py", ["true", "main", "main", "--y"], "unknown option --y"),
         (K + "start-session.py", ["x-manager", ".", "hi", "--model", "sonnet", "--effort", "high", "--allow", "Nope"], "--allow Nope"),
         ("skills/kick-off/fixtures/replay-body-gate.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-branch-owner.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-case-selection.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-criteria-cache.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-gap-features.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-heartbeat-lines.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-hunk-revert.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-hunk-speed.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-protocol-rows.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-remove-from-inside.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-start-channel.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-write-gate.py", ["x", "y", "z"], "unexpected argument"),
         ("hooks/fixtures/replay-hook-guards.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-option-calls.py", ["a", "b"], "unexpected argument b"),
         ("hooks/print-task-markdown.py", ["-1"], "unknown option -1"),
         (K + "check-criteria.py", ["-", "x"], "unexpected argument x"),
         (K + "list-sessions.py", ["--men"], "unknown option --men"),
         (K + "pick-check-strategy.py", ["--ref", "-x"], "--ref -x: wants a base"),
         (K + "pick-verdict.py", ["--gapsx"], "--gapsx"),
         (K + "pick-verdict.py", ["--since", "-x"], "--since -x: wants a sha"),
         (K + "pick-verdict.py", ["--since", "abc", "--ref", "-x"], "--ref -x: wants a ref"),
         (GAPS, ["binary"], "cannot read it: UnicodeDecodeError"),
         (GAPS, ["columns"], "cannot read it: KeyError"),
         (GAPS, ["nothing"], "cannot read it: IndexError"),
         (K + "check-criteria.py", ["--title"], "--title: wants its text"),
         (K + "check-criteria.py", ["--reason"], "--reason: wants its text"),
         (K + "check-criteria.py", ["--title", "a", "b"], "unexpected argument b"),
         ("monitors/fixtures/replay-heartbeat-failures.py", ["x"], "unexpected argument x"),
         ("skills/kick-off/fixtures/replay-job-slots.py", ["--x"], "unknown option --x"),
         ("skills/kick-off/fixtures/replay-job-slots.py", ["--case"], "--case: wants its name"),
         ("skills/kick-off/fixtures/replay-job-slots.py", ["--case", "a", "x", "y"], "unexpected argument x"),
         (K + "check-criteria.py", ["a", "--title"], "check-criteria.py: --title: out of place"),
         (K + "pick-verdict.py", ["--ref", "main", "--since", "abc"], "--ref: out of place"),
         (K + "pick-verdict.py", ["x", "--since", "abc"], "unexpected argument x"),
         (K + "pick-verdict.py", ["--gaps", "code-fault", "--ref", "main"], "--ref: out of place"),
         (K + "pick-verdict.py", ["--gaps", ""], "--gaps: unknown class ''"),
         (K + "pick-check-strategy.py", ["a.py", "--ref", "main"], "--ref: out of place"),
         (K + "list-sessions.py", ["x", "--me"], "unexpected argument x"),
         (K + "list-sessions.py", ["--me", "--me"], "--me: out of place"),
         (SCOPE, [""], "<manager-name> '': is no manager name"),
         (GAPS, [""], "<table.tsv> '': cannot read it"),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", ""], "--from-json '': names no file"),
         ("skills/kick-off/fixtures/replay-local-task.py", ["--case"], "--case: wants a name"),
         ("skills/kick-off/fixtures/replay-local-task.py", ["--case", "whole", "y"], "unexpected argument y"),
         ("skills/kick-off/fixtures/replay-local-landing.py", ["x"], "unexpected argument x"),
         ("skills/kick-off/fixtures/replay-landing-scenario.py", ["--verbose", "y"], "unexpected argument y"))
# run-criteria.py refuses each option its mode never reads, one call per refused cell of its mode table, the option named first on stderr
RUN_MODES = {"--pass": ["--pass", "1=body"], "--base": ["--base"], "--since": ["--since", "abc"], "a run at the head": []}
RUN_REFUSED = {"--pass": ["--base", "--hunks", "--each", "--jobs", "--ref", "--since", "--fresh"], "--base": ["--hunks", "--since", "--each", "--jobs"],
               "--since": ["--each", "--jobs", "--ref", "--fresh"], "a run at the head": ["--each", "--jobs", "--ref"]}
RUN_VALUES = {"--jobs": ["2"], "--ref": ["main"], "--since": ["abc"]}
NAMED += tuple((K + "run-criteria.py", [*RUN_MODES[mode], option, *RUN_VALUES.get(option, []), "body"], f"{option}: {mode} never reads it")
               for mode, options in RUN_REFUSED.items() for option in options if not (mode == "--base" and option == "--hunks"))
# a call whose input cannot be used ends in one line naming it, exit 1
ENDED = ((ESTIMATION + "backtest-estimate.py", ["--from-json", "nonexist"], "backtest-estimate.py: cannot read nonexist"),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", "body"], "cannot read body"),
         (ESTIMATION + "backtest-estimate.py", ["--from-json", ""], "cannot read ''"),
         (ESTIMATION + "backtest-estimate.py", ["--from-json", "list"], "--from-json: the file holds no object"),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", "nonexist"], "--from-json: cannot read nonexist"),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", "history", "1"], "--from-json: history holds no object"),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", "list"], "--from-json: list holds no object"))
# a call that is read and what it prints
READ = ((ESTIMATION + "backtest-estimate.py", [], "too few closed tasks"),
        (ESTIMATION + "backtest-estimate.py", ["--from-json", "nobody"], "too few closed tasks"),
        (ESTIMATION + "backtest-estimate.py", ["--from-json", "history"], "too few closed tasks"),
        (ESTIMATION + "backtest-estimate.py", ["--from-json", "repos"], "o/r\ttoo few closed tasks"))
# a start, the model and effort it is asked for, and those it launches; only a manager asked for others is told so
STARTS = (("a-manager", "hi", "sonnet", "low", "opus", "low"), ("b-manager", "hi", "opus", "high", "opus", "low"), ("c-manager", "hi", "opus", "low", "opus", "low"),
          ("d-worker", "worker d-worker manager a-manager https://example.com/1", "sonnet", "high", "sonnet", "high"))
# calls near a refused one that are read
TAKEN = ((K + "run-criteria.py", ["--base", "body"]), (K + "run-criteria.py", ["--ref", "main", "--base", "body"]),
         # a cell each mode reads, beside the refused ones, so a refusal grown too wide fails
         (K + "run-criteria.py", ["--since", "abc", "--timeout", "5", "--run-timeout", "50", "body"]), (K + "run-criteria.py", ["--base", "--timeout", "5", "body"]),
         (K + "run-criteria.py", ["--hunks", "--since", "abc", "body"]),
         (ESTIMATION + "estimate-task-time.py", ["--from-json", "empty"]), (ESTIMATION + "backtest-estimate.py", ["--from-json", "history"]))


def replay_named(root):
    """A line for each call of NAMED or ENDED whose first stderr line does not name its argument, and each call of TAKEN that is refused."""
    starts = []
    with replay_probe.scratch("option-calls-") as work:
        sandbox = build_sandbox(root, work)
        (sandbox.repository / "binary").write_bytes(b"\xff")
        sandbox.herdr([replay_probe.agent("probe-codex", 2)])  # a live receiver tell-session.py takes, so it reaches the text file
        table = (root / PLUGIN / "skills/kick-off/assets/soft-rounds.tsv").read_text().splitlines()
        replay_probe.write_text(sandbox.repository, "calm", "\n".join(table[:1] + [line.replace("\tmissed\t", "\tnone\t") for line in table[1:]]) + "\n")
        answers = [(path, words, expected, word, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for expected, calls in ((2, NAMED), (1, ENDED)) for path, words, word in calls]
        taken = [(path, words, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for path, words in TAKEN]
        read = [(path, words, word, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for path, words, word in READ]
        for name, args, model, effort, *launched in STARTS:
            before = len(sandbox.herdr_calls())
            started = sandbox.python(root / PLUGIN / "skills/kick-off/scripts/start-session.py", name, ".", args, "--model", model, "--effort", effort, timeout=30)
            calls = " ".join(str(call) for call in sandbox.herdr_calls()[before:])
            told = "a manager runs at opus, low" in started.stderr
            if started.returncode or told != ([model, effort] != launched) or not all(re.search(rf"--{flag}\W+{value}\b", calls) for flag, value in zip(("model", "effort"), launched)):
                starts.append(f"option {PLUGIN}/start-session.py: {name} at {model}, {effort} gave exit {started.returncode}, {started.stderr[:160]!r}, calls {calls[:600]!r}")
    refused = [f"option {PLUGIN}/{path}: {' '.join(words)} was refused: {answered.stderr[:80]!r}" for path, words, answered in taken if answered.returncode == 2 or "Traceback" in answered.stderr]
    refused += starts
    refused += [f"option {PLUGIN}/{path}: {' '.join(words)} read nothing: exit {answered.returncode}, {answered.stderr[:160]!r}" for path, words, word, answered in read if answered.returncode or word not in answered.stdout + answered.stderr]
    return refused + [f"option {PLUGIN}/{path}: {' '.join(words)} gave exit {answered.returncode}, {answered.stderr[:160]!r}" for path, words, expected, word, answered in answers
            if answered.returncode != expected or word not in (answered.stderr.splitlines() or [""])[0]]


def replay_failures(root):
    """A line for each valid call run outside a repository, and each unreadable hook input, that ends in a traceback or fails in other than one line."""
    with replay_probe.scratch("option-calls-") as work:
        sandbox = build_sandbox(root, work)
        outside = work / "outside"
        outside.mkdir()
        for path in sandbox.repository.iterdir():
            if path.is_file():
                (outside / path.name).write_bytes(path.read_bytes())
        runs = [(path, words, " ".join(words), None) for path in scripts_of(root) if path in CALLS for words in CALLS[path]]
        runs += [("hooks/route-event.py", [], f"on input {text!r}", text) for text in ("", "{x", "[1]", "null")]
        # a bare call of a script that acts on a repository
        needing = ("skills/kick-off/scripts/convert-records.py", "hooks/wait-team-change.py")
        runs += [(path, [], "bare", None) for path in needing]
        inside = sandbox.python(root / PLUGIN / needing[0], cwd=sandbox.repository, timeout=30)
        unread = [] if not inside.returncode and "nothing to convert" in inside.stdout else [f"option {PLUGIN}/{needing[0]}: bare in a repository gave exit {inside.returncode}, {(inside.stdout + inside.stderr)[-200:]!r}"]
        answers = [(path, said, text, sandbox.python(root / PLUGIN / path, *words, cwd=outside, timeout=30, **({} if text is None else {"input": text}))) for path, words, said, text in runs]
    return unread + [f"option {PLUGIN}/{path}: {said} outside a repository gave exit {answered.returncode}, {answered.stderr[-200:]!r}" for path, said, text, answered in answers
            if answered.returncode is None or "Traceback" in answered.stderr or (text is not None and not answered.returncode)
            or (said == "bare" and path in needing and (answered.returncode != 1 or "git repository" not in answered.stderr))
            or (answered.returncode not in (0, 2) and len((answered.stderr or answered.stdout).splitlines()) != 1)
            # a failed git's own words are the cause
            or (path.endswith("run-on-refs.py") and answered.returncode == 1 and "not a git repository" not in answered.stderr)]


def replay_call(root, path, words):
    """The calls made from one valid call WORDS of a script and the lines of those not answered, run in a sandbox of its own so calls replay side by side."""
    failures, called = [], 0
    with replay_probe.scratch("option-calls-") as work:
        sandbox = build_sandbox(root, work)
        for call in calls_with_option(words):
            before = snapshot(sandbox)
            called += 1
            answered = sandbox.python(root / PLUGIN / path, *call, timeout=30)
            answer = ("no answer in 30 s" if answered.returncode is None
                      else f"exit {answered.returncode}, stdout {answered.stdout[:60]!r}" if wrong_answer(call, answered)
                      else "a change to the folder, refs or herdr calls" if snapshot(sandbox) != before else "")
            if answer:
                failures.append(f"option {PLUGIN}/{path}: {' '.join(call)} gave {answer}")
    return called, failures


def main(args):
    if args[:2] == ["--case", "named-failures"] and len(args) < 4:
        failures = replay_failures(pathlib.Path(args[2] if args[2:] else HERE.parents[3]).resolve())
        print("\n".join(failures or ["ok named-failures"]))
        return 1 if failures else 0
    named = "--named" in args
    args = [argument for argument in args if argument != "--named"]
    if len(args) > 1 or (args and args[0].startswith("-")):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "root"))
    root = pathlib.Path(args[0] if args else HERE.parents[3]).resolve()
    scripts = scripts_of(root)
    failures = [f"option {PLUGIN}/{path}: takes words but has no valid call in replay-option-calls.py, so no option was tried on it"
                for path in scripts if path not in CALLS and takes_words(root / PLUGIN / path)]
    # four at a time, since each call starts a process and the machine is shared
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        replayed = list(pool.map(lambda pair: replay_call(root, *pair), [(path, words) for path in scripts if path in CALLS for words in CALLS[path]]))
    called = sum(count for count, _ in replayed)
    for _, lines in replayed:
        failures += lines
    failures += replay_named(root) + replay_failures(root)
    for line in failures:
        print(line)
    print(f"{len({path for path in scripts if path in CALLS})} scripts, {called} calls, {len(failures)} not answered")
    if named and not failures:
        print("ok named")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
