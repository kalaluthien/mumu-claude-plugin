#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start sessions with `--channel` against a fake herdr and print `PASS` when a sentinel started with two channels runs `--channels` followed by both, a channel named twice is passed once, an empty one exits 2, a sentinel without one runs no `--channels`,
a tier word as `--model` of a sentinel, a manager or a successor exits 2 naming its model,
a worker started on a task url of the board, a root task's included, starts, one started on words or on a url not on the board, such as an issue page, exits 2, a worker and a manager started with a channel exit 2 saying why with no agent started, and each started with none runs with its tools off, else `FAIL: <what differed>`.

usage: replay-start-channel.py"""
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

CHANNELS = ("plugin:fakechat@claude-plugins-official", "plugin:telegram@claude-plugins-official")


def run(box, name, kickoff, *channels):
    """The finished start of NAME with CHANNELS beside a live manager, and each word of the `agent start` calls it sent."""
    box.herdr([replay_probe.agent("teamwork-manager", 2)])
    box.calls.unlink(missing_ok=True)
    done = box.run([ROOT / "skills/kick-off/scripts/start-session.py", name, box.repository, kickoff, "--model", "haiku", "--effort", "medium",
                    *[word for channel in channels for word in ("--channel", channel)]], TEAMWORK_START_SESSION_TIMEOUT="3")
    return done, [word for call in box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]


def settings_ok(words):
    """Whether `--settings` is followed by a JSON object."""
    return "--settings" in words and words[words.index("--settings") + 1:][0].startswith("{")


def check(box):
    problems = []
    for word, model in (("open", "fable"), ("deep", "opus"), ("mid", "sonnet"), ("light", "haiku")):
        for name, kickoff in (("b-sentinel", "sentinel b-sentinel manager teamwork-manager the duty"), ("b-manager", "route the work"), ("b-manager-next", "succeed b-manager")):
            tier = box.run([ROOT / "skills/kick-off/scripts/start-session.py", name, box.repository, kickoff, "--model", word, "--effort", "low"])
            if tier.returncode != 2 or f"pass {model}" not in tier.stderr:
                problems.append(f"the tier word {word} as --model of {name} exited {tier.returncode} and said {tier.stderr.strip()[:200]!r}")
    board = "git+file:///repository/.git/refs/teamwork-blackboard/teamwork"
    for name, url in (("a-worker", f"{board}/undefined"), ("a-worker", f"{board}/"), ("a-worker", f"{board}/12#x"), ("a-worker", f"{board}/undefined and 12"),
                      ("a-worker", board.removesuffix("/teamwork")), ("a-sentinel", f"{board}/undefined")):
        done, words = run(box, name, f"{name[2:]} {name} manager teamwork-manager {url}")
        if done.returncode != 2 or words or "names no task" not in done.stderr:
            problems.append(f"{name} given {url} exited {done.returncode}, said {done.stderr.strip()[:200]!r} and ran {words}")
    for name, kickoff in (("a-worker", f"worker a-worker manager teamwork-manager {board}/12"), ("a-worker", f"worker a-worker manager teamwork-manager {board}/12#comment-1"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/12"),
                          ("a-worker", "worker a-worker manager teamwork-manager git+file:///repository/.git/refs/teamwork-blackboard/paperwork/12"),
                          ("a-sentinel", f"sentinel a-sentinel manager teamwork-manager {board}/1, report each change"),
                          ("a-sentinel", "sentinel a-sentinel manager teamwork-manager refs/teamwork-blackboard/ changes, watch them"),
                          ("a-sentinel", "sentinel a-sentinel manager teamwork-manager git+file:///repository/notes watch them"),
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
    done, words = run(box, "a-sentinel", "sentinel a-sentinel manager teamwork-manager the duty", *CHANNELS)
    if "--channels" not in words or tuple(words[words.index("--channels") + 1:][:2]) != CHANNELS:
        problems.append(f"a sentinel with two channels ran {words}")
    if not settings_ok(words) or "--disallowedTools" not in words or "," not in words[words.index("--disallowedTools") + 1:][0]:
        problems.append(f"a sentinel with two channels kept no comma-joined tools off: {words}")
    done, words = run(box, "a-sentinel", "sentinel a-sentinel manager teamwork-manager the duty", CHANNELS[0], CHANNELS[0])
    if words.count(CHANNELS[0]) != 1:
        problems.append(f"a sentinel with one channel twice ran {words}")
    done, words = run(box, "a-sentinel", "sentinel a-sentinel manager teamwork-manager the duty", *reversed(CHANNELS))
    if tuple(words[words.index("--channels") + 1:][:2]) != tuple(reversed(CHANNELS)):
        problems.append(f"a sentinel with two channels in reverse order ran {words}")
    done, words = run(box, "a-sentinel", "sentinel a-sentinel manager teamwork-manager the duty", "")
    if done.returncode != 2 or words or "plugin name is empty" not in done.stderr:
        problems.append(f"a sentinel with an empty channel exited {done.returncode}, said {done.stderr.strip()!r} and ran {words}")
    done, words = run(box, "a-sentinel", "sentinel a-sentinel manager teamwork-manager the duty")
    if "--channels" in words:
        problems.append(f"a sentinel with no channel ran {words}")
    for name, kickoff in (("a-worker", "worker a-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"), ("new-manager", "new")):
        done, words = run(box, name, kickoff, CHANNELS[0])
        if done.returncode != 2 or words or "only a sentinel listens on a channel" not in done.stderr:
            problems.append(f"{name} with a channel exited {done.returncode}, said {done.stderr.strip()!r} and ran {words}")
        done, words = run(box, name, kickoff)
        if done.returncode or "--channels" in words or "--disallowedTools" not in words or "," not in words[words.index("--disallowedTools") + 1:][0]:
            problems.append(f"{name} with no channel exited {done.returncode} and ran {words}")
    unnamed = box.run([ROOT / "skills/kick-off/scripts/start-session.py", "b-sentinel", box.repository, "sentinel b-sentinel manager teamwork-manager the duty", "--model", "opus"])
    if unnamed.returncode != 2 or not unnamed.stderr.startswith("start-session.py: ") or "--effort" not in unnamed.stderr.splitlines()[0]:
        problems.append(f"a missing --effort exited {unnamed.returncode} and said {unnamed.stderr.strip()[:200]!r}")
    return problems


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    with replay_probe.scratch("start-channel-") as work:
        problems = check(replay_probe.Sandbox(work))
    return replay_probe.fail("; ".join(problems)) if problems else replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
