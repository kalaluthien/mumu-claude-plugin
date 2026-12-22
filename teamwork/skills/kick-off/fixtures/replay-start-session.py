#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start sessions against a fake herdr and print `PASS` when a tier word as `--model` of a manager or a successor exits 2 naming its model,
a worker started on a task url of the board, a root task's included, starts, one started on words, on a url not on the board, such as an issue page, or on one naming no task, exits 2,
and each started runs with its role's tools off, ReportFindings among them unless `--allow` turns it on, else `FAIL: <what differed>`.

usage: replay-start-session.py"""
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402


def run(box, name, kickoff, *options):
    """The finished start of NAME beside a live manager, and each word of the `agent start` calls it sent."""
    box.herdr([replay_probe.agent("teamwork-manager", 2)])
    box.calls.unlink(missing_ok=True)
    done = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", name, box.repository, kickoff, "--model", "haiku", "--effort", "medium", *options], TEAMWORK_START_SESSION_TIMEOUT="3")
    return done, [word for call in box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]


def settings_ok(words):
    """Whether `--settings` is followed by a JSON object."""
    return "--settings" in words and words[words.index("--settings") + 1:][0].startswith("{")


def check(box):
    problems = []
    for word, model in (("open", "fable"), ("deep", "opus"), ("mid", "sonnet"), ("light", "haiku")):
        for name, kickoff in (("b-manager", "route the work"), ("b-manager-next", "succeed b-manager")):
            tier = box.run([ROOT / "skills/kick-off/scripts/use-session.py", "start", name, box.repository, kickoff, "--model", word, "--effort", "low"])
            if tier.returncode != 2 or f"pass {model}" not in tier.stderr:
                problems.append(f"the tier word {word} as --model of {name} exited {tier.returncode} and said {tier.stderr.strip()[:200]!r}")
    board = "git+file:///repository/.git/refs/teamwork-blackboard/teamwork"
    for name, url in (("a-worker", f"{board}/undefined"), ("a-worker", f"{board}/"), ("a-worker", f"{board}/12#x"), ("a-worker", f"{board}/undefined and 12"),
                      ("a-worker", board.removesuffix("/teamwork"))):
        done, words = run(box, name, f"{name[2:]} {name} manager teamwork-manager {url}")
        if done.returncode != 2 or words or "starts on its task" not in done.stderr:
            problems.append(f"{name} given {url} exited {done.returncode}, said {done.stderr.strip()[:200]!r} and ran {words}")
    for name, kickoff in (("a-worker", f"worker a-worker manager teamwork-manager {board}/12"), ("a-worker", f"worker a-worker manager teamwork-manager {board}/12#comment-1"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/12"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/paperwork/12"),
                          ("new-manager", f"new look at the {board}")):
        done, words = run(box, name, kickoff)
        if done.returncode:
            problems.append(f"{kickoff!r} exited {done.returncode} and said {done.stderr.strip()[:200]!r}")
    for kickoff in ("worker a-worker manager teamwork-manager fix the export", "worker a-worker manager teamwork-manager", f"worker a-worker manager teamwork-manager {board}/12 and the export",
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
