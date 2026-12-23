#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start sessions against a fake herdr and print `PASS` when a tier word as `--model` of a manager or a successor exits 2 naming its model,
a worker started on a task url of the board, a root task's included, starts, one started on words, on a url not on the board, such as an issue page, or on one naming no task, exits 2,
a worker at the checkout's root, a plain folder under its worktrees, another repository there, a worktree nested in one, a folder inside a worktree or outside the repository exits 2 naming `use-landing.py --repository <checkout> add` and calls no herdr,
a worker at a copied worktree exits 2, one whose worktree exists is sent to that folder with no `add` and one with a plain folder there is not, a name with a space is quoted in the printed command,
a worker in the worktree of another worker exits 2 naming that worker and the folder to use, one at a link to its own worktree starts, and one started from no repository exits 2 asking for `--repository`,
a manager and a successor are not refused at the root,
and each started runs with its role's tools off, ReportFindings among them unless `--allow` turns it on, else `FAIL: <what differed>`.

usage: replay-start-session.py"""
import shutil
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
sys.path.insert(0, str(ROOT / "lib"))
import policy  # noqa: E402
import replay_probe  # noqa: E402


def run(box, name, kickoff, *options, cwd=None):
    """The finished start of NAME at CWD, a worktree by default, beside a live manager, and each word of the `agent start` calls it sent."""
    box.herdr([replay_probe.agent("teamwork-manager", 2)])
    box.calls.unlink(missing_ok=True)
    done = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", name, cwd or box.worktree(name), kickoff, "--model", "haiku", "--effort", "medium", *options], TEAMWORK_START_SESSION_TIMEOUT="3")
    return done, [word for call in box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]


def settings_ok(words):
    """Whether `--settings` is followed by a JSON object."""
    return "--settings" in words and words[words.index("--settings") + 1:][0].startswith("{")


def check(box):
    problems = []
    box.route_task("light")
    for word, model in policy.TIERS.items():
        for name, kickoff in (("b-manager", "route the work"), ("b-manager-next", "succeed b-manager")):
            tier = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", name, box.repository, kickoff, "--model", word, "--effort", "low"])
            if tier.returncode != 2 or f"pass {model}" not in tier.stderr:
                problems.append(f"the tier word {word} as --model of {name} exited {tier.returncode} and said {tier.stderr.strip()[:200]!r}")
    board = "git+file:///repository/.git/refs/teamwork-blackboard/teamwork"
    for name, url in (("a-worker", f"{board}/undefined"), ("a-worker", f"{board}/"), ("a-worker", f"{board}/1#x"), ("a-worker", f"{board}/undefined and 12"),
                      ("a-worker", board.removesuffix("/teamwork"))):
        done, words = run(box, name, f"{name[2:]} {name} manager teamwork-manager {url}")
        if done.returncode != 2 or words or "starts on its task" not in done.stderr:
            problems.append(f"{name} given {url} exited {done.returncode}, said {done.stderr.strip()[:200]!r} and ran {words}")
    for name, kickoff in (("a-worker", f"worker a-worker manager teamwork-manager {board}/1"), ("a-worker", f"worker a-worker manager teamwork-manager {board}/1#comment-1"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/1"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/paperwork/1"),
                          ("new-manager", f"new look at the {board}")):
        done, words = run(box, name, kickoff)
        if done.returncode:
            problems.append(f"{kickoff!r} exited {done.returncode} and said {done.stderr.strip()[:200]!r}")
    for kickoff in ("worker a-worker manager teamwork-manager fix the export", "worker a-worker manager teamwork-manager", f"worker a-worker manager teamwork-manager {board}/1 and the export",
                    "worker a-worker manager teamwork-manager https://github.com/owner/repo/issues/12", "worker a-worker manager teamwork-manager git+file:///repository/12",
                    "worker a-worker manager teamwork-manager https://example.com/.git/refs/teamwork-blackboard/teamwork/12"):
        done, words = run(box, "a-worker", kickoff)
        if done.returncode != 2 or words or "starts on its task" not in done.stderr:
            problems.append(f"{kickoff!r} exited {done.returncode}, said {done.stderr.strip()[:200]!r} and ran {words}")
    for name, kickoff, options, off in (("a-worker", f"worker a-worker manager teamwork-manager {board}/1", (), "Artifact,AskUserQuestion,ReportFindings"),
                                        ("new-manager", "new", (), "Artifact,Workflow,ReportFindings"),
                                        ("a-worker", f"worker a-worker manager teamwork-manager {board}/1", ("--allow", "ReportFindings"), "Artifact,AskUserQuestion"),
                                        ("new-manager", "new", ("--allow", "ReportFindings"), "Artifact,Workflow")):
        done, words = run(box, name, kickoff, *options)
        if done.returncode or not settings_ok(words) or "--disallowedTools" not in words or words[words.index("--disallowedTools") + 1:][:1] != [off]:
            problems.append(f"{name} {' '.join(options)} exited {done.returncode} and ran {words}")
    leftover = box.worktree("a-worker").parent / "leftover"
    leftover.mkdir()
    (inside := box.worktree("a-worker") / "inside").mkdir()
    box.init(own := box.worktree("a-worker").parent / "own")
    box.git("worktree", "add", "-q", "--detach", str(nested := box.worktree("a-worker") / "nested"))
    for cwd in (box.repository, leftover, inside, box.work, own, nested):
        done, words = run(box, "c-worker", f"worker c-worker manager teamwork-manager {board}/1", cwd=cwd)
        if done.returncode != 2 or words or box.herdr_calls() or f"use-landing.py --repository {box.repository.resolve()} add c-worker" not in done.stderr:
            problems.append(f"a worker at {cwd} exited {done.returncode}, said {done.stderr.strip()[:200]!r} and called herdr {box.herdr_calls()}")
    shutil.copytree(box.worktree("a-worker"), copied := box.worktree("a-worker").parent / "copied-worker", ignore=shutil.ignore_patterns("own", "nested", "inside"))
    done, words = run(box, copied.name, f"worker {copied.name} manager teamwork-manager {board}/1", cwd=copied)  # named like the folder, so its name alone refuses nothing
    if done.returncode != 2 or words or "is no worktree under" not in done.stderr:
        problems.append(f"a worker at a copied worktree, which `git worktree list` does not name, exited {done.returncode} and said {done.stderr.strip()[:200]!r}")
    (left := box.worktree("a-worker").parent / "left-worker").mkdir()
    for cwd in (box.repository, left):
        done, words = run(box, "left-worker", f"worker left-worker manager teamwork-manager {board}/1", cwd=cwd)
        if done.returncode != 2 or words or " add left-worker " not in done.stderr:
            problems.append(f"a worker with a plain folder in its worktree's place, started at {cwd}, was sent or let there: {done.stderr.strip()[:300]!r}")
    made = box.worktree("made-worker")
    done, words = run(box, "made-worker", f"worker made-worker manager teamwork-manager {board}/1", cwd=box.repository)
    if done.returncode != 2 or words or str(made.resolve()) not in done.stderr or " add " in done.stderr:
        problems.append(f"a worker whose worktree exists, started at the root, was not sent to that worktree: {done.stderr.strip()[:300]!r}")
    done, words = run(box, "a b-worker", f"worker a-worker manager teamwork-manager {board}/1", cwd=box.repository)
    if done.returncode != 2 or words or " add 'a b-worker' " not in done.stderr:
        problems.append(f"a name with a space went unquoted into the printed command: {done.stderr.strip()[:300]!r}")
    for name, own in (("made-worker", True), ("new-worker", False), ("extra-a-worker", False)):
        done, words = run(box, name, f"worker {name} manager teamwork-manager {board}/1", cwd=box.worktree("a-worker"))
        where = f"start {name} in {made.resolve()}" if own else f" add {name} "
        if done.returncode != 2 or box.herdr_calls() or "is the worktree of another worker, a-worker" not in done.stderr or where not in done.stderr:
            problems.append(f"{name}, started in the worktree of another worker, exited {done.returncode} and said {done.stderr.strip()[:300]!r}")
    done, words = run(box, "a-worker", f"worker a-worker manager teamwork-manager {board}/1", cwd=box.worktree("extra-a-worker"))
    if done.returncode != 2 or box.herdr_calls() or "is the worktree of another worker, extra-a-worker" not in done.stderr:
        problems.append(f"a-worker, started in the worktree of extra-a-worker, exited {done.returncode} and said {done.stderr.strip()[:300]!r}")
    (link := box.work / "link").symlink_to(box.worktree("a-worker"))
    done, words = run(box, "a-worker", f"worker a-worker manager teamwork-manager {board}/1", cwd=link)
    if done.returncode:
        problems.append(f"a worker at a link to a worktree exited {done.returncode} and said {done.stderr.strip()[:200]!r}")
    box.herdr([replay_probe.agent("teamwork-manager", 2)])
    box.calls.unlink(missing_ok=True)
    done = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", "a-worker", box.worktree("a-worker"), f"worker a-worker manager teamwork-manager {board}/1", "--model", "haiku", "--effort", "low"], cwd=box.work)
    if done.returncode != 2 or box.herdr_calls() or "pass `--repository <checkout>`" not in done.stderr:
        problems.append(f"a worker started from no repository exited {done.returncode} and said {done.stderr.strip()[:200]!r}")
    for name, kickoff in (("new-manager", "new"), ("b-manager-next", "succeed b-manager")):
        box.herdr([replay_probe.agent("b-manager", 2)])
        done = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", name, box.repository, kickoff, "--model", "opus", "--effort", "low"], TEAMWORK_START_SESSION_TIMEOUT="3")
        if "no worktree" in done.stderr:
            problems.append(f"{name} at the checkout's root was refused: {done.stderr.strip()[:200]!r}")
    spaced = box.init(box.work / "a repo")
    done = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", "a-worker", spaced, f"worker a-worker manager teamwork-manager {board}/1", "--model", "haiku", "--effort", "low"], cwd=spaced)
    if f"--repository '{spaced.resolve()}' add" not in done.stderr:
        problems.append(f"a checkout path with a space is not quoted in {done.stderr.strip()[:200]!r}")
    unnamed = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", "b-worker", box.repository, "worker b-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/teamwork/1", "--model", "opus"])
    if unnamed.returncode != 2 or not unnamed.stderr.startswith("use-session.py: ") or "--effort" not in unnamed.stderr.splitlines()[0]:
        problems.append(f"a missing --effort exited {unnamed.returncode} and said {unnamed.stderr.strip()[:200]!r}")
    return problems


def main(args):
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    with replay_probe.scratch("start-session-") as work:
        problems = check(replay_probe.Sandbox(work))
    return replay_probe.fail("; ".join(problems)) if problems else replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
