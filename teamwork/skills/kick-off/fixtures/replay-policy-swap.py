#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Swap the work policy in a copy of the plugin and print `ok <case>` or `fail <case>: <what differed>` per case, then `PASS` as the last line when every case holds, else `FAIL`.

usage: replay-policy-swap.py
The policy is `lib/policy.py`, `references/policy.md`, its parts for one role and the modules it names; every other file outside `fixtures/` is the core.
- names: each value the core reads from `policy` stands in `lib/policy.py` and in the list `shell.command` checks, and each value there is read
- no-model: no core file names a model of `TIERS` or holds a cue of the policy again
- follows: under other values the title cap, the most words of a sentence and the least of a criterion name, the most criteria of a task, the words of the steering lines, the seconds of a check, the live runs of a task, the count of `fix` and of like failures that asks, one such failure included, the cap of live workers a `rebalance` line names, a worker's compact window, the judge's tier, its model, a manager's model and the limits the heartbeat's usage names are the new ones
- guards: under those values a text scan, an early-exiting grep, an indented criterion, an owner's decision with no typed words, a merge no judge approved and a merge of another's branch and a criterion running the costly whole check are refused
- points: the hook sends a resumed worker to its playbook, whose first paragraph names `policy.md`, a `rebalance` line of two tasks that change one file names `upkeep.md`, and `use-session.py policy` marks each value the owner set with the task that keeps their word
- cues: under a whole policy the hook ends the block of a stopping worker by `GO_ON` and a prompt that brings a claim by `CLAIMS`
- broken: with `lib/policy.py` empty, short of one value, holding a syntax error or gone, the hook still denies a worker's `cd` into the live checkout and a GitHub issue write, holds a worker that stops, on a question too, to its open task, and ends a background wait loop whose session is gone
- lacking: with one value gone a command refuses naming it and calls no herdr; so does each whose usage text holds a value that is gone, in one line
- core-alone: with every prose module removed, the protocol, playbooks, adapters and scripts still name the same operations
- ignored: a file git ignores counts as no core file, and one git would add does
- untouched: every core file of the copy is the plugin's own"""
import ast
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys

PLUGIN = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN / "lib"))
import replay_probe  # noqa: E402

SKILL = pathlib.PurePath("skills/kick-off")
VALUES, PROSE, CODE = "lib/policy.py", f"{SKILL}/references/policy.md", f"{SKILL}/references/check/code.md"
MODULES = (VALUES, PROSE, *(f"{SKILL}/{name}" for name in ("references/policy-manager.md", "references/policy-worker.md", "references/upkeep.md", "references/check.md", "references/check/", "references/recall.md", "references/estimation.md", "references/refactoring.md", "references/gathering.md",
                                                           "assets/handoff-worker-prompt.md")))
OTHER = {"TITLE_CHARS": 60, "SENTENCE_WORDS": 25, "SENTENCE_MIN_WORDS": 7, "CRITERIA": 2, "STEERING_WORDS": 5, "CHECK_SECONDS": 5, "MEND_SECONDS": 1801, "LIVE_RUNS": 0, "FIX_VERDICTS": 2, "SAME_FAILS": 3, "WHOLE_CHECK": "costly-probe.py", "COMPACT_WINDOW": 123456, "LIVE_WORKERS": 1, "MANAGER": ("model-m", "max"), "TIERS": {"deep": "model-d"},
         "LIMITS": {"stuck": 901, "slow": 3601, "close_wait": 3602, "batch": 301, "turn": 3603, "midway": 10801, "look": 10802}}
MANAGER = replay_probe.agent("x-manager", 1)
WORKER = {"pane": None, "claude": ["--name", "probe-worker"]}
CHECK = "1. [check] **The probe prints PASS when it runs**: `{}` prints `PASS`; on base `FAIL`; covers: `probe.py`.\n"
REFUSED = {"text scan": CHECK.format("grep PASS probe.txt"), "early-exiting grep": CHECK.format("./probe | grep -q PASS"), "indented criterion": "  " + CHECK.format("basename PASS"),
           "whole repository check": CHECK.format("./costly-probe.py")}


def core_files(plugin):
    """What each core file of PLUGIN holds, by name: those git tracks or would add, since Claude Code writes ignored ones beside them, or in a copy with no git all."""
    asked = replay_probe.sh("git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=plugin, environment=None, check=False)
    paths = [plugin / name for name in asked.stdout.split("\0") if name] if not asked.returncode else plugin.rglob("*")
    names = [str(path.relative_to(plugin)) for path in sorted(set(paths)) if path.is_file() and not {"fixtures", "__pycache__"} & set(path.relative_to(plugin).parts)]
    return {name: (plugin / name).read_bytes() for name in names if not name.startswith(MODULES) and name != "lib/replay_probe.py"}


def ignored_case(cases, folder, core):
    """A file git ignores that names a model is no core file, and one git would add is."""
    folder.mkdir()
    replay_probe.sh("git", "init", "-q", cwd=folder, environment=None)
    for name in ("ignored", "new"):
        (folder / name).mkdir()
        replay_probe.write_text(folder / name, "notes.md", "model-x\n")
    replay_probe.write_text(folder, ".gitignore", "ignored/\n")
    found = sorted(core_files(folder))
    cases.step("ignored", core and found == [".gitignore", "new/notes.md"], found)


def names_case(cases, core, shell):
    read = {node.attr for name, text in core.items() if name.endswith(".py") for node in ast.walk(ast.parse(text))
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "policy"}
    held = {target.id for node in ast.parse((PLUGIN / VALUES).read_text()).body if isinstance(node, ast.Assign) for target in node.targets}
    cases.step("names", read == held == set(shell.POLICY), f"read and not held: {sorted(read - held)}; held and not read: {sorted(held - read)}; not as checked: {sorted(held ^ set(shell.POLICY))}")


def model_case(cases, core, tiers, *cues):
    models = re.compile(rf"\b(?:{'|'.join(tiers.values())})\b|{'|'.join(re.escape(cue[:40]) for cue in cues)}".encode(), re.I)
    named = {name: found for name, text in core.items() if (found := models.findall(text))}
    cases.step("no-model", len(tiers) > 1 and not named, named)


def swapped(plugin, values):
    """The values file of PLUGIN with each of VALUES in the place of its own."""
    text = (PLUGIN / VALUES).read_text()
    for name, value in values.items():
        text, count = re.subn(rf"^{name} = .*$", lambda _: f"{name} = {value!r}", text, flags=re.M)
        assert count == 1, name
    (plugin / VALUES).write_text(text)
    (plugin / CODE).write_text(re.sub(r"(\*\*Judge tier\*\*: ).*", r"\1`deep`, `max`.", (PLUGIN / CODE).read_text()))


class Swap:
    """A sandbox whose commands are those of the copy PLUGIN."""

    def __init__(self, work, plugin):
        self.box, self.plugin, self.scripts = replay_probe.Sandbox(work, [MANAGER]), plugin, plugin / SKILL / "scripts"

    def use(self, script, *argv, **options):
        return self.box.python(self.scripts / script, *map(str, argv), **{"pane": "w1:p1", **options})

    def file(self, title, body="Probe the policy.\n", *options):
        return self.use("use-board.py", "file", "--title", title, "--body", replay_probe.write_text(self.box.work, "body.md", body), *options)

    def head(self, ref):
        return self.box.git("rev-parse", ref).strip()

    def commit(self, tree, text):
        replay_probe.write_text(tree, "tool.py", text)
        self.box.git("add", "-A", cwd=tree)
        self.box.git("commit", "-q", "-m", "work", cwd=tree)

    def change(self, name, task):
        """The worktree of the worker NAME, with one commit in a change that cites TASK, and the change's number."""
        tree = pathlib.Path(self.use("use-landing.py", "add", name, "main").stdout.strip())
        self.commit(tree, "work = 1\n")
        body = replay_probe.write_text(self.box.work, "change.md", f"Probe it.\n\n{task}\n")
        done = self.use("use-landing.py", "change", name, "Probe a change", body, cwd=tree, **WORKER)
        if done.returncode:
            raise RuntimeError(done.stderr[:900])
        return tree, done.stdout.strip().rsplit("/", 1)[-1]

    def verdict(self, change, tree, *gaps):
        return self.use("use-landing.py", "verdict", *gaps, "--change", change, "--head", self.head(self.box.git("branch", "--show-current", cwd=tree).strip()), "--base", self.head("main"), cwd=tree, **WORKER)


def follows_case(cases, swap):
    fits, long = swap.file("P" * 60), swap.file("P" * 61)
    cases.step("follows-title", fits.returncode == 0 and long.returncode == 2 and "cut it to 60" in long.stderr, fits.stderr + long.stderr)
    words = [swap.file("Probe a name", replay_probe.BODY.replace("The probe prints PASS when it runs", name)) for name in ("The probe prints PASS every time", "The probe prints PASS every single time")]
    cases.step("follows-words", words[0].returncode == 2 and "at least 7 words" in words[0].stderr and words[1].returncode == 0, words[0].stderr + words[1].stderr)

    long = [swap.file("Probe a summary", replay_probe.BODY.replace("A summary.", " ".join(["word"] * count))) for count in (25, 26)]
    cases.step("follows-sentence", long[0].returncode == 0 and long[1].returncode == 2 and "cut it to 25" in long[1].stderr, long[0].stderr + long[1].stderr)
    many = [swap.file("Probe the criteria", replay_probe.BODY + replay_probe.CHECK * more) for more in (1, 2)]
    cases.step("follows-criteria", many[0].returncode == 0 and many[1].returncode == 2 and "3 criteria of at most 2" in many[1].stderr, many[0].stderr + many[1].stderr)
    key = next(line.split(":")[0] for line in swap.use("use-session.py", "steer").stdout.splitlines() if "(alone)" not in line)
    steered = swap.use("use-session.py", "steer", key)
    cases.step("follows-steering", steered.returncode == 2 and "over the cap of 5" in steered.stderr, steered.stdout + steered.stderr)
    slow = swap.use("run-criteria.py", "run", replay_probe.write_text(swap.box.repository, "slow.md", replay_probe.BODY.replace(replay_probe.CHECK, CHECK.format("sleep 60")))).stdout
    cases.step("follows-seconds", "timed out after 5 s" in slow, slow)
    replay_probe.write_text(swap.box.repository, "probe.py", "#!/bin/sh\necho PASS\n").chmod(0o755)
    live = CHECK.format("claude -p probe | ./probe.py").replace("; covers", "; watches: probe.py; covers")
    capped = swap.use("run-criteria.py", "run", swap.file("Probe a live check", replay_probe.BODY.replace(replay_probe.CHECK, live)).stdout.strip())
    cases.step("follows-live", "live-run cap of 0 reached" in capped.stdout, capped.stdout + capped.stderr)

    failing = swap.file("Probe a failing check", replay_probe.BODY.replace(replay_probe.CHECK, CHECK.format("./fails.sh"))).stdout.strip().rsplit("/", 1)[-1]
    replay_probe.write_text(swap.box.repository, "fails.sh", "#!/bin/sh\necho FAIL\n").chmod(0o755)
    tables = []
    for _ in range(3):
        tables.append(swap.use("run-criteria.py", "run", failing).stdout)
        head, _, rest = tables[-1].partition("\n")
        swap.use("use-board.py", "comment", failing, "--reported", head.removeprefix("REPORTED: "), "--text", replay_probe.write_text(swap.box.work, "table.md", rest))
    cases.step("follows-like-fails", ["BLOCKED due" in table for table in tables] == [False, False, True] and "the same output 3 times" in tables[2], tables)

    values = swap.plugin / VALUES
    held = values.read_text()
    values.write_text(re.sub(r"^SAME_FAILS = .*$", "SAME_FAILS = 1", held, flags=re.M))
    alone = swap.use("run-criteria.py", "run", replay_probe.write_text(swap.box.repository, "once.md", replay_probe.BODY.replace(replay_probe.CHECK, CHECK.format("./fails.sh"))))
    values.write_text(held)
    cases.step("follows-one-fail", "the same output 1 times" in alone.stdout, alone.stdout + alone.stderr)

    first = fits.stdout.strip().rsplit("/", 1)[-1]
    for place in "abc":
        queued = swap.file(f"Probe a queued task {place}", "Probe the policy.\n", "--depends", first).stdout.strip().rsplit("/", 1)[-1]
        swap.use("use-board.py", "hold", queued, "--holders", "q-worker")
    shared = "Probe the policy. covers: `probe/shared.py`\n"
    free = swap.file("Probe a shared file", shared).stdout.strip().rsplit("/", 1)[-1]
    sharing = swap.file("Probe the same file", shared, "--depends", free).stdout.strip().rsplit("/", 1)[-1]
    for number in (free, sharing):
        swap.use("use-board.py", "hold", number, "--holders", "q-worker")
    swap.box.herdr([MANAGER, replay_probe.agent("q-worker", 2, "working")])
    beat = swap.box.python(swap.plugin / "monitors/print-team-gaps.py", "--polls", 1, pane="w1:p1", TEAMWORK_MONITOR_POLL="0.1").stdout
    cases.step("follows-team", "the cap is 1 live workers" in beat, beat)
    same = [line for line in beat.splitlines() if line.startswith("rebalance q-worker has ") and f"#{sharing}" in line and f"#{free}" in line]
    cases.step("points-rebalance", len(same) == 1 and len(told := [line for line in beat.splitlines() if line.startswith("rebalance ")]) > 1 and all("as upkeep.md says" in line for line in told), beat)
    marked = [line for line in swap.use("use-session.py", "policy").stdout.splitlines() if "the owner's word" in line]
    cases.step("points-owner", [re.sub(r" = .*  # the owner's word, kept in task (\d+) of the plugin's own repository$", r" \1", line) for line in marked] == ["MANAGER 1522", "LIVE_WORKERS 1582", "WEEK_BOUND 1924", "RETURN_DAYS 1922"], marked)

    usage = swap.box.python(swap.plugin / "monitors/print-team-gaps.py", "--help").stdout
    cases.step("follows-limits", all(f"({seconds})" in usage for seconds in OTHER["LIMITS"].values()), usage)

    tree, change = swap.change("probe-worker", fits.stdout.strip())
    once = swap.verdict(change, tree, "code-fault")
    swap.commit(tree, "work = 2\n")
    twice = swap.verdict(change, tree, "code-fault")
    cases.step("follows-fix", "BLOCKED due" not in once.stdout and "returned fix 2 times" in twice.stdout, once.stdout + once.stderr + twice.stdout + twice.stderr)

    tier = swap.use("use-landing.py", "strategy", "tool.py").stdout
    cases.step("follows-judge", "start the judge at `deep` (`model-d`), `max`." in tier, tier)

    swap.box.calls.unlink(missing_ok=True)
    started = swap.use("use-session.py", "start", "new-manager", swap.box.repository, "new", "--model", "other", "--effort", "low", TEAMWORK_START_SESSION_TIMEOUT="3")
    words = [word for call in swap.box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]
    cases.step("follows-manager", "--model model-m --effort max" in " ".join(words), [words, started.stderr])
    swap.box.calls.unlink(missing_ok=True)
    swap.box.python(swap.plugin / SKILL / "scripts/use-board.py", "decide", first, "--decision", "a worker takes this one", "--tier", "deep: its design is not settled at all yet", pane="w1:p1")
    swap.use("use-session.py", "start", "a-worker", swap.box.worktree("a-worker"), f"worker a-worker manager x-manager {fits.stdout.strip()}", "--effort", "low", TEAMWORK_START_SESSION_TIMEOUT="3")
    words = " ".join(word for call in swap.box.herdr_calls() if call[:2] == ["agent", "start"] for word in call)
    cases.step("follows-window", '"autoCompactWindow": 123456' in words and "--model model-d" in words, words)
    return tree, change


def guards_case(cases, swap, tree, change):
    for name, criterion in REFUSED.items():
        done = swap.file("Probe a guard", replay_probe.BODY.replace(replay_probe.CHECK, criterion))
        cases.step(f"guards {name}", done.returncode == 2 and name in done.stderr, f"exit {done.returncode}: {done.stdout}{done.stderr}")

    options, words = swap.box.decider("owner", "do it", manager="x-manager")
    words[-1] = replay_probe.write_text(swap.box.work, "unsaid.txt", "words nobody typed\n")
    unsaid = swap.use("use-board.py", "decide", 1, "--decision", "do what the owner said", *words, **options)
    cases.step("guards owner", unsaid.returncode == 2, f"exit {unsaid.returncode}: {unsaid.stdout}{unsaid.stderr}")

    main = swap.head("main")
    unjudged = swap.use("use-landing.py", "merge", change, swap.head("probe-worker"), cwd=tree, **WORKER)
    cases.step("guards unapproved", unjudged.returncode == 1 and swap.head("main") == main, f"exit {unjudged.returncode}: {unjudged.stdout}{unjudged.stderr}")
    approved = swap.verdict(change, tree)
    foreign = swap.use("use-landing.py", "merge", change, swap.head("probe-worker"), cwd=tree, **{**WORKER, "claude": ["--name", "other-worker"]})
    cases.step("guards another's", approved.stdout.startswith("approve") and foreign.returncode != 0 and swap.head("main") == main,
               f"{approved.stdout}{approved.stderr} exit {foreign.returncode}: {foreign.stdout}{foreign.stderr}")
    own = swap.use("use-landing.py", "merge", change, swap.head("probe-worker"), cwd=tree, **WORKER)
    cases.step("guards own merge", own.returncode == 0 and swap.head("main") != main, f"exit {own.returncode}: {own.stdout}{own.stderr}")


def broken_case(cases, swap, policy):
    values = swap.plugin / VALUES
    swap.box.calls.unlink(missing_ok=True)
    held = values.read_text()
    values.write_text(re.sub(r"^COMPACT_WINDOW = .*$", "", held, flags=re.M))
    lacking = swap.use("use-session.py", "start", "new-manager", swap.box.repository, "new", "--model", "other", "--effort", "low")
    cases.step("lacking", lacking.returncode == 1 and "holds no COMPACT_WINDOW" in lacking.stderr and not swap.box.herdr_calls(), [lacking.stderr, swap.box.herdr_calls()])

    values.write_text(re.sub(r"^(?:MANAGER|TITLE_CHARS|LIMITS|FIX_VERDICTS|CHECK_SECONDS) = .*$", "", held, flags=re.M))  # each stands in a usage text
    told = [swap.box.python(swap.plugin / path, *words) for path, *words in ((f"{SKILL}/scripts/use-session.py", "list"), (f"{SKILL}/scripts/use-board.py", "list"), (f"{SKILL}/scripts/use-landing.py", "queue"),
                                                                            (f"{SKILL}/scripts/run-criteria.py", "lint"), ("monitors/print-team-gaps.py", "--polls", "1"))]
    cases.step("lacking-usage", all(done.returncode == 1 and len(done.stderr.splitlines()) == 1 and "holds no MANAGER" in done.stderr for done in told), [done.stderr for done in told])

    swap.box.herdr([replay_probe.agent("probe-worker", 1)])
    tree = swap.box.worktree()

    def hook(environment={}, **event):
        return swap.box.python(swap.plugin / "hooks/route-event.py", pane="w1:p1", cwd=tree, input=json.dumps({"cwd": str(tree), **event}), **environment).stdout

    values.write_text(held)
    swap.use("use-board.py", "hold", 1, "--holders", "probe-worker")
    resumed = hook(hook_event_name="SessionStart", source="resume", session_id="")
    cases.step("points-hook", "worker.md and the files" in resumed and "(policy.md)" in (PLUGIN / SKILL / "references/worker.md").read_text().split("\n\n")[1], resumed)
    asks = {"hook_event_name": "Stop", "session_id": "", "transcript_path": "", "last_assistant_message": "Shall I go on?"}
    ends, brought = json.loads(hook(**asks) or "{}").get("reason", ""), hook(hook_event_name="UserPromptSubmit", prompt="A peer says it landed.")
    cases.step("cues", ends.endswith(policy.GO_ON) and "You stopped on a question" in ends and json.dumps(policy.CLAIMS) in brought, [ends, brought])
    ended = subprocess.Popen(["true"])  # a session's process that is gone, so the watcher ends its loop at once
    ended.wait()
    wait, output = "while true; do sleep 1; done", swap.box.work / "waited"
    for way, text in (("empty", ""), ("short", re.sub(r"^CRITERIA = .*$", "", held, flags=re.M)), ("syntax", "TIERS = {"), ("gone", None)):
        values.unlink() if text is None else values.write_text(text)
        denied = ['"permissionDecision": "deny"' in hook(hook_event_name="PreToolUse", tool_name="Bash", tool_input={"command": command})
                  for command in (f"cd {swap.box.repository} && ls", "gh issue create -t x", "ls")]
        stopped = hook(**asks)
        with open(output, "w") as written:
            loop = subprocess.Popen(["bash", "-c", wait], stdout=written, start_new_session=True)
        hook({"CLAUDE_PID": str(ended.pid)}, hook_event_name="PostToolUse", tool_name="Bash", tool_input={"command": wait, "run_in_background": True},
             tool_response={"backgroundTaskId": "b1", "backgroundOutputPath": str(output)})
        try:
            replay_probe.ended(loop, 60)
        except subprocess.TimeoutExpired:
            os.killpg(loop.pid, signal.SIGKILL)
            loop.wait()
        named = swap.box.python(swap.plugin / "hooks/route-event.py", "name", pane="w1:p1").stdout
        cases.step(f"broken {way}", denied == [True, True, False] and '"decision": "block"' in stopped and "#1 " in stopped and "You stopped on a question" in stopped and loop.returncode == -signal.SIGTERM and "is gone" in output.read_text() and named == "probe-worker\n",
                   [denied, stopped, loop.returncode, output.read_text(), named])


def alone_case(cases, plugin):
    """A verb only a removed module calls, such as `estimate`, is that module's own and no gap of the core."""
    prose = [path for name in MODULES[1:] for path in ([plugin / name] if not name.endswith("/") else sorted((plugin / name).glob("*")))]
    called = " ".join(path.read_text() for path in prose)
    for path in prose:
        path.unlink()
    done = replay_probe.sh(sys.executable, plugin / SKILL / "fixtures/replay-protocol-rows.py", cwd=plugin, environment=None, check=False)
    first = done.stdout.splitlines()[0] if done.stdout else done.stderr
    lost = [gap for gap in first.partition("same operations: ")[2].split("; ") if gap and not ((verb := re.search(r"`(\w+)`: no row", gap)) and re.search(rf"\b{verb[1]}\b", called))]
    cases.step("core-alone", first and not lost and "same operations" in first, lost or first)


def main():
    replay_probe.no_words(__doc__)
    if missing := [name for name in MODULES if not (PLUGIN / name).exists()]:
        return replay_probe.fail(f"no policy module {', '.join(missing)}")
    import policy
    import shell
    cases, core = replay_probe.Cases(), core_files(PLUGIN)
    names_case(cases, core, shell)
    model_case(cases, core, policy.TIERS, policy.CLAIMS, policy.GO_ON)
    with replay_probe.scratch("policy-swap-") as work:
        plugin = work / "plugin"
        shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__", "core-proofs"))
        for name in core_files(plugin).keys() - core.keys():  # what git ignores stays out of the copy too
            (plugin / name).unlink()
        swapped(plugin, OTHER)
        swap = Swap(work / "team", plugin)
        guards_case(cases, swap, *follows_case(cases, swap))
        broken_case(cases, swap, policy)
        alone_case(cases, plugin)
        ignored_case(cases, work / "tracked", core)
        cases.step("untouched", core_files(plugin) == core, "a core file of the copy differs")
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
