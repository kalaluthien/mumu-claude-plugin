#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Call every teamwork script that takes words with `--help` and with an unknown `--x` at each word position of a valid call, on a throwaway git board in the fixtures' sandbox, with the fake herdr, and list each call not answered as AGENTS.md's Script form says.

usage: replay-option-calls.py [--named | --case named-failures] [root]

A help call is answered when the script exits 0, prints `usage:` on stdout and nothing on stderr; an unknown option when it exits 2, prints `usage:` on stderr and nothing on stdout; either leaves the folder, the git refs and worktrees, and the herdr call log as they were. Prints one `option <script>: <call> gave <answer>` line per call not answered, and a script that takes words but has no valid call in CALLS, then a summary line `<n> scripts, <n> calls, <n> not answered`, and exits 0 only when none failed. A refusal's first stderr line must name the unknown option, or the flag before it that the option left without a value; a `run-criteria.py` option its verb never reads, and `--repository` with no folder and given twice, and each call a script reads itself must name there the argument that is wrong or missing; a `--from-json` input that cannot be used ends in one such line, exit 1; and `run-criteria.py base`, and `--from-json` on an empty history are not refused and end in no traceback. `--named` prints `ok named` when every call is answered. Each valid call of a script is also run outside any repository, and `route-event.py` on empty and garbled input: none may print a traceback, and one that fails without refusing the call, exit 2, says why in one stderr line; `--case named-failures` runs only these and prints `ok named-failures` when all hold."""
import concurrent.futures
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import policy  # noqa: E402
import replay_probe  # noqa: E402

PLUGIN = "teamwork"
UNKNOWN = ("--help", "--x")
# the valid calls of each script, each word either a file the sandbox holds (`body`, `diff`) or a name; an option goes in at every position
CALLS = {
    "hooks/route-event.py": [["rows", "project", "--width", "80"], ["rows", "--nodes", "body", "--json"], ["watch", "true"], ["name"]],
    "monitors/print-team-gaps.py": [["--polls", "1"]],
    "skills/kick-off/scripts/run-criteria.py": [["lint", "--title", "Add thing", "body"], ["base", "--ref", "main", "1"], ["since", "main", "body"]],
    "skills/kick-off/scripts/use-board.py": [
        ["read", "1", "--as", "worker", "--full"], ["comment", "1", "--blocked", "which", "--text", "body", "--asks", "owner", "--option", "x", "--option", "y"],
        ["hold", "1", "--holders", "name"], ["depend", "1", "--depends", "2"], ["file", "--title", "Add thing", "--body", "body", "--scope", "", "--depends", "1", "--parent", "1"],
        ["edit", "1", "--body", "diff", "--reason", "x", "--base", "abc"], ["title", "1", "--title", "Add thing"], ["resolve", "1", "--summary", "done", "--text", "body", "--not-planned"],
        ["reopen", "1"], ["decide", "1", "--decision", "ship it", "--text", "body", "--by", "owner", "--owner-said", "said", "--judge-note", "body", "--supersedes", "1", "--answers", "1", "--holders", "name",
                          "--live-runs", "1"], ["recall", "words", "--path", "file"], ["additions", "1"], ["scope", "name"],
        ["estimate", "1", "--restarts", "1", "--wait", "name=1"]],
    "skills/kick-off/scripts/use-landing.py": [["add", "name", "main", "branch"], ["remove", "name", "other"], ["restore", "name"], ["change", "branch", "Add thing", "body", "main"],
                                               ["verdict", "document", "--change", "1", "--head", "abc", "--base", "abc"], ["verdict", "--since", "abc", "--change", "1"],
                                               ["merge", "1", "abc"], ["queue"], ["turn", "tablet", "--alone", "true"], ["abandon", "1", "reason"], ["accept", "1", "--owner-said", "said"], ["find", "1"], ["strategy", "--ref", "main", "--refactor", "file"], ["overlaps", "--ref", "main", "file"]],
    "skills/kick-off/scripts/stop-work.py": [["pause", "1", "--until", "2", "--owner-said", "said"], ["drop", "1", "--owner-said", "said"], ["fold", "1", "--into", "2", "--owner-said", "said"],
                                              ["hand", "1", "--to", "name", "--from", "branch", "--answers", "url", "--owner-said", "said"]],
    "skills/kick-off/scripts/use-session.py": [["start", "name", ".", "worker name", "--model", "m", "--effort", "low", "--allow", "Bash", "--steer", "key"],
                                               ["close", "name", "--force", "--remove-worktree"], ["restore", "name"], ["restore", "--all"], ["list"], ["answer", "name", "1"], ["rename", "name"],
                                               ["tell", "name", "body"], ["steer", "key"], ["pane"], ["remote"]],
    "skills/kick-off/scripts/try-session.py": [["open", "--plugin", "folder", "--minutes", "1"], ["run", "folder", "command"], ["end", "folder"]],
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


K, ADAPTERS = "skills/kick-off/scripts/", "skills/kick-off/references/adapters/"
LANDING, SESSION = K + "use-landing.py", K + "use-session.py"
# a refused call and what its first stderr line must hold after the script's name
NAMED = ((LANDING, [], "required: verb"),
         (LANDING, ["frob"], "frob: no verb"),
         (LANDING, ["start"], "start: a verb of use-session.py"),
         (LANDING, ["merge", "1"], "required: sha"),
         (LANDING, ["find", "1", "1x"], "'1x': is no number"),
         (LANDING, ["verdict", "bogus"], "'bogus': no gap class"),
         (LANDING, ["verdict", "--since", "abc", "form"], "`--since` takes no class"),
         (LANDING, ["verdict", "form", "--change", "1"], "takes `--head <sha> --base <sha>`"),
         (SESSION, ["merge"], "merge: a verb of use-landing.py"),
         (SESSION, ["tell", "x"], "required: text_file"),
         (SESSION, ["tell", "probe-codex", "nonexist"], "<text-file> nonexist: cannot read it"),
         (SESSION, ["start", "x-manager", ".", "hi", "--model", "sonnet", "--effort", "high", "--allow", "Nope"], "--allow Nope"),
         (K + "run-criteria.py", ["run", "body", "--ref", "main"], "--ref"),
         (K + "run-criteria.py", ["base", "body", "--since", "main"], "--since"),
         (K + "run-criteria.py", ["sweep", "body", "--timeout", "5"], "--timeout"),
         (K + "run-criteria.py", ["frob"], "frob: no verb"),
         (K + "run-criteria.py", ["lint"], "lint: give a task"),
         (K + "run-criteria.py", ["since", "nosuch", "body"], "'nosuch': names no commit"),
         (K + "run-criteria.py", ["sample", "x", "body"], "wants <n>=<sample-file>"),
         (K + "run-criteria.py", ["run", "nosuch"], "'nosuch': is no file here"),
         (K + "use-board.py", ["read", "1", "--repository"], "--repository: names no folder"),
         (K + "use-board.py", ["--repository", ".", "--repository", ".", "read", "1"], "--repository: given twice"),
         (K + "use-board.py", ["scope", "x"], "'x' is no `<project>-manager` name"),
         (K + "use-board.py", ["merge", "1"], "merge: a verb of use-landing.py"),
         (K + "use-board.py", ["read", "1x"], "argument task: '1x'"),
         (K + "use-board.py", ["estimate", "1", "--wait", "name=x"], "argument --wait: 'name=x'"),
         ("hooks/route-event.py", ["rows"], "rows: missing <project> or --nodes <file>"),
         ("hooks/route-event.py", ["rows", "a", "b"], "unrecognized arguments: b"),
         ("hooks/route-event.py", ["rows", "a", "--width", "abc"], "--width: 'abc': is no number"),
         ("hooks/route-event.py", ["rows", "a", "--width"], "--width: expected one argument"),
         ("hooks/route-event.py", ["wait", "x"], "unrecognized arguments: x"),
         ("hooks/route-event.py", ["frob"], "frob: no verb"),
         ("monitors/print-team-gaps.py", ["x"], "unrecognized arguments: x"),
         ("monitors/print-team-gaps.py", ["--polls"], "--polls: expected one argument"),
         ("monitors/print-team-gaps.py", ["--polls", "0"], "--polls: '0': wants a number of 1 or more"),
         ("monitors/print-team-gaps.py", ["--polls", "1", "y"], "unrecognized arguments: y"),
         ("skills/kick-off/fixtures/replay-body-gate.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-branch-owner.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-heartbeat-lines.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-hunk-revert.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-protocol-rows.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-remove-from-inside.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-start-session.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-write-gate.py", ["x", "y", "z"], "unexpected argument"),
         ("hooks/fixtures/replay-hook-guards.py", ["x", "y", "z"], "unexpected argument"),
         ("skills/kick-off/fixtures/replay-option-calls.py", ["a", "b"], "unexpected argument b"),
         ("monitors/fixtures/replay-heartbeat-failures.py", ["x"], "unexpected argument x"),
         ("skills/kick-off/fixtures/replay-local-task.py", ["--case"], "--case: wants a name"),
         ("skills/kick-off/fixtures/replay-local-task.py", ["--case", "whole", "y"], "unexpected argument y"),
         ("skills/kick-off/fixtures/replay-local-landing.py", ["x"], "unexpected argument x"),
         ("skills/kick-off/fixtures/replay-landing-scenario.py", ["--verbose", "y"], "unexpected argument y"))
# a call whose input cannot be used ends in one line naming it, exit 1
ENDED = ((K + "use-board.py", ["file", "--title", "x", "--body", "nosuch.md", "--scope", "", "--repository", "."], "resolves from --repository"),)
# a call that is read and what it prints
READ = ((K + "use-board.py", ["estimate", "1"], "total"),)
# a start, the model and effort it is asked for, and those it launches; only a manager asked for others is told so
STARTS = (("a-manager", "hi", "other", "low", *policy.MANAGER), ("b-manager", "hi", policy.MANAGER[0], "other", *policy.MANAGER), ("c-manager", "hi", *policy.MANAGER, *policy.MANAGER),
          ("d-worker", "worker d-worker manager a-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1", "sonnet", "high", "sonnet", "high"))
# calls near a refused one that are read
TAKEN = ((K + "run-criteria.py", ["base", "--ref", "main", "body"]), (K + "run-criteria.py", ["run", "body"]))


def replay_named(root):
    """A line for each call of NAMED or ENDED whose first stderr line does not name its argument, and each call of TAKEN that is refused."""
    starts = []
    with replay_probe.scratch("option-calls-") as work:
        sandbox = build_sandbox(root, work)
        (sandbox.repository / "binary").write_bytes(b"\xff")
        sandbox.herdr([replay_probe.agent("probe-codex", 2)])  # a live receiver `use-session.py tell` takes, so it reaches the text file
        answers = [(path, words, expected, word, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for expected, calls in ((2, NAMED), (1, ENDED)) for path, words, word in calls]
        taken = [(path, words, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for path, words in TAKEN]
        read = [(path, words, word, sandbox.python(root / PLUGIN / path, *words, timeout=30)) for path, words, word in READ]
        sandbox.python(root / PLUGIN / "skills/kick-off/scripts/use-board.py", "decide", "1", "--decision", "a worker takes this", "--tier", "mid: probe.py and its check are named here", claude=["--name", "a-manager"], timeout=30)
        for name, args, model, effort, *launched in STARTS:
            before = len(sandbox.herdr_calls())
            started = sandbox.python(root / PLUGIN / "skills/kick-off/scripts/use-session.py", "start", name, sandbox.worktree(name) if args.startswith("worker ") else ".", args, "--model", model, "--effort", effort, timeout=30)
            calls = " ".join(str(call) for call in sandbox.herdr_calls()[before:])
            told = f"a manager runs at {', '.join(policy.MANAGER)}" in started.stderr
            if started.returncode or told != ([model, effort] != launched) or not all(re.search(rf"--{flag}\W+{value}\b", calls) for flag, value in zip(("model", "effort"), launched)):
                starts.append(f"option {PLUGIN}/use-session.py start: {name} at {model}, {effort} gave exit {started.returncode}, {started.stderr[:160]!r}, calls {calls[:600]!r}")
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
        needing = ("hooks/route-event.py",)
        runs += [(path, ["wait"], "bare", None) for path in needing]
        answers = [(path, said, text, sandbox.python(root / PLUGIN / path, *words, cwd=outside, timeout=30, **({} if text is None else {"input": text}))) for path, words, said, text in runs]
    return [f"option {PLUGIN}/{path}: {said} outside a repository gave exit {answered.returncode}, {answered.stderr[-200:]!r}" for path, said, text, answered in answers
            if answered.returncode is None or "Traceback" in answered.stderr or (text is not None and not answered.returncode)
            or (said == "bare" and path in needing and (answered.returncode != 1 or "git repository" not in answered.stderr))
            or (answered.returncode not in (0, 2) and len((answered.stderr or answered.stdout).splitlines()) != 1)]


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
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args, "root"))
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
