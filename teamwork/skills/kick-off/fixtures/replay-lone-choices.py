#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Record choices a team makes alone on a scratch board and have the judge of a goal's last change look back on them, and print `ok <step>` or `fail <step>: <what differed>` per step,
then `PASS` as the last line when every step holds, else `FAIL`.

usage: replay-lone-choices.py [--case <name>]   (no argument: every one in turn)
- record: `decide` keeps `--undo` with `--wrong-if` and `read` shows both; one without the other, an empty one, one of two lines, either on the owner's own decision, and one on two tasks are refused, posting nothing
- look: the brief of a change names no choice while another part of its goal is open; the last one's names each with no look yet, a part's, its goal's and one under a goal stopped in the same folder,
  and none under an open goal, one closed in another folder, or superseded; an approval with one left out is refused, naming it, and keeps nothing, a `fix` is not; a file with a line of another form or on
  another record is refused, and so is a file given with no change or with `--since`; the looks then stand on the board, the change is approved, a decision on a closed task supersedes its choice, and the next brief names only a choice made since; the brief of a change for parts of two goals names those of the one
  that closes, and of both once both do
- rows: the pane's rows hold each choice of the board, a sub-folder's its own alone; `replay-task-pane.ts --choices` runs this case too"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = HERE.parent / "scripts"
BOARD, LANDING, ROWS = SCRIPTS / "use-board.py", SCRIPTS / "use-landing.py", HERE.parents[2] / "hooks" / "route-event.py"
TEAM = (replay_probe.agent("probe-manager", 1), replay_probe.agent("probe-worker", 2))
MANAGER, WORKER = {"claude": ["--name", "probe-manager"]}, {"claude": ["--name", "probe-worker"]}
ALONE = ("--undo", "add it back in one change", "--wrong-if", "a run fails for want of it")


def number(url):
    return url.rsplit("/", 1)[-1].partition("#")[0]


def case_record(cases, work):
    sandbox = replay_probe.Sandbox(work, TEAM)
    task, other = (sandbox.task(title, **MANAGER) for title in ("Probe a choice", "Probe another"))
    decide = lambda *more, tasks=(task,), who=MANAGER: sandbox.python(BOARD, "decide", *tasks, "--decision", "Leave the probe out", *more, **who)
    records = lambda: sandbox.store("rev-list", "--count", "refs/teamwork-blackboard")
    before = records()
    owner, words = sandbox.decider("owner", "leave it out")
    for name, run in {"only-undo": decide(*ALONE[:2]), "only-wrong-if": decide(*ALONE[2:]), "empty-undo": decide("--undo", " ", *ALONE[2:]), "two-lines": decide("--undo", "a\nb", *ALONE[2:]),
                      "two-tasks": decide(*ALONE, tasks=(task, other)), "owners-own": decide(*ALONE, *words, who=owner)}.items():
        cases.step(name, run.returncode == 2 and "--undo" in run.stderr and records() == before, f"exit {run.returncode}: {run.stderr}")
    made = decide(*ALONE)
    said = sandbox.board("read", task)
    cases.step("kept", not made.returncode and f"undo: {ALONE[1]}; wrong if: {ALONE[3]}" in said, f"{made.stderr}{said}")


def with_folder(work):
    """A sandbox whose repository holds the folder `apart`."""
    sandbox = replay_probe.Sandbox(work, TEAM)
    (sandbox.repository / "apart").mkdir()
    replay_probe.write_text(sandbox.repository / "apart", "a.txt", "a\n")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "a folder of its own")
    return sandbox


def rows(sandbox, project):
    """The refs of the choices the pane of PROJECT is given, or what the call said when it failed."""
    run = sandbox.python(ROWS, "rows", project, "--json", **MANAGER)
    return [run.stderr] if run.returncode else sorted(row["ref"] for row in json.loads(run.stdout)["choices"])


def refs(*urls):
    return sorted(url.rsplit("/", 1)[-1] for url in urls)


def case_rows(cases, work):
    sandbox = with_folder(work)
    here, away = (sandbox.board("decide", sandbox.task(title, *scope, **MANAGER), "--decision", "Leave the probe out", *ALONE, **MANAGER).splitlines()[0]
                  for title, scope in (("Probe at the root", ()), ("Probe a folder", ("--scope", "apart"))))
    shown = rows(sandbox, "probe"), rows(sandbox, "apart")
    cases.step("rows", shown == (refs(here, away), refs(away)), f"{shown} for {here} {away}")


def case_look(cases, work):
    sandbox = with_folder(work)
    root = sandbox.task("Probe the goal", body="Probe the goal.\n", **MANAGER)
    first, last = (sandbox.task(title, "--parent", root, **MANAGER) for title in ("Probe the first part", "Probe the last part"))
    stopped, running = (sandbox.task(title, **MANAGER) for title in ("Probe a stopped goal", "Probe an open goal"))
    apart = sandbox.task("Probe a goal apart", "--scope", "apart", **MANAGER)
    choose = lambda task, *more: sandbox.board("decide", task, "--decision", f"Choose for task {'abcdefghij'[int(task)]}", *more, **MANAGER).splitlines()[0]
    undone, *due, still, away = [choose(task, *ALONE) for task in (first, first, last, root, stopped, running, apart)]
    choose(first, "--supersedes", undone)
    for task in (stopped, apart):
        sandbox.board("resolve", task, "--summary", "given up", "--not-planned", **MANAGER)
    tree = pathlib.Path(sandbox.python(LANDING, "add", "probe-worker", "main").stdout.strip())

    def work_on(branch, *tasks):
        """Files a change on BRANCH that cites TASKS."""
        sandbox.git("checkout", "-q", "-B", branch, "main", cwd=tree)
        replay_probe.write_text(tree, f"{branch}.py", "print(1)\n")
        sandbox.git("add", "-A", cwd=tree)
        sandbox.git("commit", "-q", "-m", branch, cwd=tree)
        done = sandbox.python(LANDING, "change", branch, "Probe a part " + " ".join(f"(task {task})" for task in tasks), replay_probe.write_text(work, "body.md", "Probe.\n"), cwd=tree, **WORKER)
        if done.returncode:
            raise RuntimeError(done.stderr)

    def brief():
        """The urls the brief tells the judge to look back on."""
        said = sandbox.python(LANDING, "strategy", cwd=tree, **WORKER).stdout
        return sorted(next(line for line in said.splitlines() if line.startswith("brief: ")).partition(" Look back on: ")[2].rstrip(".").split())

    def verdict(change, *more):
        return sandbox.python(LANDING, "verdict", *more, "--change", change, "--head", sandbox.git("rev-parse", "HEAD", cwd=tree).strip(), "--base", sandbox.git("rev-parse", "main").strip(), cwd=tree, **WORKER)

    def looks(*lines):
        return "--looks", replay_probe.write_text(work, "looks.txt", "\n".join(lines) + "\n")
    kept = lambda change: [one["verdict"] for one in sandbox.change(change)["verdicts"]]
    work_on("probe-worker", first)
    early = verdict("1")
    cases.step("not-last", brief() == [] and early.stdout.startswith("approve"), f"{brief()} {early.stdout}{early.stderr}")
    sandbox.board("resolve", first, "--summary", "done", **MANAGER)
    work_on("probe-worker-last", last)
    cases.step("last-brief", brief() == sorted(due), f"{brief()} for {due}")
    bare, part = verdict("2"), verdict("2", *looks(*(f"{url} keep: it runs" for url in due[1:])))
    cases.step("refused", all(run.returncode == 2 and due[0] in run.stderr for run in (bare, part)) and due[1] in bare.stderr and due[1] not in part.stderr and kept("2") == [] and brief() == sorted(due),
               f"{bare.stderr} / {part.stderr} / {kept('2')}")
    odd = [verdict("2", *looks(*lines)) for lines in ([f"{due[0]} fine: it runs"], [f"{due[0]} keep:"], [f"{due[0].partition('#')[0]}#comment-99 keep: it runs"])]
    cases.step("odd-lines", all(run.returncode == 2 and "this one is not" in run.stderr for run in odd) and kept("2") == [], [run.stderr[:200] for run in odd])
    given = looks(f"{due[0]} keep: it runs")
    astray = [sandbox.python(LANDING, "verdict", *more, *given, cwd=tree, **WORKER) for more in ((), ("--since", "HEAD", "--change", "2"))]
    cases.step("looks-astray", all(run.returncode == 2 and "`--looks` goes with `--change`" in run.stderr for run in astray) and kept("2") == [], [run.stderr[-300:] for run in astray])
    sent = verdict("2", "code-fault")
    cases.step("fix-passes", sent.stdout.startswith("fix") and kept("2") == ["fix"], sent.stdout + sent.stderr)
    found = [f"- {url} {result}: saw {result}" for url, result in zip(due, ("keep", "correct", "report", "early"), strict=True)]
    done = verdict("2", *looks(*found))
    shown = "".join(sandbox.board("read", number(url)) for url in due)
    cases.step("looked", done.stdout.startswith("approve") and kept("2") == ["fix", "approve"] and all(f"result: {result}; found: saw {result}" in shown for result in ("keep", "correct", "report", "early")), done.stdout + done.stderr + shown)
    choose(stopped, "--supersedes", due[3])
    left = rows(sandbox, "probe")
    cases.step("superseded-when-closed", left == refs(*due[:3], still, away), f"{left} without {due[3]}")
    later = choose(last, *ALONE)
    cases.step("only-new", brief() == [later], brief())
    second = sandbox.task("Probe a second goal", body="Probe the second goal.\n", **MANAGER)
    near, far = (sandbox.task(title, "--parent", second, **MANAGER) for title in ("Probe the near part", "Probe the far part"))
    theirs = choose(near, *ALONE)
    work_on("probe-worker-both", last, near)
    one = brief()
    sandbox.board("resolve", far, "--summary", "done", **MANAGER)
    both = brief()
    cases.step("two-goals", one == [later] and both == sorted([later, theirs]), f"{one}, then {both}, for {later} and {theirs}")


CASES = {"record": case_record, "look": case_look, "rows": case_rows}


def main():
    names = [replay_probe.one_case(__doc__, CASES)] if sys.argv[1:] else list(CASES)
    cases = replay_probe.Cases()
    for name in names:
        with replay_probe.scratch("lone-choices-") as work:
            CASES[name](cases, work)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
