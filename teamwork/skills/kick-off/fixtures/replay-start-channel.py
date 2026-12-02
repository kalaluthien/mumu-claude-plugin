#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start sessions with `--channel` against a fake herdr and print `PASS` when a sentinel started with two channels runs `--channels` followed by both, a channel named twice is passed once, an empty one exits 2, a sentinel without one runs no `--channels`,
a worker and a manager started with a channel exit 2 saying why with no agent started, and each started with none runs with its tools off, else `FAIL: <what differed>`.

usage: replay-start-channel.py"""
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the plugin
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402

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
    for name, kickoff in (("a-worker", "worker a-worker manager teamwork-manager https://example.com/1"), ("new-manager", "new")):
        done, words = run(box, name, kickoff, CHANNELS[0])
        if done.returncode != 2 or words or "only a sentinel listens on a channel" not in done.stderr:
            problems.append(f"{name} with a channel exited {done.returncode}, said {done.stderr.strip()!r} and ran {words}")
        done, words = run(box, name, kickoff)
        if done.returncode or "--channels" in words or "--disallowedTools" not in words or "," not in words[words.index("--disallowedTools") + 1:][0]:
            problems.append(f"{name} with no channel exited {done.returncode} and ran {words}")
    return problems


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with replay_probe.scratch("start-channel-") as work:
        problems = check(replay_probe.Sandbox(work))
    return replay_probe.fail("; ".join(problems)) if problems else replay_probe.Cases().finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
